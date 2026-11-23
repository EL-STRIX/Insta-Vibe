# InstaVibe — API Specification v2.1

**Replaces:** API.md v1.0 and data-collection details (merged into §9–§11 of this document) **Aligned with:** PRD v2.1, TRD v2.1, Architecture v2.1 **Base path:** `/api/v1` (health check at `/health`) **Rule:** free-only stack; no paid service anywhere.

**What changed in v2.1:** added the on-demand Profile Review endpoints (§4.6); the report now carries `profile_type`, `tldr`, `full_summary`, `profile_story`, and `topics_covered` (§5); `GET /vibes/{id}` now returns `collection.provider` and `review_state`; the daily cap can also apply to reviews. Matches AI Analysis v2.1.

---

## 1. Overview

The API accepts a scan request, returns a job-backed **vibe**, and exposes status, statistics, module coverage, reports, history, and glow-up comparisons. It never blocks on Instagram or Groq; the worker does that work (see Architecture.md).

The frontend should normally need only `POST /vibes` and `GET /vibes/{id}`. The remaining endpoints serve the "Under the Hood" sheet, history, regeneration, the on-demand Profile Review, and maintenance.

## 2. Conventions

| Topic | Rule |
| --- | --- |
| Format | JSON, `Content-Type: application/json`, UTF-8 |
| IDs | Opaque UUID strings (`vibe_id`). Never expose sequential database IDs |
| Identity | Header `X-Device-Id` (UUID v4) required on every `/api/v1` endpoint except `GET /meta` and `GET /media/proxy` |
| Ownership | A device sees only its own vibes. Another device's vibe returns `404 NOT_FOUND` (never 403) |
| Timestamps | ISO 8601 UTC (`2026-11-22T10:15:00Z`) |
| Pagination | `page` (from 1), `page_size` (default 20, max 50). Response: `{ items, page, page_size, total }` |
| Missing data | `null` means missing or unavailable. It is never `0` |
| Docs | OpenAPI UI enabled only when `APP_ENV=development` |

**Success envelope**

```json
{ "success": true, "message": "OK", "data": {} }
```

**Error envelope** (same as TRD)

```json
{ "success": false, "error": { "code": "INVALID_PROFILE", "message": "That is not a valid Instagram username or URL.", "details": {} } }
```

Messages are plain and neutral; the frontend maps `code` to its playful copy.

## 3. Shared Value Sets (use exactly these everywhere)

| Set | Values |
| --- | --- |
| `tone` | `wholesome`, `medium`, `unhinged` |
| `depth` | `quick`, `full` (stored internally as mode `standard` and `deep`) |
| Module / stage status | `pending`, `running`, `completed`, `sampled`, `partial`, `restricted`, `unsupported`, `failed`, `skipped` |
| Job / vibe status | `queued`, `running`, `completed`, `partial`, `failed` |
| Report state | `pending`, `ready`, `fallback`, `failed` |
| Stage keys | `resolve_profile`, `collect_posts`, `collect_comments`, `collect_tagged`, `derive`, `statistics`, `ai_analysis` |

**Review state** (Profile Review, §4.6): `none` (never requested), `pending`, `ready`, `fallback` (built from templates and baselines), `failed`.

## 4. Core Endpoints

### 4.1 Create a vibe

`POST /vibes`

```json
{ "profile": "https://instagram.com/some_user/", "tone": "medium", "depth": "quick" }
```

| Field | Rules |
| --- | --- |
| `profile` | Username or profile URL; normalized (lowercase, strip `@`, query, trailing slash). Username regex: letters, digits, `.`, `_`, 1–30 chars, not ending in `.` |
| `tone` | Optional, default `medium` |
| `depth` | Optional, default `quick` |

Behavior, in order:

1. Validate format only. The API does not contact Instagram.
2. Apply request rate limit and daily scan caps (per device and per IP).
3. **In-flight duplicate:** same device + username + depth already `queued` or `running` → return it (`200`, `existing: true`).
4. **Cache:** completed collection for the same username and depth under `CACHE_TTL_HOURS` old → create a vibe pointing to it; if a report for this tone exists the vibe is `completed` immediately, otherwise only an AI job is queued. Return `200` with `cached: true`.
5. **Cooldown:** if the collector is cooling down and no cache exists → `503 COOLDOWN_ACTIVE`.
6. Otherwise create the job and return `202 Accepted`.

```json
{ "success": true, "message": "Scan started", "data": {
  "vibe_id": "b3f1c2d4-...", "status": "queued", "cached": false, "existing": false,
  "tone_requested": "unhinged", "tone_applied": "unhinged", "poll_after_ms": 1500 } }
```

`tone_applied` can differ from `tone_requested` (for example Wholesome forced for a possible minor). Show a friendly note when it does.

### 4.2 Get a vibe (the main polling endpoint)

`GET /vibes/{vibe_id}`

```json
{ "success": true, "data": {
  "vibe_id": "b3f1c2d4-...",
  "status": "running",
  "poll_after_ms": 1500,
  "profile": { "username": "some_user", "full_name": "Some User", "avatar_url": "/api/v1/media/proxy?u=...", "is_verified": false },
  "tone_requested": "medium", "tone_applied": "medium", "depth": "quick",
  "stage": "collect_posts",
  "stages": [
    { "key": "resolve_profile", "status": "completed" },
    { "key": "collect_posts", "status": "running" },
    { "key": "collect_comments", "status": "pending" }
  ],
  "collection": { "collected_at": null, "age_hours": null, "from_cache": false, "posts_collected": 12, "provider": "instaloader" },
  "coverage_summary": { "completed": 3, "sampled": 1, "partial": 0, "restricted": 0, "unsupported": 4, "failed": 0, "skipped": 5, "pending": 9, "running": 0 },
  "error": null,
  "report_state": "pending", "review_state": "none",
  "report": null
} }
```

- `status` covers the whole pipeline: `completed` = report ready and all required stages fine; `partial` = report ready but some data missing; `failed` = no usable data (see `error`).
- Progress is **stage-based only**. There is no percentage and no "x of 22" counter.
- `error` (when failed) uses asynchronous codes such as `PROFILE_NOT_FOUND`, `PROFILE_PRIVATE`, `RATE_LIMITED`, `NO_DATA`.
- `report` is the object in §5 when `report_state` is `ready` or `fallback`.
- The frontend stops polling at `completed`, `partial`, or `failed`, and respects `poll_after_ms`.

`collection.provider` is `instaloader` or `demo`; the UI shows a "Demo data" stamp for `demo`. `review_state` is `none` until a review is requested (§4.6).

### 4.3 List this device's vibes

`GET /vibes?page=1&page_size=20` → paginated summaries: `vibe_id`, `username`, `avatar_url`, `status`, `archetype` and `aura` when ready, `vibe_score`, `created_at`, `tone_applied`, `depth`. Powers the "Past vibes" strip.

### 4.4 Report versions

| Endpoint | Purpose |
| --- | --- |
| `POST /vibes/{id}/reports` body `{ "tone": "unhinged" }` | Create a **new report version** from stored data. No Instagram collection. `202`. Same-tone request reuses the cached report (`200`) |
| `GET /vibes/{id}/reports` | List versions: `version`, `tone`, `state`, `created_at`, `model`, `fallback` |
| `GET /vibes/{id}/reports/{version}` | Full report |

Reports are never overwritten. Regeneration is rejected with `409 VIBE_NOT_READY` until the data stage has finished.

### 4.5 Retry

`POST /vibes/{id}/retry`: allowed only when the vibe is `failed`, or the report is `failed`/`fallback`, and the retry limit (`JOB_MAX_RETRIES`) is not exhausted. Retries the AI step if collected data exists; otherwise requeues collection (subject to cooldown and daily caps). Idempotent: a second call while a job is active returns the active job. Errors: `409 VIBE_NOT_READY`, `429 DAILY_LIMIT_REACHED`, `503 COOLDOWN_ACTIVE`.

### 4.5b Glow-Up comparison

`GET /vibes/{id}/glowup/{other_id}`: both vibes must belong to this device and the same username, otherwise `422 GLOWUP_MISMATCH`. Returns deltas for `vibe_score`, each radar axis, `hashtags_per_post`, `posts_per_week`, `engagement_estimate` (flagged `is_estimate`), plus each side's sample size and collection date. Because limits may differ, the response includes `comparable: false` with a reason when depths or sample sizes differ greatly.

### 4.6 Profile Review (on demand)

The Profile Review is a deeper, coach-style review (profile type, rating, strengths, weaknesses, improvement plan; AI Analysis §10.3). It is generated only when the user opens it, from the analysis already saved for the vibe. No recollection happens.

`POST /vibes/{id}/review`

- Allowed when the vibe `status` is `completed` or `partial` and its analysis exists; otherwise `409 VIBE_NOT_READY`.
- If a review for the same collection, schema version, and prompt version already exists, returns `200` with `review_state: "ready"` (cached).
- Otherwise returns `202` with `review_state: "pending"` and `poll_after_ms`. Repeated calls while pending return the same pending job (idempotent).
- Counts toward the per-IP request limit and a daily review cap per device and IP (`DAILY_REVIEWS_PER_DEVICE`, `DAILY_REVIEWS_PER_IP`); over the cap returns `429 DAILY_LIMIT_REACHED` with `details.scope: "review"`. Cached reviews do not count.

`GET /vibes/{id}/review`

```json
{ "success": true, "data": {
  "review_state": "ready", "poll_after_ms": null,
  "review": {
    "profile_type": { "label": "personal creator", "confidence": "medium" },
    "niche": { "primary": "street and golden-hour photography", "secondary": ["travel"] },
    "rating": { "overall": 74, "label": "Solid, with clear upside",
      "categories": { "bio": { "score": 62, "baseline": 70, "reason": "...", "evidence": ["metric:bio_length"] } } },
    "summary": "...",
    "strengths": [ { "text": "...", "evidence": ["..."] } ],
    "weaknesses": [ { "text": "...", "evidence": ["..."] } ],
    "improvement_plan": { "quick_wins": [], "thirty_day_plan": [], "posting_times": {}, "hashtag_strategy": {}, "caption_tips": [], "content_ideas": [], "bio_rewrite": {} },
    "limitations": ["Public data only; no Instagram Insights"],
    "meta": { "model": "<configured>", "prompt_version": 2, "fallback": false } } } }
```

- The full `review` object is defined in AI Analysis §6.3 (all seven categories, plan, tips, bio rewrite). `rating.overall` and its label are computed by the backend, never by the model.
- While `pending`, `review` is `null` and the client polls by `poll_after_ms`. Never requested: `review_state: "none"`, `review: null`. A failed review shows `review_state: "failed"` with `error`; `fallback` means a template-built review.
- Tips and weaknesses always carry `why` and `evidence`; the backend rejects generic advice before it is returned.

## 5. Report Object

```json
{ "version": 1, "tone": "medium", "state": "ready",
  "archetype": { "key": "aesthetic_overthinker", "name": "The Aesthetic Overthinker", "tagline": "...", "alt_taglines": ["...", "...", "..."], "aura": "dusk-violet" },
  "profile_type": { "label": "personal creator", "niche": "street and golden-hour photography", "confidence": "medium" },
  "vibe_score": 82,
  "tldr": "<= 35 words",
  "full_summary": "90-170 words covering the whole profile",
  "profile_story": [ { "topic": "identity", "headline": "<= 8 words", "text": "<= 45 words", "chips": ["..."], "evidence": ["post:ABC123"] } ],
  "roast_lines": [ { "text": "...", "evidence": ["post:ABC123", "metric:hashtags_per_post"] } ],
  "radar": { "main_character": 70, "chaos": 40, "aesthetic": 88, "consistency": 55, "hype": 62, "mystery": 30 },
  "red_flags": [ { "text": "...", "evidence": ["..."] } ],
  "green_flags": [ { "text": "...", "evidence": ["..."] } ],
  "plot_twist": { "text": "...", "evidence": ["..."] },
  "key_findings": [ { "text": "...", "evidence": ["..."] } ],
  "engagement_notes": [ { "text": "...", "is_estimate": true, "evidence": ["..."] } ],
  "quests": [ { "title": "...", "why": "...", "xp": 50 } ],
  "limitations": ["Based on 18 sampled posts", "Followers not collected"],
  "topics_covered": ["identity", "numbers"],
  "meta": { "provider": "groq", "model": "<configured>", "fallback": false, "created_at": "2026-11-22T10:20:00Z", "prompt_version": 2, "schema_version": 2 } }
```

Rules: every `text` item has at least one `evidence` reference (`post:<shortcode>` or `metric:<key>`); `vibe_score` and `radar` come from deterministic formulas, never from the model; numbers inside the text are real values that the backend has verified against the stored facts (AI Analysis §7), so the API always returns final text, never placeholders; `profile_type` comes from the analysis pass; `topics_covered` lists the topics present in `profile_story`; `meta.fallback=true` marks a template-built report; facts, estimates, and interpretation are never mixed without labels.

## 6. Detail Endpoints ("Under the Hood")

| Endpoint | Returns |
| --- | --- |
| `GET /vibes/{id}/modules` | All 22 modules (§9 registry) with status, records collected, sampling info, `message` |
| `GET /vibes/{id}/modules/{module_key}` | One module: status, sampling object, limitations, records (paginated). Unsupported or restricted modules return their real status with an empty `items` list, never invented data. Unknown key → `404 MODULE_UNKNOWN` |
| `GET /vibes/{id}/posts` | Paginated posts. Filters: `type` (`image`, `video`, `carousel`, `reel`), `sort` (`date`, `likes`, `comments`). Missing counts are `null` |
| `GET /vibes/{id}/statistics` | Array of metric objects (below) |

**Module row**

```json
{ "key": "followers", "number": 2, "status": "skipped", "class": "conditional", "records_collected": 0,
  "sampling": null, "message": "Needs an Instagram login; not collected in this version" }
```

**Sampling object** (present for any sampled or partial module)

```json
{ "total_known": 412, "collected": 24, "limit": 24, "method": "recent+older+top", "collected_at": "2026-11-22T10:15:00Z", "partial": false, "reason": null }
```

**Metric object**

```json
{ "key": "engagement_rate", "value": 2.7, "sample_size": 24, "period": "last 24 posts", "is_estimate": true, "formula": "((likes+comments)/followers)*100, per post then averaged" }
```

## 7. Maintenance and Utility Endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /meta` | Public. Returns `demo_mode`, tones, depths, current limits, `cooldown_until` (or null), demo profile usernames, schema and app version. Lets the frontend adapt without hard-coding |
| `GET /media/proxy?u=` | Public. Fetches and caches Instagram images. Allow-listed CDN hosts only; types `image/jpeg`, `image/png`, `image/webp`; size cap `MEDIA_MAX_BYTES`; short timeout; long cache headers. Errors: `422 MEDIA_FORBIDDEN_HOST`, `422 MEDIA_TOO_LARGE`; on upstream failure returns a placeholder image with `200` |
| `DELETE /profiles/{username}/data` | Opt-out. Deletes stored collections, reports, vibes, and cached images for the username across all devices. Rate-limited. Returns counts deleted |
| `GET /health` | Process and database check (no auth) |
| `GET /health/worker` | Last worker heartbeat age and cooldown state (no auth) |

## 8. Errors

| HTTP | Code | When |
| --- | --- | --- |
| 400 | `DEVICE_ID_REQUIRED` | Missing or malformed `X-Device-Id` |
| 404 | `NOT_FOUND` | Unknown vibe, or one owned by another device |
| 404 | `MODULE_UNKNOWN` | Module key not in the registry |
| 409 | `VIBE_NOT_READY` | Action needs finished data |
| 422 | `INVALID_PROFILE` | Bad username or URL |
| 422 | `INVALID_PARAMETER` | Bad tone, depth, pagination, or filter |
| 422 | `GLOWUP_MISMATCH` | Vibes are not comparable |
| 429 | `RATE_LIMITED` | Per-IP request limit. Include `Retry-After` |
| 429 | `DAILY_LIMIT_REACHED` | Daily scan or review cap for device or IP (details.scope: scan or review). Include `details.resets_at` |
| 503 | `COOLDOWN_ACTIVE` | Instagram cooldown and no cache. `details`: `cooldown_until`, `alternatives: ["cached", "demo"]` |
| 503 | `AI_UNAVAILABLE` | Only when even the fallback cannot run |
| 500 | `INTERNAL_ERROR` | Unexpected; message is generic, details are logged with a request ID |

Asynchronous failures are not HTTP errors; they appear in `GET /vibes/{id}` as `status: failed` with `error.code` in: `PROFILE_NOT_FOUND`, `PROFILE_PRIVATE`, `RATE_LIMITED`, `NO_DATA`, `COLLECTION_FAILED`. Never return stack traces, file paths, or secrets.

## 9. Module Registry (Data Collection Specification)

All 22 modules are application-level categories, not 22 Instaloader endpoints. **Classes:** Direct (documented method), Conditional (needs login or special access), Derived (computed from collected data), Limited (partial fields), Unsupported (no reliable source). Every module always has a status row, including Later and Unsupported ones.

| # | `module_key` | Class | Phase | Source | Notes and limitation |
| --- | --- | --- | --- | --- | --- |
| 01 | `profile` | Direct | MVP | `Profile.from_username()` | Username, name, bio, avatar, counts, privacy, verified, business category, external link. Some fields may be missing |
| 02 | `followers` | Conditional | Later | `Profile.get_followers()` | Needs login; never promise full lists |
| 03 | `following` | Conditional | Later | `Profile.get_followees()` | Needs login; same limits |
| 04 | `posts` | Direct | MVP | `Profile.get_posts()` | Shortcode, caption, timestamp, type, counts, hashtags, mentions, tagged users, location, carousel info |
| 05 | `reels` | Direct, limited | MVP | `Profile.get_reels()` if the installed version supports it, otherwise video posts classified as Reels | Stored once with posts; metadata may be thinner |
| 06 | `comments` | Limited | MVP, optional | `Post.get_comments()` | Few posts, few comments; replies only when exposed; never assume completeness |
| 07 | `likes` | Derived | MVP | Post like counts | Counts only; hidden counts are `null`; no liker identities; not Insights |
| 08 | `stories` | Conditional | Later | Instaloader stories | Needs login; expired stories unrecoverable |
| 09 | `highlights` | Conditional | Later | `Instaloader.get_highlights()`, `Highlight.get_items()` | Needs login; max 10 highlights × 5 items when enabled |
| 10 | `tagged-posts` | Limited | MVP, optional | `Profile.get_tagged_posts()` | Attempted, never required; only what Instagram returns |
| 11 | `mentions` | Derived | MVP | Captions, bio, comments | Not a global mention search |
| 12 | `reposts` | Unsupported | Never | none | No reliable method; never show counts or identities |
| 13 | `live` | Unsupported | Never | none | No live archives or viewers |
| 14 | `locations` | Derived | MVP | Post location metadata | Never infer missing geotags; no assumed GPS |
| 15 | `hashtags` | Derived | MVP | Posts and captions | Only hashtags in collected content |
| 16 | `audio` | Limited | Later | Reel metadata | Titles and attribution not guaranteed; never infer from video |
| 17 | `collaboration` | Derived | MVP | Exposed sponsor and co-author fields | Never classify as sponsored from caption wording alone |
| 18 | `broadcast-channels` | Unsupported | Never | none | No membership or messages |
| 19 | `fundraisers` | Unsupported | Never | none | Never infer donations from captions |
| 20 | `external-links` | Direct | MVP | Profile fields | No private connected accounts |
| 21 | `analytics` | Derived | MVP | Collected posts | Estimates from public counters, not Insights; never fabricate reach, impressions, saves, demographics |
| 22 | `history` | Derived | MVP | Snapshots | Starts at first collection; cannot rebuild the past |

The worker verifies the installed Instaloader version and method availability at startup and reports any module it cannot serve as `unsupported` (or `restricted` when blocked at runtime). Method names above are references to verify against the pinned version, not guarantees.

## 10. Collection Rules (Data Collection Specification)

**Principles**

1. Collect only what is legitimately accessible; never bypass privacy, login walls, or checkpoints; never ask anyone for an Instagram password.
2. Do not assume public profiles expose every data type.
3. Limits are configuration, capped by hard maximums.
4. Save each module's result independently; a failure never erases other results.
5. Record missing, restricted, unsupported, and failed outcomes separately.

**Limits (defaults, configurable)**

| Setting | Quick | Full |
| --- | --- | --- |
| Posts (including Reels) | latest 24 | up to 100 |
| Selection | most recent | 60% recent, 30% older spread across history, 10% top by public counters, deduplicated |
| Comments | 3 posts × up to 8 | 10 posts × up to 15 |
| Tagged posts | up to 10 | up to 20 |
| Followers, Following, Stories, Highlights | not collected | not collected in MVP |

If the desired distribution cannot be reached, collect what is available and record the actual method and reason in the sampling object. "High-performing" means higher public counters within the collected candidates, not reach.

**Workflow (worker)**

1. Normalize input; resolve the profile; detect not-found, private, or blocked.
2. Create or find the profile record; create a collection snapshot.
3. Initialize all 22 module status rows.
4. Collect profile → posts and Reels → optional comments and tagged.
5. Run derived modules, then statistics.
6. Set final status; hand off to AI. Collection never waits on AI.

**Deduplication and integrity**

- Posts: unique by shortcode within a profile; Reels share the post record.
- Comments: unique by stable external ID where available.
- Every record carries the collection ID; snapshots are never overwritten.
- Store the collection timestamp separately from the original publication timestamp.

**Data quality:** the data model and API must distinguish a genuine zero, a missing value (`null`), an unavailable field, an inaccessible module (`restricted`), and a failed request (`failed`). Each record keeps module name, source identifier, collection timestamp, publication timestamp, and sampling indicator.

**Rate-limit protection:** paced requests with random delay, bounded retries, no retries for permanent failures, one collector at a time, and a circuit breaker with cooldown on 429, login redirect, or checkpoint (Architecture.md §6.1).

## 11. References

Instaloader documentation: https://instaloader.github.io/ · Basic usage: https://instaloader.github.io/basic-usage.html · Python module: https://instaloader.github.io/as-module.html

## 12. Acceptance Criteria

- [ ] All routes use `/api/v1` (except `/health`) and the shared success and error envelopes.
- [ ] `X-Device-Id` is required and enforced; other devices' vibes return `404 NOT_FOUND`.
- [ ] No sequential IDs are exposed; no route can collide with a path parameter.
- [ ] `POST /vibes` never contacts Instagram; it handles in-flight duplicates, cache hits, cooldown, and caps.
- [ ] `GET /vibes/{id}` returns stage-based progress, coverage summary, and the report with no percentage fields.
- [ ] Status, tone, depth, stage, and error values match the shared sets in §3 exactly.
- [ ] `tone_applied` reflects safety clamping and is shown to the user.
- [ ] Reports are versioned; regeneration needs no recollection; every report item has evidence.
- [ ] `/modules` lists all 22 modules; unsupported and restricted modules return real statuses and no invented data.
- [ ] Missing values are `null`; sampling objects are present for sampled or partial modules.
- [ ] Media proxy enforces host allow-list, type, size, and timeout limits.
- [ ] Opt-out deletes data and cached images; rate limits return `Retry-After`.
- [ ] Glow-up works only for the same username on the same device.
- [ ] Errors never expose stack traces, paths, or secrets.

* [ ] `POST /vibes/{id}/review` starts a review or returns a cached one; `GET` returns `review_state` and the review; `409 VIBE_NOT_READY` is returned before the analysis exists; duplicate calls are idempotent; the daily review cap returns `DAILY_LIMIT_REACHED` with `details.scope: "review"`.
* [ ] The report includes `profile_type`, `tldr`, `full_summary`, `profile_story`, and `topics_covered`; text contains final verified numbers and never placeholders.
* [ ] `GET /vibes/{id}` returns `collection.provider` (`demo` in demo mode) and `review_state`.
* [ ] Review tips and weaknesses always include `why` and `evidence`; `rating.overall` is computed by the backend.

## 13. Related Documents

`PRD.md`, `TRD.md`, `Architecture.md`, `UI-UX.md`, `Database.md`, `Ai Analysis.md`, `Security.md`, `Testing.md`, `Development Phases.md`.
