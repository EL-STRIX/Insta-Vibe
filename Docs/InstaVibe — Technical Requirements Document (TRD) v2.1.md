# InstaVibe — Technical Requirements Document (TRD) v2.1

**Replaces:** TRD.md v1.0 **Aligned with:** PRD v2.1 **Rule:** Every tool, library, and service listed here is free and open-source. No paid dependency is required.

**What changed in v2.1:** only the lines that conflicted with the deeper AI design: two-pass AI with number verification and a reusable saved analysis (§7), the on-demand Profile Review and its job type (§5.1, §7), review endpoints and caps (§4.1), new settings (§12), baseline category scores (§8), tests and acceptance (§16, §18). Matches AI Analysis v2.1, API v2.1, Database v2.1, and PRD v2.1.

---

## 1. Technical Overview

InstaVibe is a Python + FastAPI backend with a separate Python worker, a MySQL database, a provider-based Instagram collector (Instaloader first), Groq for AI, and a vanilla HTML/CSS/JavaScript frontend with no build step.

**Principles**

1. Keep infrastructure minimal: three processes (API, worker, MySQL). No Redis, no message broker.
2. Isolate every unreliable dependency (Instagram, Groq) behind an interface with a fallback.
3. Never run blocking collection or AI work inside an API request.
4. Configuration, limits, and model names live in environment variables, never in code.
5. Missing data is never zero.

## 2. Technology Stack

| Layer | Technology | Notes |
| --- | --- | --- |
| Frontend | HTML5, CSS3, vanilla JS (ES modules) | No framework, no bundler |
| Backend | Python 3.11+ , FastAPI, Uvicorn | Version verified against all dependencies at setup |
| Collection | Instaloader behind `DataSourceProvider` | Plus `demo` provider |
| Database | MySQL 8.0+ (InnoDB) | SQLite allowed for unit tests only |
| ORM and migrations | SQLAlchemy 2.x, Alembic |  |
| Validation and settings | Pydantic v2, pydantic-settings |  |
| AI | Groq Python SDK (free tier) | Model from environment |
| HTTP client | HTTPX | Media proxy and any outbound calls |
| Rate limiting | slowapi (per IP) + DB counters (daily caps) |  |
| Jobs | Database-backed queue + one Python worker |  |
| Packaging | Docker and Docker Compose | Optional for local dev, recommended for deploy |
| Quality | pytest, ruff, GitHub Actions (free tier) |  |
| Frontend libraries (optional) | `canvas-confetti`, `html-to-image` | Pinned versions, self-hosted files |

Exact versions are pinned during project setup (`requirements.txt` generated after install and tested). Do not guess versions in advance.

## 3. Runtime Architecture

| Process | Responsibility |
| --- | --- |
| `api` | FastAPI: validation, job creation, status, reports, media proxy, static frontend files |
| `worker` | Claims jobs and runs collection, statistics, AI analysis, purge tasks |
| `mysql` | Persistent storage and the job queue |

The frontend is static and can be served by FastAPI (`StaticFiles`) or any free static host. The API and worker share the same codebase and database; they communicate only through the database.

## 4. Backend Requirements

### 4.1 FastAPI

- Routers by domain: `vibes`, `collections`, `reports`, `history`, `media`, `profiles` (opt-out), `health`.
- Consistent JSON envelope: `{ success, message, data }` for success and `{ success: false, error: { code, message, details? } }` for errors. Stable machine-readable error codes (e.g. `INVALID_PROFILE`, `PROFILE_PRIVATE`, `RATE_LIMITED`, `COOLDOWN_ACTIVE`, `AI_UNAVAILABLE`).
- Never return stack traces or file paths; log them server-side with a request ID.
- `GET /health` (process and database check) and `GET /health/worker` (last heartbeat age).
- CORS limited to `FRONTEND_ORIGIN`.
- Pagination on all list endpoints with a hard maximum page size.
- Anonymous identity: `X-Device-Id` header (UUID v4 validated by regex). All history and ownership checks use it. It is a convenience scope, not authentication.
- Rate limits: per-IP request limiter (slowapi) and per-device and per-IP **daily new-scan caps** counted from the database.

**v2.1:** add `POST /vibes/{id}/review` and `GET /vibes/{id}/review` (API §4.6) with a separate daily review cap (counter kind `review`, `DAILY_REVIEWS_PER_DEVICE` and `DAILY_REVIEWS_PER_IP`); `GET /vibes/{id}` also returns `collection.provider` and `review_state`.

### 4.2 Provider interface

```python
class DataSourceProvider(Protocol):
    name: str
    def capabilities(self) -> dict[str, str]: ...        # module -> direct|conditional|derived|limited|unsupported
    def get_profile(self, username: str) -> ProfileData: ...
    def iter_posts(self, username: str, limit: int, strategy: str) -> Iterator[PostData]: ...
    def get_comments(self, shortcode: str, limit: int) -> list[CommentData]: ...
    def get_tagged_posts(self, username: str, limit: int) -> list[PostData]: ...
```

- Providers raise typed exceptions only: `ProfileNotFound`, `ProfilePrivate`, `RateLimited`, `LoginRequired`, `TemporaryFailure`, `Unsupported`. Core code never imports Instaloader.
- `InstaloaderProvider` verifies the installed version and method availability at startup and reports modules it cannot serve as `unsupported`.
- `DemoProvider` serves fixture profiles from JSON files and fixture AI output. Enabled by `DEMO_MODE=true` or chosen as a fallback.
- Extra providers can be added later without changing the rest of the app. None is required.

### 4.3 Instaloader rules

- Public-only, logged-out by default. Public data alone must be enough for a full report.
- Use the Python module interface, not shell commands.
- Instaloader is synchronous: call it only in the worker, never in the API process.
- Set `max_connection_attempts` low and disable its internal indefinite waiting where possible so the worker controls retry and cooldown behavior.
- **Collector concurrency is 1** across all workers (enforced by the database lock in §5.3).
- Random delay between requests (`REQUEST_DELAY_MIN`/`MAX`); bounded retries; no retries for permanent failures.
- **Circuit breaker:** on `RateLimited`, `LoginRequired` (when unexpected), or checkpoint, stop, mark remaining modules `restricted`, store a `cooldown_until` timestamp, and refuse new live collections until it passes (serve cached results or offer demo).
- Never bypass access controls. Never request user credentials. A server-side session, if ever used, is optional, operator-owned, and kept on the backend.

## 5. Background Jobs

### 5.1 Job table (see Database.md for columns)

States: `queued` → `running` → `completed` | `partial` | `failed`. Types: `collection`, `ai_analysis`, `ai_review`, `purge`.

### 5.2 Claiming and recovery

- Worker claims one job with `SELECT ... WHERE status='queued' ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED` inside a transaction (requires MySQL 8.0+), then sets `status='running'`, `locked_by`, `heartbeat_at`.
- Worker updates `heartbeat_at` every `JOB_HEARTBEAT_SECONDS`.
- A recovery step requeues jobs that are `running` with a heartbeat older than `JOB_STALE_SECONDS`, up to a retry limit, then marks them `failed`.
- Every job and every module write is **idempotent**: use unique keys and upserts so retries never duplicate data.
- Job and module status writes are committed as work progresses so the frontend sees real stage progress.

### 5.3 Single collector lock

Use a one-row `system_state` table (or MySQL `GET_LOCK('collector', 0)`) so only one collection runs at a time. Other collection jobs stay `queued`. AI-only jobs may run in parallel with collection.

### 5.4 Pipeline order inside a collection job

Profile → posts (and Reels, deduplicated) → optional comments → optional tagged → derived modules → statistics → enqueue `ai_analysis`. A failed optional module never stops the pipeline.

## 6. Database Requirements

- MySQL 8.0+, InnoDB, **`utf8mb4` with `utf8mb4_unicode_ci`** for every database, table, and connection (captions contain emoji).
- All timestamps stored in UTC (`DATETIME(6)`); the frontend formats to local time.
- Dedicated app user with least privilege; never connect as `root` in any environment.
- Natural unique keys for deduplication: `(profile_id, shortcode)` for posts; `(post_id, comment_external_id)` for comments; `(collection_id, module_key)` for module results.
- JSON columns for AI reports and flexible module metadata.
- Indexes on foreign keys, `(profile_id, created_at)`, job `(status, created_at)`, and `device_id`.
- Missing counts stored as `NULL` (hidden likes, unavailable fields), never `0`.
- Alembic for all schema changes; every migration reviewed and tested up and down on a fresh database.
- **Retention purge:** a scheduled `purge` job deletes collections, reports, and cached images older than `RETENTION_DAYS`. The opt-out endpoint deletes immediately for a username.

**v2.1:** build exactly Database v2.1: `analysis_stages` with kinds `batch`, `analysis`, `synthesis`, `review` and `batch_no NOT NULL DEFAULT 0` (NULL would break the unique key); `vibes.review_state`; job type `ai_review`; `scan_counters.counter` (`scan`, `review`).

## 7. AI Integration (Groq)

- Backend only; the key comes from the environment and is never logged.
- Model name, fallback model, per-pass temperatures, output token limits, batch size, timeouts, job budget, and retries are configuration (§12).
- **Two passes for every scan.** The **Analyst** (Pass 1) receives a dossier within `AI_ANALYST_CHAR_BUDGET`: the full bio, captions up to `AI_ANALYST_CAPTION_CHARS`, the timeline, the comment sample, the previous snapshot, the baseline category scores, and the rubric text; temperature `AI_TEMPERATURE_ANALYST`. The **Writer** (Pass 2) receives the saved `analysis`, the facts, and standout posts within `AI_WRITER_CHAR_BUDGET`; temperature by tone. **Quick = 2 calls. Full = Analyst batches, one synthesis call, then the Writer.**
- Strict JSON (JSON mode where the model supports it), validated with Pydantic, then checked for: number verification against the facts (`numbers.py`, tolerance `AI_NUMBER_TOLERANCE_PCT`), evidence references, topic coverage, rubric limits (`AI_SCORE_ADJUST_MAX`), banned topics, specificity, and consistency between the passes.
- Handling: timeouts; exponential backoff with jitter on 429 and 5xx; honor `retry-after`; bounded retries; a small in-process semaphore so the free quota is not burst.
- **Fallback ladder per pass:** repair, smaller retry, backup model, section merge, then templates. If the Analyst fails, Python builds the analysis so the Writer still runs; if the Writer fails, the template composer writes the report. A scan never ends without a report when usable data exists.
- **Reuse:** save the `analysis` in `analysis_stages` (kind `analysis`) and reuse it for every tone and for the review; cache reports by `(collection_id, tone, schema_version, prompt_version)`; cosmetic rerolls never call the model.
- **Profile Review:** generated on demand by the `ai_review` job (`POST /vibes/{id}/review`) from the saved analysis; `AI_REVIEW_PREWARM=false` by default; stored in `analysis_stages` (kind `review`); template fallback.
- Model choice: use the strongest free-tier instruction-following model for all prompts and a smaller one as the fallback; check its current context window and per-minute and per-day limits before setting budgets.
- Log provider, model, token usage, latency, ladder level, and status; never log prompts containing user text at INFO.
- Prompts are versioned files (`PROMPT_VERSION`); every change goes through the golden-set evaluation (AI Analysis §10.5).

## 8. Statistics Module

- Pure Python (`statistics`, `collections`); no pandas needed for MVP.
- Functions are pure and unit-tested with fixtures: averages and medians, posting histograms, hashtag and emoji counts, engagement estimate, radar axes, vibe score, glow-up deltas.
- Every result returns `{ value, sample_size, period, is_estimate }`.
- Score formulas are documented in `Ai Analysis.md` and covered by tests so they stay stable.

**v2.1:** the statistics module also computes the seven baseline category scores, applies the size-band configuration and category weights, and derives the overall rating and its label (AI Analysis §3.1, §10.1). The AI cannot set the overall rating.

## 9. Media Proxy

- `GET /media/proxy?u=<url>`: fetch with HTTPX only if the host matches an allow-list of Instagram CDN host suffixes (configurable). Block redirects to other hosts, private IP ranges, and non-HTTP(S) schemes (SSRF protection).
- Enforce `MEDIA_MAX_BYTES`, allowed content types (`image/jpeg`, `image/png`, `image/webp`), a short timeout, and a disk cache keyed by URL hash with long cache headers.
- On failure return a small placeholder response; the frontend falls back to an initial-letter avatar.
- Cached files are removed by the purge job and by opt-out.

## 10. Frontend Requirements

- Vanilla JS ES modules, hash router (`#/`, `#/scan/:id`, `#/vibe/:id`), no build step.
- API access only through `api.js` (fetch wrapper that adds `X-Device-Id`, handles the error envelope, and times out).
- **Polling:** every 1.5 s at first, backing off to 5 s; stop at a terminal status; pause when the tab is hidden; stop after a maximum duration with a friendly timeout state.
- Prevent duplicate submissions (disable control, keep an in-flight flag).
- Render all captions, AI text, and usernames with `textContent` or safe templating; never `innerHTML` with untrusted data.
- Respect `prefers-reduced-motion`; all animations skippable.
- Optional libraries are pinned and self-hosted (no runtime third-party script without a pinned version).
- Fonts from Google Fonts with `font-display: swap` and system fallbacks, or self-hosted.
- Share cards generated client-side; no server rendering.
- Details in UI-UX.md.

## 11. Security Requirements

- Secrets only in environment variables; `.env` in `.gitignore`; commit `.env.example` only.
- Pydantic validation on all inputs (username regex, URL normalization, enums for tone and depth, UUID format for device ID).
- Parameterized queries only (SQLAlchemy).
- CORS allow-list; HTTPS in production; security headers (`X-Content-Type-Options`, `Referrer-Policy`, a basic `Content-Security-Policy`).
- Request body size limits; pagination limits.
- Ownership checks: a device can read only its own vibes and reports (public share links, if added later, must be explicit and read-only).
- Safety rules (minors, sensitive traits, private profiles) enforced in code, not only in prompts. See Security.md.
- Logs exclude secrets and avoid unnecessary personal data.

## 12. Configuration (`.env.example`)

```env
APP_ENV=development
APP_HOST=127.0.0.1
APP_PORT=8000
FRONTEND_ORIGIN=http://localhost:8000

DATABASE_HOST=localhost
DATABASE_PORT=3306
DATABASE_NAME=instavibe
DATABASE_USER=instavibe_app
DATABASE_PASSWORD=change_me

DATA_PROVIDER=instaloader
DEMO_MODE=false
INSTALOADER_MAX_CONNECTION_ATTEMPTS=1
REQUEST_DELAY_MIN=2
REQUEST_DELAY_MAX=5
COOLDOWN_MINUTES=15

QUICK_MAX_POSTS=24
FULL_MAX_POSTS=100
QUICK_COMMENT_POSTS=3
QUICK_COMMENTS_PER_POST=8
CACHE_TTL_HOURS=24
RETENTION_DAYS=30
DAILY_SCANS_PER_DEVICE=5
DAILY_SCANS_PER_IP=20
DAILY_REVIEWS_PER_DEVICE=10
DAILY_REVIEWS_PER_IP=30
HASH_SALT=change_me

JOB_HEARTBEAT_SECONDS=10
JOB_STALE_SECONDS=90
JOB_MAX_RETRIES=2

GROQ_API_KEY=
GROQ_MODEL=
GROQ_FALLBACK_MODEL=
AI_TEMPERATURE_ANALYST=0.3
AI_TEMPERATURE_WHOLESOME=0.6
AI_TEMPERATURE_MEDIUM=0.8
AI_TEMPERATURE_UNHINGED=0.9
AI_TEMPERATURE_REVIEW=0.4
AI_MAX_OUTPUT_TOKENS_ANALYST=2500
AI_MAX_OUTPUT_TOKENS_WRITER=1800
AI_MAX_OUTPUT_TOKENS_REVIEW=3000
AI_BATCH_SIZE=12
AI_MAX_RETRIES=3
AI_CALL_TIMEOUT_SECONDS=45
AI_JOB_BUDGET_SECONDS=150
AI_ANALYST_POSTS_QUICK=24
AI_ANALYST_POSTS_FULL=60
AI_ANALYST_CAPTION_CHARS=600
AI_WRITER_CAPTION_CHARS=220
AI_ANALYST_CHAR_BUDGET=24000
AI_WRITER_CHAR_BUDGET=12000
AI_REVIEW_CHAR_BUDGET=16000
AI_REVIEW_PREWARM=false
AI_SCORE_ADJUST_MAX=15
AI_NUMBER_TOLERANCE_PCT=1
AI_OUTPUT_LANGUAGE=en
PROMPT_VERSION=2

MEDIA_CACHE_DIR=./media_cache
MEDIA_MAX_BYTES=3000000
```

Settings are loaded once through `pydantic-settings` and validated at startup; the app refuses to start on invalid or missing required values (except optional keys when `DEMO_MODE=true`).

## 13. Dependencies

| Package | Purpose |
| --- | --- |
| `fastapi`, `uvicorn` | API server |
| `instaloader` | Instagram provider |
| `sqlalchemy`, `alembic` | ORM and migrations |
| `pymysql` (one MySQL driver only) | MySQL connectivity |
| `pydantic`, `pydantic-settings` | Validation and settings |
| `groq` | AI provider SDK |
| `httpx` | Media proxy |
| `slowapi` | Per-IP rate limiting |
| `pytest`, `pytest-asyncio`, `ruff` (dev) | Tests and linting |

Add a dependency only when a real requirement needs it. Record the Instaloader version and the Groq model used in every collection and report row.

## 14. Development Environment

- Python 3.11+ virtual environment (`python -m venv .venv`). Activation: Windows `.venv\Scripts\activate`; macOS/Linux `source .venv/bin/activate`.
- MySQL 8.0+ locally or through Docker Compose.
- `docker-compose.yml` with services `mysql`, `api`, `worker`; one command (`docker compose up`) starts the stack; a seed command loads demo fixtures.
- Create a dedicated database user; never use `root` or an empty password outside throwaway local setups.
- Document honestly that Instagram often blocks datacenter and shared-host IPs; free hosting may therefore need Demo mode or cached results for live scans.

## 15. Logging and Observability

- Structured logs (JSON in production) with request ID, job ID, collection ID, module, status, duration.
- Log provider errors with typed exception names, not raw payloads.
- Track simple counters in the database or logs: scans started, completed, partial, failed, cooldown activations, AI fallbacks.

## 16. Testing and Code Quality

- Unit tests: input normalization, statistics, scores, status derivation, schema validation, banned-topic check, safety rules.
- Provider contract tests with `DemoProvider` and a mocked Instaloader; no live Instagram calls in CI.
- AI tests with a mocked Groq client: valid output, invalid JSON, quota error, timeout, fallback path.
- API tests with `httpx` test client: envelope shape, error codes, ownership, rate limits, media proxy allow-list and size limits.
- Worker tests: claim with `SKIP LOCKED`, stale-job recovery, idempotent retries, circuit breaker and cooldown.
- Migration test: upgrade and downgrade on a fresh database.
- `ruff` must pass; GitHub Actions runs lint and tests on every push.
- Code organized by responsibility, small modules, explicit exception handling, no unnecessary abstractions.

**v2.1 tests:** number verification (match, mismatch, tolerance, advice fields); rubric limits and overall-rating recomputation; the specificity check (banned generic phrases); the two-pass ladder including a Python-built analysis when the Analyst fails; review job states, cache, and daily cap; the evaluation harness with a mocked Groq client (CI) and a manual run with the free key.

## 17. Technical Constraints

1. Instaloader is unofficial and may break or be blocked at any time.
2. Groq quotas and models may change; the free tier is not unlimited.
3. Instagram image URLs expire; media must go through the proxy cache.
4. Collection limits are configurable but capped by hard maximums.
5. The system never depends on private Insights, logins from users, or any paid service.
6. The architecture must stay simple enough for one developer to run and maintain.

## 18. Technical Acceptance Criteria

- [ ] API, worker, and MySQL start with one command and pass `/health`.
- [ ] Core code does not import Instaloader outside `InstaloaderProvider`.
- [ ] `DEMO_MODE=true` produces a full result with no Instagram or Groq access.
- [ ] Only one collection runs at a time; others stay queued.
- [ ] A killed worker's job is recovered after the stale timeout without duplicate records.
- [ ] A rate-limit event triggers cooldown and cached or demo results instead of more requests.
- [ ] MySQL uses utf8mb4; emoji captions round-trip correctly.
- [ ] Missing counts are stored as `NULL` and shown as unavailable.
- [ ] Groq failure produces a fallback report; invalid output is rejected and retried within bounds.
- [ ] Media proxy rejects non-Instagram hosts, oversized files, and unsupported types.
- [ ] Rate limits and daily scan caps work; ownership is enforced by device ID.
- [ ] Retention purge and opt-out delete data and cached images.
- [ ] Lint and tests pass in CI; dependency versions are pinned and documented.

* [ ] Every scan runs the Analyst, then the Writer; Quick uses 2 model calls; the analysis is saved and reused by every tone and by the review.
* [ ] Number verification, rubric limits, and the overall-rating recomputation work and are unit-tested.
* [ ] `ai_review` jobs run on demand, are cached and capped, and fall back to a rule-based review.
* [ ] The golden-set evaluation runs with the mocked Groq client in CI and manually with the free key.

## 19. Related Documents

`PRD.md`, `UI-UX.md`, `Architecture.md`, `API.md`, `Database.md`, `Ai Analysis.md`, `Security.md`, `Testing.md`, `Development Phases.md`. Use these exact file names and keep status names, mode names, and limits identical to PRD v2.1. (Data collection details are in API §9–10.)
