# InstaVibe — System Architecture v2.1

**Replaces:** Architecture.md v1.0 **Aligned with:** PRD v2.1, TRD v2.1 **Rule:** Every component is free and open-source. No paid service is required.

**What changed from v1.0:** Instaloader is now behind a provider layer with cache and demo fallbacks; the API no longer touches Instagram; one collector runs at a time with a circuit breaker; job states match the PRD; the 22 "collectors" became a small registry (most modules are derived or unsupported); AI has a Quick path and a guaranteed fallback; media proxy, purge, safety guard, and frontend architecture were added.

**What changed in v2.1:** only the lines that conflicted with the deeper AI design: the AI runs in two passes (Analyst, Writer) with a saved analysis that every tone and the new on-demand Profile Review reuse; new job type `ai_review`; updated diagram, components, and acceptance. Matches AI Analysis v2.1, API v2.1, Database v2.1, TRD v2.1, and PRD v2.1.

---

## 1. Architecture Overview

InstaVibe is a **modular monolith with a separate background worker**: one Python codebase, two processes (`api`, `worker`), one MySQL database, and a static vanilla-JS frontend.

**Principles**

1. The API never calls Instagram or Groq. It validates, authorizes, enqueues, and reads.
2. Unreliable dependencies (Instagram, Groq) sit behind interfaces, each with a fallback.
3. Collection, processing, and AI are separate stages with separate failure handling.
4. Partial results are first-class; one failure never erases good data.
5. The user always gets an answer: live → cached → demo; AI → template fallback.
6. Missing data is `NULL`, never zero.

## 2. High-Level Architecture

```text
 Browser (static HTML/CSS/JS)
    |  JSON over HTTPS  (X-Device-Id)
    v
 FastAPI (api process)  --reads/writes-->  MySQL  <--claims/updates--  Worker process
    |  /media/proxy (disk cache)                                          |
    |                                                                     +--> Collection Pipeline
    |                                                                     |       |
    |                                                                     |       v
    |                                                                     |   DataSourceProvider
    |                                                                     |    |- InstaloaderProvider --> Instagram (public)
    |                                                                     |    '- DemoProvider (fixtures)
    |                                                                     +--> Statistics Service (pure Python: facts, scores, baselines)
    |                                                                     +--> Safety Guard
    |                                                                     '--> AI Service --> Groq (free tier)
    |                                                                              |- Pass 1 Analyst (saved analysis)
    |                                                                              |- Pass 2 Writer (vibe check)
    |                                                                              |- Review (on demand, ai_review job)
    |                                                                              '- Python and template fallbacks
```

The frontend talks only to the API. The API talks only to MySQL and the media cache. The worker is the only component that contacts Instagram or Groq.

## 3. Components

| Component | Responsibilities | Must not |
| --- | --- | --- |
| **Frontend** | Input, tone and depth choice, scan progress, story-style result, sheets, share card, local settings and device ID | Hold secrets, call Instagram/Groq/MySQL, use `innerHTML` on untrusted text |
| **API (FastAPI)** | Format validation, device scoping, rate limits and daily caps, cache lookup, job creation, status and report reads, history, opt-out, media proxy, health | Run collection or AI, call Instagram, block on long work |
| **Worker** | Claim jobs, run pipeline stages, heartbeat, retries, cooldown handling, purge | Serve HTTP |
| **Provider layer** | One interface for profile, posts, comments, tagged data; typed exceptions; capability map | Leak Instaloader types into core code |
| **Statistics service** | Deterministic metrics, scores, baseline category scores, overall rating, archetype selection, glow-up deltas, AI dossiers | Call AI |
| **Safety guard** | Minor detection, tone clamping, banned-topic check, private-profile refusal | Be bypassed by prompts |
| **AI service** | Analyst, Writer, and Review prompts; JSON validation; number verification; retries; fallbacks; report and review versioning | Receive raw database access |
| **Media proxy** | Allow-listed fetch, size and type limits, disk cache | Fetch arbitrary URLs |
| **Purge scheduler** | Delete expired data and cached images; handle opt-out | Delete data younger than retention without opt-out |
| **MySQL** | All persistent data, job queue, collector lock, cooldown state | Be accessed by the frontend |

## 4. Main Workflow

### 4.1 Creating a scan (API, fast)

1. Validate format only: username/URL normalization, `tone` and `depth` enums, device ID.
2. Check rate limits and daily scan caps (device and IP).
3. Check the **cache**: a completed collection for the same profile and depth under `CACHE_TTL_HOURS` old. If found, create a vibe that points to it (and to a report for this tone, or enqueue only an `ai_analysis` job) and return immediately.
4. Check **cooldown**: if active, return `COOLDOWN_ACTIVE` with options (cached result, demo).
5. Otherwise create a `collection` job (`queued`) and return `vibe_id`.

The API does **not** check whether the profile exists or is public. That requires Instagram and happens in the worker as the first stage. (v1.0 did this in the request path, which contradicted its own no-blocking rule.)

### 4.2 Collection pipeline (worker)

| Stage | Action | Failure handling |
| --- | --- | --- |
| 1. `resolve_profile` | Fetch profile; detect not-found, private, rate-limited | Not found → job `failed`; private → job `failed` with `PROFILE_PRIVATE`; rate-limited → circuit breaker |
| 2. `collect_posts` | Fetch posts and Reels with the sampling strategy; deduplicate | Partial posts kept; module `partial` |
| 3. `collect_comments` | Top posts, small comment limits | Skippable; module `restricted` or `failed` |
| 4. `collect_tagged` | Attempt if accessible | Skippable |
| 5. `derive` | Hashtags, mentions, locations, collaboration, external links, likes counts, history snapshot | Pure functions; cannot hit Instagram |
| 6. `statistics` | Compute metrics, scores, archetype | Fails only on a code bug |
| 7. `finalize` | Set job status, enqueue `ai_analysis` | `partial` if any module failed or was restricted |

Each stage commits its module result as it finishes, so the frontend sees real progress. Stages 3 and 4 never block the roast.

### 4.3 Fallback ladder

```text
Live collection  -->  fresh cache (< TTL)  -->  stale cache (labeled "older data")  -->  demo profile
AI report        -->  retry (bounded)      -->  deterministic template report (meta.fallback = true)
```

## 5. Job Architecture

**Types:** `collection`, `ai_analysis` (Analyst, then Writer), `ai_review` (on-demand Profile Review), `purge`. (Statistics run inside the collection job. A tone regeneration is a new `ai_analysis` job that reuses the saved analysis and runs only the Writer.)

**States (same as PRD):** `queued` → `running` → `completed` | `partial` | `failed`. A temporary failure re-enters `queued` with an incremented retry count and a `run_after` delay; retries are bounded.

```text
queued --claim--> running --all ok--------> completed
   ^                 |----some modules bad-> partial
   |                 |----no usable data---> failed
   '--retry (temp)---'----stale heartbeat---> requeued (up to limit, then failed)
```

**Mechanics**

- Claim with `SELECT ... FOR UPDATE SKIP LOCKED` (MySQL 8.0+); record `locked_by` and `heartbeat_at`.
- Heartbeat every `JOB_HEARTBEAT_SECONDS`; a recovery loop requeues stale `running` jobs.
- All writes are idempotent (unique keys and upserts), so recovery never duplicates data.
- **Single collector lock:** only one `collection` job runs at a time (`GET_LOCK` or a one-row lock table). `ai_analysis` jobs may run alongside it.
- Job record: ID, type, profile, collection, status, stage, retry count, `run_after`, timestamps, error code and message.

## 6. Collection Architecture

The 22 modules stay in a **module registry** (key, number, class, phase, vibe section, provider method or processor). Only a few are provider-backed; most are derived or unsupported.

| Kind | Modules | Implementation |
| --- | --- | --- |
| Provider-backed collectors | 01 Profile, 04 Posts (+05 Reels), 06 Comments, 10 Tagged | Four small collector functions calling the provider |
| Derived processors | 07 Likes, 11 Mentions, 14 Locations, 15 Hashtags, 17 Collaboration, 20 External Links, 21 Analytics, 22 History | Pure functions over stored data |
| Later (registered, reported `skipped`) | 02, 03, 08, 09, 16 | Capability map says `conditional` or `limited` |
| Unsupported (registered, reported `unsupported`) | 12, 13, 18, 19 | No collection code at all |

Rules: every module always gets a status row; unsupported modules never run invented methods; Reels and Posts share one media record; sampling info (total, collected, limit, method, timestamp) is stored per module.

### 6.1 Circuit breaker

On `RateLimited`, an unexpected `LoginRequired`, or a checkpoint: stop the pipeline, mark remaining provider-backed modules `restricted`, write `cooldown_until` (default 15 minutes) to shared state, and finish the job as `partial` (if usable data exists) or `failed`. While the cooldown is active the API serves cached or demo results instead of creating live collection jobs.

## 7. Data Processing Architecture

After collection, the statistics service builds everything numeric from stored rows: counts, averages and medians, histograms, hashtag and emoji counts, engagement estimate, radar axes, vibe score, archetype choice. Each result carries `value`, `sample_size`, `period`, `is_estimate`. The service then builds the **AI digest** under a character budget. The AI never calculates metrics.

## 8. AI Architecture

```text
ai_analysis job --> load stats + dossiers --> Safety Guard (tone clamp)
   --> PASS 1 Analyst (Quick: 1 call | Full: batch notes --> synthesis) --> save `analysis`
   --> PASS 2 Writer (1 call, tone-specific) --> validate JSON, numbers, evidence, coverage, safety
   --> valid? save report version : repair ladder --> templates

ai_review job (on demand) --> saved `analysis` + facts + baselines --> Review call --> validate --> save `review`
   --> fallback: rule-based review from the baseline scores
```

- AI is isolated: a collected profile stays available if Groq is down or over quota.
- The saved `analysis` (`analysis_stages`, kind `analysis`) is reused by every tone and by the review, so a tone change costs one Writer call and a review costs one Review call.
- Python owns the facts, scores, archetype, and overall rating; the AI adjusts category scores within a fixed limit; every number the AI writes is verified against the facts.
- Quota and rate-limit errors are handled separately (backoff, `retry-after`). If the Analyst fails at every level, Python builds the analysis; if the Writer fails, templates write the report.
- Reports are versioned and immutable; reviews are stored as stages (kind `review`) keyed by collection, schema version, and prompt version.
- Safety Guard rules live in code (see Security.md), not only in prompts.

## 9. Media Proxy and Purge

- `GET /media/proxy` fetches only allow-listed Instagram CDN hosts, with size, type, and timeout limits and a disk cache. Failures return a placeholder.
- The purge job deletes expired collections, reports, and cached images (`RETENTION_DAYS`). Opt-out runs the same deletion immediately for one username. Deletion is a single transactional service used by both paths.

## 10. Frontend Architecture

- Static files; vanilla ES modules; hash router with three routes (`#/`, `#/scan/:id`, `#/vibe/:id`).
- `api.js` is the only network layer (device ID header, error envelope, timeout).
- Polling `GET /vibes/{id}` with backoff (1.5 s → 5 s), paused when the tab is hidden, stopped at a terminal state or maximum duration.
- UI state is held per view; local storage holds only device ID and preferences (theme, tone, sound, haptics, reduced motion).
- Result view renders the story cards from the report JSON; "Under the Hood" sheet renders module statuses and limitations.
- All untrusted text via `textContent`; share cards generated client-side.

**v2.1:** the Full Review sheet polls `GET /vibes/{id}/review` the same way (by `poll_after_ms`) and keeps running in the background when the sheet is closed.

## 11. Data Access Layer

API and worker share SQLAlchemy models and repositories. Rules: one session per unit of work; incremental commits per stage; no raw SQL outside repositories except the claim query and locks; collectors and AI never create schema or write outside repositories.

## 12. Security Boundaries

1. Frontend → API only.
2. Instagram and Groq contacted only from the worker (media proxy is the one API-side outbound call and is allow-listed).
3. Database and API keys exist only in backend environment variables.
4. Device ID scopes reads; every vibe and report query filters by it.
5. Rate limits and daily caps protect free quotas.
6. Safety Guard runs before and after every AI call.
7. Collection respects access restrictions and never bypasses privacy or login walls.
8. Logs never include secrets; user text is not logged at INFO.

**v2.1:** review requests are rate-limited and capped per device and IP; the review obeys the same Safety Guard and number verification as the vibe check.

## 13. Folder Structure

```text
instavibe/
├── frontend/                 # see UI-UX.md for the full tree
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/routes/           # vibes, collections, reports, history, media, profiles, health
│   │   ├── core/                 # config.py, exceptions.py, security.py (device id, limits)
│   │   ├── db/                   # session.py, models/, repositories/
│   │   ├── schemas/
│   │   ├── providers/            # base.py, instaloader_provider.py, demo_provider.py, fixtures/
│   │   ├── pipeline/             # registry.py, collectors.py, derived.py, runner.py
│   │   ├── stats/                # metrics.py, scores.py, archetypes.py, digest.py
│   │   ├── ai/                   # groq_client.py, prompts.py, schema.py, fallback.py, safety.py
│   │   ├── media/                # proxy.py, cache.py
│   │   └── worker/               # worker.py, claim.py, recovery.py, purge.py
│   ├── migrations/
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
├── docs/
├── docker-compose.yml
├── .gitignore
└── README.md
```

Add files only when implementation needs them; no empty placeholders for future features.

**v2.1:** the `ai/` package is organized as in AI Analysis §13 (`analyst.py`, `writer.py`, `review.py`, `numbers.py`, `rubric.py`, `ladder.py`, `fallback_analysis.py`, `validator.py`, `templates/`, `prompts/examples/`), with an `evals/` folder at the repository root for the golden set.

## 14. Key Decisions

| Decision | Choice | Reason |
| --- | --- | --- |
| Style | Modular monolith + worker | Simple to build and run for free |
| Instagram access | Provider interface; Instaloader + Demo | Survives blocking; testable |
| Queue | MySQL (`SKIP LOCKED`) | No extra infrastructure |
| Concurrency | One collector at a time | Avoid Instagram blocks |
| Block handling | Circuit breaker + cooldown + cache/demo | Never hammer Instagram |
| Profile existence check | In worker, not API | API stays non-blocking |
| Modules | Registry: few collectors, many derived, some unsupported | Honest and maintainable |
| AI | Quick (2 calls: Analyst, Writer) default; Full staged; template fallback | Fast, free-quota friendly, always returns |
| Identity | Anonymous device ID, no accounts in v1 | No auth infrastructure |
| Images | Backend proxy with disk cache | Instagram URLs expire |
| Frontend | Vanilla ES modules, hash router | No build step |

**v2.1 decisions:** AI runs in two passes (Analyst, Writer); the saved analysis is reused across tones and the review; the Profile Review is generated on demand by an `ai_review` job; numbers are verified, not forbidden; the overall rating is computed in Python.

## 15. Acceptance Criteria

- [ ] The API process never imports Instaloader or Groq clients.
- [ ] Only the provider layer references Instaloader.
- [ ] Creating a scan makes no Instagram call; profile checks run in the worker.
- [ ] Cache hit returns an existing vibe without a live collection.
- [ ] Only one collection runs at a time; a rate-limit event sets cooldown and later scans use cache or demo.
- [ ] Job states and module statuses match PRD v2.0 exactly.
- [ ] Stale jobs are recovered with no duplicate records.
- [ ] All 22 modules always have a status row; unsupported modules run no collection code.
- [ ] Statistics are deterministic and independent of AI.
- [ ] AI failure yields a fallback report; reports are versioned and linked to their collection.
- [ ] Media proxy enforces its allow-list and limits; purge and opt-out remove data and cached images.
- [ ] Frontend uses only the API and renders untrusted text safely.

* [ ] Every scan runs the Analyst, then the Writer; the saved analysis is reused by every tone and by the review.
* [ ] The Profile Review runs only on demand in an `ai_review` job and falls back to a rule-based review.
* [ ] Python computes the overall rating; numbers in AI text are verified against the facts.

## 16. Related Documents

`PRD.md`, `TRD.md`, `UI-UX.md`, `API.md`, `Database.md`, `Ai Analysis.md`, `Security.md`, `Testing.md`, `Development Phases.md`. Use these exact file names. (Data collection details are in API §9–10.)
