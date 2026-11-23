# InstaVibe — Product Requirements Document (PRD) v2.1

**Replaces:** PRD.md v1.0 **Status:** Final draft for implementation **Stack (all free/open-source):** HTML/CSS/vanilla JS · Python + FastAPI · MySQL · Instaloader · Groq API (free tier) **Rule:** No paid service is required anywhere in this project. Every external dependency must have a free option that works on its own.

**What changed in v2.1:** only the lines that conflicted with the deeper AI design. AI now runs in two passes (Analyst, Writer) with verified numbers; a Profile Review is available on demand (new FR-19); §6, §4.1, §12, §15, §18, §19, §20, and §22 patched. Matches AI Analysis v2.1, API v2.1, Database v2.1, and UI/UX v2.1.

---

## 1. Product Definition

InstaVibe lets a user paste a public Instagram username or profile URL and, within about a minute, get a fun, evidence-based **vibe check**: an archetype, a score, a roast (tone selectable), strengths, red/green flags, simple stats, and improvement quests. Results come from public data only, are stored per device, and can be shared as an image.

It is an entertainment-first profile explorer, not an official Instagram analytics tool. It never claims to show reach, impressions, saves, or audience demographics.

## 2. Objectives and Measurable Targets

| Objective | Target |
| --- | --- |
| Fast result | Quick Scan finishes in ≤ 40 s typical (excluding rate-limit cooldowns); a cached result opens in ≤ 3 s |
| Always a result | If at least the profile and 1 post were collected, the user always gets a report (AI result, or deterministic fallback) |
| Honest data | Every number shows its sample size; estimates are labeled; unsupported modules are never shown as successful |
| Resilient | One failed module never fails the whole scan; Instagram blocks degrade to cached or demo results, not a dead end |
| Free to run | Runs locally or on any free host with no paid dependency |
| Safe | Zero sensitive-trait inference; minors forced to Wholesome tone; private profiles refused |

## 3. Users

Primary: students and young social media users who want a fun, shareable look at their own or a friend's public profile. Secondary: creators and researchers who want quick public-data patterns. These are intended groups, not guarantees that every data category exists for every profile.

## 4. Scope

### 4.1 MVP (build now)

1. Username or URL input with validation.
2. Public-profile collection through a data source provider (§7).
3. Quick Scan and Full Scan modes (§9).
4. Background jobs with real stage-based progress.
5. MySQL storage of profiles, posts, collections, module results, statistics, reports.
6. Deterministic statistics (§11).
7. Groq-based two-pass vibe report with deterministic fallback, and an on-demand Profile Review (§12).
8. Report history per device, re-analysis from stored data without recollecting.
9. Share card (image), data opt-out/deletion, demo mode.

### 4.2 Later (only after MVP is stable)

Followers/Following samples, Stories, Highlights (login-gated), Custom mode, Roast Battle (two profiles), optional user accounts, Audio details.

### 4.3 Out of scope (never)

Private profiles; bypassing login, privacy, or security controls; asking users for Instagram passwords; direct messages; owner-only Insights; viewer or liker identities; reposts/shares, live, broadcast channels, fundraisers (no reliable source); guaranteed full follower/post/comment histories; any paid service.

## 5. Free-Only Policy

| Need | Free choice | Notes |
| --- | --- | --- |
| Collection | Instaloader (MIT) | Unofficial library; can be blocked. Isolated behind a provider interface |
| AI | Groq API free tier | Quotas can change; model name is configuration; never assume unlimited |
| Database | MySQL Community | SQLite allowed for local dev/tests only |
| Backend | FastAPI, SQLAlchemy, Alembic, Pydantic, HTTPX | All open-source |
| Jobs | Database-backed job table + one Python worker | No Redis or extra infrastructure in MVP |
| Images | Local disk cache via backend media proxy | No paid CDN or storage |
| Hosting | Docker Compose; any free host or local machine | Datacenter IPs are often blocked by Instagram; document this honestly |
| Share image | Client-side generation | No server-side rendering service |

No paid scraping API, proxy network, or hosted AI is part of v1. The provider interface (§7) allows other providers later, but none is required.

## 6. Core Workflow

1. **Submit:** user enters username/URL, tone (Wholesome / Medium / Unhinged), and depth (Quick / Full).
2. **Validate:** normalize and extract username; reject malformed input before any job is created.
3. **Reuse check:** if a collection of the same profile and depth exists and is under 24 hours old, reuse it.
4. **Collect:** the worker runs eligible modules through the active provider with request pacing.
5. **Store:** normalize and save with deduplication; record per-module status.
6. **Process:** compute statistics and the deterministic scores.
7. **Analyze:** two AI passes (Analyst, then Writer; Full adds batch notes first); validate output; fall back if needed.
8. **Present:** story-style result (see UI-UX.md), with data coverage available in an "Under the Hood" view.
9. **Revisit:** open past results; regenerate the report from stored data; compare two scans of the same profile.

## 7. Data Source Providers

Collection runs through a `DataSourceProvider` interface so no other part of the app depends on Instaloader.

| Provider | Purpose | Default |
| --- | --- | --- |
| `instaloader` | Live public data, no login | Yes |
| `demo` | Fixture profiles and fixture AI output for demos, tests, and block situations | Used when `DEMO_MODE=true`, or offered as a fallback |

Requirements:

- Verify the installed Instaloader version and the availability of each method at startup; mark modules `unsupported` if missing.
- Run Instaloader calls in the worker (blocking calls must never run in the API request path).
- **Collector concurrency = 1** globally. Enforce request pacing (random delay between requests) and bounded retries.
- **Circuit breaker:** on a 429, login redirect, or checkpoint, stop collection, mark remaining modules `restricted`, and enter a configurable cooldown (default 15 min) during which new scans serve cached results or offer demo mode instead of hammering Instagram.
- Never auto-retry permanent failures (not found, private).
- Login is **off by default**. Public-only data must be enough to produce a full vibe report. A server-side session, if ever enabled, is optional, uses a throwaway account owned by the operator, stays on the backend, and is never requested from users.
- Cache profile pictures and thumbnails through the backend media proxy because Instagram image URLs expire and block hotlinking.

## 8. Data Modules (22)

The 22-module registry stays in the backend for transparent coverage reporting. Classification: **Direct** (documented Instaloader method), **Conditional** (needs login or special access), **Derived** (computed from collected data), **Limited** (partial fields), **Unsupported** (no reliable source).

| # | Module | Class | Phase |
| --- | --- | --- | --- |
| 01 | Account/Profile | Direct | MVP |
| 02 | Followers | Conditional | Later |
| 03 | Following | Conditional | Later |
| 04 | Posts | Direct | MVP |
| 05 | Reels | Direct (subset of posts, no duplicate storage) | MVP |
| 06 | Comments/Replies | Limited (few posts, few comments) | MVP, optional |
| 07 | Likes | Derived (counts only; hidden counts treated as missing) | MVP |
| 08 | Stories | Conditional | Later |
| 09 | Highlights | Conditional | Later |
| 10 | Tagged Posts | Limited (attempted, never required) | MVP, optional |
| 11 | Mentions | Derived | MVP |
| 12 | Reposts/Shares | Unsupported | Never |
| 13 | Live/Broadcasts | Unsupported | Never |
| 14 | Locations | Derived | MVP |
| 15 | Hashtags | Derived | MVP |
| 16 | Audio/Music | Limited | Later |
| 17 | Collaboration/Branded | Derived (only when fields are exposed) | MVP |
| 18 | Broadcast Channels | Unsupported | Never |
| 19 | Fundraisers | Unsupported | Never |
| 20 | External Links | Direct | MVP |
| 21 | Analytics | Derived | MVP |
| 22 | History/Changes | Derived (snapshots) | MVP |

Rules:

- Modules marked Later or Never are still registered and reported with status `unsupported` or `skipped`, never silently omitted.
- A roast needs only modules 01 and 04. Everything else enriches it.
- The user-facing app groups modules into a few friendly sections (see UI-UX.md); the full table is shown only in the "Under the Hood" view.

## 9. Scan Modes and Limits

All limits are configuration values, validated against hard caps. They are product defaults, not guarantees about Instagram.

| Setting | Quick Scan (default) | Full Scan |
| --- | --- | --- |
| Posts (including Reels) | latest 24 | up to 100 |
| Post selection | most recent | 60% recent, 30% older spread across history, 10% top by public counters, deduplicated |
| Comments | top 3 posts × up to 8 comments | up to 10 posts × up to 15 comments |
| Tagged posts | up to 10, if accessible | up to 20, if accessible |
| Followers / Following / Stories / Highlights | not collected | not collected in MVP |
| AI | 2 calls (Analyst, Writer) | staged (batch size configurable) |

Custom mode is Later and, when added, is validated against the same hard caps. Backend identifiers remain `standard` (Quick), `deep` (Full), `custom`.

Every sampled module records: total count if known, records collected, limit, selection method, timestamp, whether partial, and the reason when known. A sample must never be presented as complete.

## 10. Status Model

**Module status (one list, used everywhere, including UI):**

| Status | Meaning |
| --- | --- |
| `pending` | Not started |
| `running` | In progress |
| `completed` | Collected or computed fully within its scope |
| `sampled` | A subset was collected under sampling rules |
| `partial` | Incomplete because of an error or limit |
| `restricted` | Blocked by privacy, login, or rate limits |
| `unsupported` | No reliable source exists |
| `failed` | Error while collecting |
| `skipped` | Not requested or not applicable |

Status is decided from the collection attempt and source conditions, never only from whether a table has rows.

**Job status:** `queued` → `running` → `completed` | `partial` | `failed`. A scan is `partial` when at least one module succeeded and at least one failed or was restricted; `failed` only when no usable data was collected.

**Progress:** show stage-based progress from backend status. Never show a fabricated percentage.

## 11. Statistics Requirements

Statistics are computed in Python from stored records before any AI call.

- **Profile:** followers, following, media count, collected post and Reel counts.
- **Content:** average and median likes and comments, top and bottom posts by public counters, content type mix, posting frequency, posting hour and weekday distribution.
- **Text:** hashtags per post, top hashtags, caption length distribution, top emojis, mention frequency.
- **Engagement estimate:** `((likes + comments) / followers) × 100`, computed per post then averaged (median also reported). Always labeled an estimate based on public counters, not reach-based.
- **Scores:** vibe score and six radar axes (Main Character, Chaos, Aesthetic, Consistency, Hype, Mystery) computed from documented deterministic formulas first; the AI may adjust only within a small bounded range.
- **History:** changes between two snapshots of the same profile (followers, posts, engagement, hashtags per post).

Accuracy rules: use available records only; missing or hidden values are never treated as zero; every metric carries its sample size and period; observed values and estimates are labeled differently.

## 12. AI Analysis

- **Provider:** Groq (free tier). Model, fallback model, limits, retries, and temperatures are environment variables. Never hard-code a model name.
- **Tone levels:** `wholesome`, `medium` (default), `unhinged`. Unhinged means sharper and funnier, never hateful, threatening, or cruel.
- **Two passes for every scan.** Pass 1, the **Analyst**, reads the full profile dossier (bio, captions, hashtags, post timeline, comment sample, statistics, previous snapshot) and produces a neutral, evidence-based analysis: profile type, niche, content themes, audience, branding, bio and hashtag review, engagement versus the account's size, strengths, weaknesses, and bounded score adjustments. Pass 2, the **Writer**, turns that analysis into the Gen-Z vibe check. Quick uses 2 model calls; Full adds batch notes before the Analyst's synthesis.
- **Python owns the facts.** Every statistic, the radar scores, the vibe score, the archetype, the seven baseline category scores, and the overall rating are computed in Python. The AI may adjust a category score by at most 15 points with a written reason; it cannot set the overall rating or change any fact.
- **Numbers:** the AI may quote real numbers. The backend verifies each one against the stored facts and rejects or repairs mismatches.
- **Output:** strict JSON validated with Pydantic, with bounded repair.
- **Fallback ladder:** repair, smaller retry, backup model, section merge, then templates; if the Analyst fails, Python builds the analysis so the Writer still runs. The user always receives a result, and the report records when a fallback was used.
- **Reuse and quota protection:** the saved analysis is reused for every tone and for the Profile Review; reports cache per collection and tone; AI calls are queued and rate-limited; cosmetic rerolls never call the model.
- **No model training.** Behavior comes from versioned prompts, a scoring rubric, few-shot examples, and a golden-set evaluation (AI Analysis §10).
- The Quick target of 40 seconds includes both passes; measure it in Phase 14 and adjust the target if free-tier latency requires.

**Report structure (replaces the old 20 sections):**

1. Archetype, profile type, tagline, vibe score, and a short tldr.
2. Full summary, plus a profile story entry for every topic that has data.
3. Roast lines (3–5).
4. Key findings and engagement observations (labeled estimates).
5. Strengths (including one sincere compliment) and red and green flags.
6. Improvement quests (3).
7. Limitations and data coverage.

**Evidence rule:** every roast line, flag, compliment, and quest references at least one real metric or post ID. Numbers in the text must match the stored facts. No invented facts, quotes, demographics, reach, or private information. Small or partial samples are called out.

Reports are versioned; regenerating never overwrites earlier reports. Regeneration from stored data does not require new collection unless the data is insufficient or the user asks for a refresh.

**Profile Review (v2.1).** A deeper, coach-style review of a finished scan, generated only when the user asks for it, from the saved analysis (no new collection and no second Analyst call). It contains: profile type and niche; an overall rating built from seven categories (bio, content, consistency, engagement, hashtags, audience interaction, branding), each with a reason and evidence; strengths and weaknesses; ranked quick wins; a 4-week plan; best posting hours and days (only with enough dated posts); hashtag keep, drop, and try lists; caption tips; content ideas; and 1–2 bio rewrites. Every item is evidence-based and says why it matters for this profile; generic advice is rejected; there are no growth guarantees and no medical, legal, or financial advice; the same safety rules as the vibe check apply; it never roasts. It is cached per collection, capped per device and IP each day, and falls back to a rule-based review when the AI fails. Details: AI Analysis §10.3 and API §4.6.

## 13. Safety, Privacy, and Legal

1. **Roast habits and content only** (captions, hashtags, posting times, emoji use, aesthetics, bio wording, engagement patterns).
2. **Never roast or infer:** body or appearance, race, ethnicity, religion, caste, nationality, gender identity, sexuality, disability, health, mental health, politics, relationships, family, finances, or any sensitive trait.
3. **Minors:** if signals suggest the owner may be under 18, force Wholesome tone and disable Unhinged.
4. **Private or restricted profiles:** refuse politely; never bypass privacy.
5. **No surveillance features:** no follower-identity lists, no viewer tracking, no media downloading for others.
6. **Output check:** after every AI response run a banned-topic check; on a hit, retry once, then use the fallback.
7. **Opt-out:** a "remove my data" action deletes stored collections, reports, and cached images for a username immediately.
8. **Retention:** collections and reports are kept 30 days by default (configurable), then purged automatically.
9. **Instagram terms:** automated collection may conflict with Instagram's terms and may be blocked at any time. The product must say it uses only public information, must degrade gracefully, and must not be marketed as an official Instagram service.
10. **Secrets:** API keys and database credentials live only in backend environment variables.
11. **Users:** no accounts in v1. An anonymous random device ID (stored in the browser) scopes history. Per-IP and per-device daily scan caps (configurable) protect the free quotas.

## 14. History and Data Reuse

- Every scan is a snapshot with its own collection ID, mode, timestamps, requested and completed modules, limits, counts, and errors.
- Snapshots are reusable for new reports, recalculated metrics, and history comparisons. Show the age of the data.
- Comparison ("Glow-Up") is only offered between two scans of the same profile.
- Interrupted jobs preserve completed work; failed collections never erase earlier stored data.

## 15. Functional Requirements

| ID | Requirement |
| --- | --- |
| FR-01 | Accept username or profile URL; normalize and validate before creating a job |
| FR-02 | Distinguish invalid input, not found, private, rate-limited, and temporary failures |
| FR-03 | Offer tone (3 levels) and depth (Quick/Full) |
| FR-04 | Run collection as a background job through the active provider |
| FR-05 | Track status per module and per job, with stage-based progress |
| FR-06 | Enforce configurable limits and global collector concurrency of 1 |
| FR-07 | Apply circuit breaker and cooldown on Instagram blocks |
| FR-08 | Store data in MySQL with deduplication (Post and Reel stored once) |
| FR-09 | Compute statistics and scores deterministically |
| FR-10 | Generate a validated report with deterministic fallback |
| FR-11 | Save report versions; allow regeneration from stored data |
| FR-12 | Reuse collections under 24 h old |
| FR-13 | Provide per-device history and snapshot comparison |
| FR-14 | Provide media proxy with host allow-list and disk cache |
| FR-15 | Provide demo mode |
| FR-16 | Provide data opt-out, 30-day retention, and rate limits |
| FR-17 | Provide share-card export |
| FR-18 | Report data coverage for all 22 modules in the "Under the Hood" view |

**FR-19 — Profile Review.** The user can request a deeper, evidence-based review of a finished scan (profile type, rating, strengths, weaknesses, improvement plan). It is generated on demand from the saved analysis, never roasts, is cached, is capped per device and IP, and has a deterministic fallback. (FR-10 now covers both AI passes.)

## 16. Non-Functional Requirements

- **Performance:** no long-running browser requests; AI requests use prepared summaries, never the whole database; indexed queries.
- **Reliability:** AI failure never invalidates collected data; partial results are retained and labeled; database errors never produce a false success.
- **Maintainability:** collection, statistics, AI, and presentation are separate; the 22 modules are independently maintainable; limits and model settings are configuration.
- **Security:** Pydantic validation on all input; CORS limited to the frontend origin; AI and caption text rendered with `textContent`; HTTPS in production; the media proxy accepts only Instagram CDN hosts with size and type limits.
- **Accessibility and compatibility:** modern desktop and mobile browsers; keyboard support; respects reduced-motion settings.

## 17. Failure Scenarios

| Scenario | Behavior |
| --- | --- |
| Invalid username or URL | Inline friendly validation error; no job created |
| Profile not found | Not-found screen; job marked failed |
| Private profile | Polite refusal; no bypass |
| Rate limit, login redirect, or checkpoint | Circuit breaker, cooldown, cached or demo result offered |
| One module fails | Others continue; module marked `failed` or `restricted`; scan can be `partial` |
| Not enough posts | Report with a clear low-sample label |
| Worker interruption | Completed work preserved; job resumable |
| AI error, quota, or invalid output | Bounded retry, then deterministic fallback report |
| Database error | Logged; never shown as success |
| No collected data | Explain that nothing can be analyzed; offer demo |

## 18. User Interface Summary

Details live in UI-UX.md. Product-level requirements: three routes (landing, scan, result); a story-style swipeable result; bottom sheets for details, settings, history, sharing, and the Full Review; dark-first Gen-Z visual design with rich but skippable motion; loading, empty, error, partial, and restricted states on every data screen; mobile-first layout.

## 19. Decisions (all resolved)

| Item | Decision |
| --- | --- |
| Product name | InstaVibe (single config constant) |
| App users | No accounts in v1; anonymous device ID |
| Deployment | Docker Compose; local or free host; no paid services |
| Retention | 30 days, configurable; opt-out deletes immediately |
| Export | Share image only in v1 |
| Roles | None in v1 |
| AI model | Configurable Groq model via environment variable |
| Instagram login | Off by default; public-only is sufficient |
| Max limits | Quick 24 posts; Full 100 posts; hard caps in configuration |

**Added decisions (v2.1):** AI runs in two passes (Analyst, Writer); the Profile Review is on demand; daily review caps (`DAILY_REVIEWS_PER_DEVICE`, `DAILY_REVIEWS_PER_IP`) are set from measured token use; numbers in AI text are verified against the stored facts instead of being forbidden.

## 20. Acceptance Criteria

- A valid public profile (or demo profile) produces a result; Quick Scan typically finishes in ≤ 40 s and a cached result opens in ≤ 3 s.
- Invalid input never creates a job.
- All 22 modules have a visible status in "Under the Hood"; no empty or unsupported module appears as completed.
- Progress comes from backend status with no invented percentages.
- A scan with partial data still returns a labeled report.
- Instagram blocks trigger cooldown and a cached or demo alternative, never repeated hammering.
- AI failure still returns a fallback report; reports are versioned.
- Every roast line, flag, and quest references real evidence; banned-topic and minor rules pass automated fixture tests.
- Private profiles are refused; opt-out deletes data and cached images; retention purge works.
- Media loads only through the proxy and rejects non-Instagram hosts.
- No paid service is needed to run the whole app.

* [ ] Every scan runs the Analyst, then the Writer; every number in AI text matches the stored facts; the AI never sets the scores, the archetype, or the overall rating.
* [ ] The Profile Review is available on demand for finished scans, is evidence-based, capped, cached, never roasts, and always returns a result (fallback if needed).

## 21. Future Enhancements (free only)

Followers/Following samples, Stories and Highlights through an optional operator session, Custom mode, Roast Battle, optional accounts, leaderboard of demo-safe profiles, PWA install.

## 22. Related Documents

`UI-UX.md`, `TRD.md`, `Architecture.md`, `API.md`, `Database.md`, `Ai Analysis.md`, `Security.md`, `Testing.md`, `Development Phases.md`. (Data collection details are in API §9–10.) Update them to match this PRD, using the same status names, mode names, and limits.
