# InstaVibe — Database Design v2.1

**Replaces:** Database.md v1.0 **Aligned with:** PRD v2.1, TRD v2.1, Architecture v2.1, API v2.1, AI Analysis v2.1 **Engine:** MySQL 8.0+ (InnoDB) · SQLAlchemy 2.x · Alembic · free-only stack

**What changed in v2.1:** matches AI Analysis v2.1 and API v2.1. `analysis_stages` now stores the saved analysis and the Profile Review (new `kind` values, `batch_no` is never NULL, new cache-key columns); new job type `ai_review`; `vibes.review_state`; `scan_counters` counts scans and reviews separately. No new tables.

---

## 1. Overview

The database stores scan snapshots, derived statistics, AI report versions, the job queue, anonymous per-device history, and operational state (cooldown, daily counters, cached media index). It is the only link between the API and the worker.

**Design rules**

1. **Snapshots, not updates.** Every scan creates a new `collections` row; old snapshots are never overwritten.
2. **`NULL` means missing**, never zero. Unsupported or restricted data is never fabricated.
3. Hot query fields are relational columns; flexible data (module output, AI report, media metadata) is JSON.
4. **Privacy minimization:** no follower, following, or commenter usernames and no Instagram credentials in the MVP schema; IPs and commenter identities are stored only as salted hashes.
5. Everything expires: collections carry `expires_at`; deletes cascade.

## 2. Global Settings

| Setting | Value |
| --- | --- |
| Charset and collation | `utf8mb4` / `utf8mb4_unicode_ci` on the database, every table, and the connection (emoji in captions) |
| Timestamps | `DATETIME(6)`, always UTC |
| IDs | `BIGINT UNSIGNED` auto-increment internally; public identifiers are UUID strings (`vibes.public_id`) |
| Enumerated values | `VARCHAR` + `CHECK` constraints (MySQL 8.0.16+) using the shared value sets below; no MySQL `ENUM` |
| Foreign keys | Enabled, with explicit `ON DELETE` rules (§9) |
| Application user | Least-privilege user, never `root` |

**Shared value sets** (identical in API, Architecture, and code)

| Set | Values |
| --- | --- |
| module / stage status | `pending`, `running`, `completed`, `sampled`, `partial`, `restricted`, `unsupported`, `failed`, `skipped` |
| job / vibe / collection status | `queued`, `running`, `completed`, `partial`, `failed` |
| report state | `pending`, `ready`, `fallback`, `failed` |
| review state | `none`, `pending`, `ready`, `fallback`, `failed` |
| tone | `wholesome`, `medium`, `unhinged` |
| depth / mode | depth `quick`, `full`; mode `standard`, `deep`, `custom` |
| job type | `collection`, `ai_analysis`, `ai_review`, `purge` |
| analysis stage kind | `batch`, `analysis`, `synthesis`, `review` |
| counter kind | `scan`, `review` |
| module class | `direct`, `conditional`, `derived`, `limited`, `unsupported` |

## 3. Relationships

```text
profiles 1---* collections 1---1 profile_snapshots
                    |  1---* module_results (22 per collection)
                    |  1---* posts 1---* comments
                    |  1---* tagged_posts
                    |  1---* hashtags
                    |  1---* external_links
                    |  1---* statistics
                    |  1---* ai_reports 1---* analysis_stages (via collection)
                    |  1---* vibes *---* ai_reports   (through vibe_reports)
                    '  1---* jobs
system_state, scan_counters, media_assets  (operational, no collection FK except media -> profiles)
```

A `vibe` is one user's scan request on one device. Several vibes can share one collection (cache reuse) and one report.

## 4. Core Tables

### 4.1 `profiles`

| Column | Type | Notes |
| --- | --- | --- |
| id | BIGINT UNSIGNED PK |  |
| username | VARCHAR(40) | Normalized lowercase. **UNIQUE** |
| profile\_url | VARCHAR(300) |  |
| created\_at, updated\_at | DATETIME(6) |  |

### 4.2 `collections`

| Column | Type | Notes |
| --- | --- | --- |
| id | BIGINT UNSIGNED PK |  |
| profile\_id | FK → profiles | `ON DELETE CASCADE` |
| mode | VARCHAR(10) | `standard`, `deep`, `custom` |
| provider | VARCHAR(30) | `instaloader`, `demo` |
| provider\_version | VARCHAR(30) NULL | Instaloader version used |
| status | VARCHAR(10) | `queued`, `running`, `completed`, `partial`, `failed` |
| configuration | JSON | Limits actually applied |
| started\_at, completed\_at | DATETIME(6) NULL |  |
| created\_at | DATETIME(6) |  |
| expires\_at | DATETIME(6) | `created_at + RETENTION_DAYS` |
| error\_code | VARCHAR(40) NULL | e.g. `PROFILE_PRIVATE`, `RATE_LIMITED`, `NO_DATA` |
| error\_summary | TEXT NULL |  |

Indexes: `(profile_id, mode, created_at)` (cache lookup), `(expires_at)` (purge).

### 4.3 `profile_snapshots` (1 : 1 with a collection)

| Column | Type | Notes |
| --- | --- | --- |
| collection\_id | PK + FK → collections | `ON DELETE CASCADE` |
| full\_name | VARCHAR(150) NULL |  |
| biography | TEXT NULL | Emails and phone-like strings stripped before AI use, not at rest |
| external\_url | VARCHAR(500) NULL |  |
| avatar\_source\_url | VARCHAR(1000) NULL | Used only by the media proxy |
| follower\_count, following\_count, media\_count | BIGINT NULL |  |
| is\_verified, is\_private | BOOLEAN NULL |  |
| business\_category | VARCHAR(120) NULL |  |
| extra | JSON NULL | Other exposed fields |

### 4.4 `module_results`

One row per module per collection. All 22 rows are inserted when the collection is created.

| Column | Type | Notes |
| --- | --- | --- |
| id | BIGINT UNSIGNED PK |  |
| collection\_id | FK → collections | `CASCADE` |
| module\_key | VARCHAR(40) | `profile`, `followers`, …, `history` (API §9) |
| module\_number | TINYINT | 1–22 |
| module\_class | VARCHAR(15) | `direct`, `conditional`, `derived`, `limited`, `unsupported` |
| status | VARCHAR(15) | Module status set |
| records\_collected | INT |  |
| sampling | JSON NULL | `{total_known, collected, limit, method, collected_at, partial, reason}` |
| data | JSON NULL | Output of derived modules (mentions, locations, collaboration, history deltas); small only |
| message | VARCHAR(300) NULL | User-facing limitation text |
| error\_code | VARCHAR(40) NULL |  |
| started\_at, completed\_at | DATETIME(6) NULL |  |

**UNIQUE** `(collection_id, module_key)`. Status is set from the collection attempt, never inferred from row counts.

## 5. Instagram Data Tables (MVP)

### 5.1 `posts` (Reels are rows with `post_type='reel'`, stored once)

| Column | Type | Notes |
| --- | --- | --- |
| id | BIGINT UNSIGNED PK |  |
| collection\_id | FK | `CASCADE` |
| shortcode | VARCHAR(40) |  |
| post\_type | VARCHAR(15) | `image`, `video`, `carousel`, `reel` |
| caption | TEXT NULL |  |
| posted\_at | DATETIME(6) NULL |  |
| likes\_count, comments\_count, views\_count | BIGINT NULL | Hidden or unavailable = `NULL` |
| carousel\_count | SMALLINT NULL |  |
| location\_name | VARCHAR(200) NULL |  |
| hashtags | JSON NULL | Array extracted from the caption |
| mentions | JSON NULL | Array of mentioned usernames |
| is\_sponsored | BOOLEAN NULL | Only when an explicit flag is exposed |
| permalink | VARCHAR(300) NULL |  |
| thumbnail\_source\_url | VARCHAR(1000) NULL | Media proxy only |
| selection\_group | VARCHAR(10) NULL | `recent`, `older`, `top` (sampling record) |
| media\_metadata | JSON NULL |  |

**UNIQUE** `(collection_id, shortcode)`; index `(collection_id, posted_at)`.

### 5.2 `comments`

| Column | Type | Notes |
| --- | --- | --- |
| id | BIGINT UNSIGNED PK |  |
| collection\_id | FK | `CASCADE` |
| post\_id | FK → posts | `CASCADE` |
| external\_id | VARCHAR(60) NULL | Stable ID when exposed |
| text | TEXT |  |
| commented\_at | DATETIME(6) NULL |  |
| likes\_count | BIGINT NULL |  |
| author\_hash | CHAR(64) NULL | `SHA-256(HASH_SALT + username)` for unique-commenter counts; **no usernames stored** |
| parent\_id | FK → comments NULL | Replies when identifiers exist |

Indexes: `(post_id)`, UNIQUE `(post_id, external_id)` where `external_id` is not null.

### 5.3 Other MVP tables

| Table | Columns | Constraint |
| --- | --- | --- |
| `tagged_posts` | id, collection\_id FK, shortcode, caption TEXT NULL, posted\_at NULL, metadata JSON NULL (no owner usernames) | UNIQUE `(collection_id, shortcode)` |
| `hashtags` | id, collection\_id FK, hashtag VARCHAR(100), usage\_count INT | UNIQUE `(collection_id, hashtag)` |
| `external_links` | id, collection\_id FK, url VARCHAR(1000), link\_type VARCHAR(40) NULL | index `(collection_id)` |

### 5.4 Where each module is stored

| Modules | Storage |
| --- | --- |
| 01 profile, 20 external links | `profile_snapshots`, `external_links` |
| 04 posts, 05 reels, 07 likes (counts) | `posts` |
| 06 comments | `comments` |
| 10 tagged posts | `tagged_posts` |
| 15 hashtags | `hashtags` (+ `posts.hashtags`) |
| 11 mentions, 14 locations, 17 collaboration, 22 history | `module_results.data` (JSON) computed from posts and snapshots |
| 21 analytics | `statistics` |
| 02, 03, 08, 09, 16 (Later) | `module_results` row only (`skipped`) |
| 12, 13, 18, 19 (Never) | `module_results` row only (`unsupported`) |

### 5.5 Later tables (separate migration, not created in the MVP)

`followers`, `following`, `stories`, `highlights`. They will follow the same `collection_id` pattern, be capped by sampling limits, and need a documented privacy decision before storing any usernames.

## 6. Statistics

### `statistics`

| Column | Type | Notes |
| --- | --- | --- |
| id | BIGINT UNSIGNED PK |  |
| collection\_id | FK | `CASCADE` |
| metric\_key | VARCHAR(60) | Facts engine keys, plus `radar_main_character`, …, `vibe_score` |
| value | DECIMAL(20,6) NULL | `NULL` = could not be calculated |
| sample\_size | INT NULL |  |
| period | VARCHAR(60) NULL | e.g. `last 24 posts` |
| is\_estimate | BOOLEAN |  |
| details | JSON NULL | Formula and inputs |
| calculated\_at | DATETIME(6) |  |

**UNIQUE** `(collection_id, metric_key)`. Archetype key is stored as a row with `details.archetype`.

## 7. AI Tables

### 7.1 `ai_reports`

| Column | Type | Notes |
| --- | --- | --- |
| id | BIGINT UNSIGNED PK |  |
| collection\_id | FK | `CASCADE` |
| version | INT | Per collection |
| tone | VARCHAR(10) | Tone actually applied |
| state | VARCHAR(10) | `pending`, `ready`, `fallback`, `failed` |
| provider | VARCHAR(30) | `groq` or `template` |
| model\_name | VARCHAR(150) NULL |  |
| prompt\_version, schema\_version | SMALLINT | Cache key parts |
| fallback | BOOLEAN | Template or merged report |
| repair\_level | TINYINT | Ladder level reached (1–6) |
| sections\_from\_templates | JSON NULL |  |
| facts | JSON | Facts sheet snapshot used for this report |
| report\_data | JSON NULL | Full report object (AI Analysis §6) |
| limitations | JSON NULL |  |
| token\_usage | JSON NULL |  |
| latency\_ms | INT NULL |  |
| created\_at | DATETIME(6) |  |

**UNIQUE** `(collection_id, version)`; index `(collection_id, tone, schema_version, prompt_version, state)` for cache lookup. Reports are never overwritten.

### 7.2 `vibe_reports` (link)

`vibe_id` FK, `report_id` FK, `created_at`; PK `(vibe_id, report_id)`. The API's per-vibe report version is the row order in this table. Both FKs `CASCADE`.

### 7.3 `analysis_stages` (resume Full-path work)

| Column | Type | Notes |
| --- | --- | --- |
| id | BIGINT UNSIGNED PK |  |
| collection\_id | FK | `CASCADE` |
| kind | VARCHAR(20) | `batch`, `analysis`, `synthesis`, `review` |
| batch\_no | INT NOT NULL DEFAULT 0 | Batch number for `batch`; **0 for every other kind**. A NULL here would break the unique key because MySQL treats NULLs as distinct |
| prompt\_version, schema\_version | SMALLINT | Cache key parts |
| input\_hash | CHAR(64) | Hash of the inputs so stale stages are not reused |
| output | JSON | Validated stage output (batch notes, the `analysis` object, the synthesis, or the `review` object) |
| fallback | BOOLEAN | `true` for a Python-built analysis or a template review |
| model\_name | VARCHAR(150) NULL |  |
| repair\_level | TINYINT NULL | Ladder level reached |
| token\_usage | JSON NULL |  |
| latency\_ms | INT NULL |  |
| created\_at | DATETIME(6) |  |

**UNIQUE** `(collection_id, kind, batch_no, input_hash)`; index `(collection_id, kind, prompt_version, schema_version)` for the analysis and review cache lookup. `analysis` and `review` rows are **tone-independent** and are reused by every vibe and tone on the same collection. A review's `pending` state is tracked by its job; a `review` row exists only after the review finished (`fallback = true` for a template review).

## 8. Vibes, Jobs, and Operational Tables

### 8.1 `vibes`

| Column | Type | Notes |
| --- | --- | --- |
| id | BIGINT UNSIGNED PK |  |
| public\_id | CHAR(36) | UUID shown in the API. **UNIQUE** |
| device\_id | CHAR(36) | From `X-Device-Id` |
| profile\_id | FK → profiles | `CASCADE` |
| collection\_id | FK → collections NULL | Set when the collection exists or cache is reused; `CASCADE` |
| depth | VARCHAR(5) | `quick`, `full` |
| tone\_requested, tone\_applied | VARCHAR(10) |  |
| status | VARCHAR(10) | Pipeline status |
| stage | VARCHAR(30) NULL | Current stage key |
| report\_state | VARCHAR(10) |  |
| review\_state | VARCHAR(10) NOT NULL DEFAULT 'none' | `none`, `pending`, `ready`, `fallback`, `failed`; updated by the `ai_review` job |
| from\_cache | BOOLEAN |  |
| error\_code | VARCHAR(40) NULL |  |
| error\_message | VARCHAR(300) NULL |  |
| created\_at, updated\_at | DATETIME(6) |  |

Indexes: `(device_id, created_at)` (history list), `(device_id, profile_id, depth, status)` (in-flight duplicate check), `(profile_id, device_id, created_at)` (glow-up lookup).

### 8.2 `jobs`

| Column | Type | Notes |
| --- | --- | --- |
| id | BIGINT UNSIGNED PK |  |
| job\_type | VARCHAR(15) | `collection`, `ai_analysis`, `ai_review`, `purge` |
| vibe\_id | FK NULL | `CASCADE`; set for `ai_review` so the vibe's `review_state` can be updated |
| collection\_id | FK NULL | `CASCADE` |
| payload | JSON NULL | Tone, depth, limits (none needed for `ai_review`) |
| status | VARCHAR(10) | Job status set |
| stage | VARCHAR(30) NULL |  |
| attempts, max\_attempts | TINYINT |  |
| locked\_by | VARCHAR(100) NULL | Worker ID |
| heartbeat\_at | DATETIME(6) NULL | Updated every few seconds |
| run\_after | DATETIME(6) | Earliest start; also retry delay |
| started\_at, completed\_at, created\_at | DATETIME(6) |  |
| error\_code | VARCHAR(40) NULL |  |
| error\_message | TEXT NULL |  |

There is **no percentage column**; progress is `stage` plus module statuses.

Indexes: `(status, run_after)` (claim), `(status, heartbeat_at)` (stale recovery), `(collection_id, job_type)`, `(vibe_id)`.

**Claim query (inside a transaction):**

```sql
SELECT id FROM jobs
WHERE status='queued' AND run_after <= UTC_TIMESTAMP(6)
ORDER BY run_after, id LIMIT 1 FOR UPDATE SKIP LOCKED;
-- then UPDATE status='running', locked_by=?, heartbeat_at=NOW(6), attempts=attempts+1
```

**Recovery:** requeue `running` jobs with `heartbeat_at` older than `JOB_STALE_SECONDS` while `attempts < max_attempts`; otherwise mark `failed`. Collector exclusivity uses `GET_LOCK('collector', 0)`, not a column.

### 8.3 `system_state`

`key` VARCHAR(60) PK, `value` JSON, `updated_at`. Keys: `collector_cooldown` → `{cooldown_until, reason}`; `last_worker_heartbeat`; `migration_notes` if needed.

### 8.4 `scan_counters`

| Column | Type | Notes |
| --- | --- | --- |
| counter | VARCHAR(6) | `scan`, `review` |
| scope | VARCHAR(6) | `device`, `ip` |
| scope\_key | CHAR(64) | Device ID or `SHA-256(HASH_SALT + ip)` |
| day | DATE | UTC |
| count | INT | New live scans or new (uncached) reviews started |

PK `(counter, scope, scope_key, day)`. Increment with `INSERT ... ON DUPLICATE KEY UPDATE`. Rows older than 7 days are purged. Cache hits do not count toward the scan cap; cached reviews do not count toward the review cap.

### 8.5 `media_assets`

| Column | Type | Notes |
| --- | --- | --- |
| id | BIGINT UNSIGNED PK |  |
| url\_hash | CHAR(64) | **UNIQUE**; hash of the source URL |
| profile\_id | FK → profiles NULL | `ON DELETE CASCADE` when known (avatar, thumbnails) |
| file\_path | VARCHAR(300) | Under `MEDIA_CACHE_DIR` |
| content\_type | VARCHAR(40) |  |
| bytes | INT |  |
| created\_at, last\_accessed\_at | DATETIME(6) |  |

The purge job deletes the file first, then the row. Opt-out deletes files for the profile before cascading the profile rows.

## 9. Deletion, Retention, and Opt-Out

| Event | Behavior |
| --- | --- |
| Retention purge | `purge` job deletes collections with `expires_at < now`; `CASCADE` removes snapshots, modules, posts, comments, stats, reports, stages, vibes, links, and jobs; then deletes expired media files and old `scan_counters` |
| Opt-out (`DELETE /profiles/{username}/data`) | One transactional service: delete media files for the profile, then delete the `profiles` row; everything cascades |
| Failed scan | Rows stay until expiry so history shows the failure |
| Profile metadata update | Never touches snapshots |

FK rule of thumb: child tables cascade from `collections`; `vibes` cascade from both `profiles` and `collections`; `jobs` cascade from `vibes` and `collections`. No orphans.

## 10. Query Patterns the Schema Must Serve

| Query | Index |
| --- | --- |
| Cache lookup: latest completed collection for a profile, mode, within TTL | `collections (profile_id, mode, created_at)` |
| In-flight duplicate for a device | `vibes (device_id, profile_id, depth, status)` |
| History list for a device | `vibes (device_id, created_at)` |
| Glow-up: previous vibe of the same profile on the same device | `vibes (profile_id, device_id, created_at)` |
| Posts for stats and AI digest | `posts (collection_id, posted_at)` |
| Job claim and stale recovery | `jobs (status, run_after)`, `jobs (status, heartbeat_at)` |
| Purge | `collections (expires_at)` |
| Report cache | `ai_reports (collection_id, tone, schema_version, prompt_version, state)` |

Also: the saved analysis and the review are looked up with `analysis_stages (collection_id, kind, prompt_version, schema_version)`.

## 11. Storage Rules

1. Never store Instagram passwords, cookies, or session files in the database.
2. Never store follower, following, or commenter usernames in the MVP; use hashes where uniqueness is needed.
3. Store raw IPs nowhere; only salted hashes in `scan_counters`.
4. Store missing values as `NULL`; preserve sampling and limits per module.
5. UTC everywhere; display conversion happens in the frontend.
6. Large text (captions, comments) is capped by collection limits; JSON blobs stay small (module `data` under about 64 KB).
7. Use idempotent upserts keyed by the unique constraints above so retries never duplicate data.
8. AI facts and report JSON are stored together so a report can be re-rendered without recomputing.

## 12. SQLAlchemy and Alembic

- One model per table; explicit keys, indexes, constraints, `CHECK`s, and `ON DELETE` rules.
- Repositories hold all queries; raw SQL is allowed only for the job claim, `GET_LOCK`, and counter upserts.
- Migrations: `0001` creates all MVP tables above (no Later tables); `0002+` for later features. Each migration is tested upgrade and downgrade on a fresh database, and the schema must be reproducible from migrations alone.
- The module registry (22 rows of key, number, class, phase) lives in code and seeds `module_results` per collection; it is not a database table.
- Demo fixtures live as JSON files, not database rows.
- Use one session per unit of work and commit stage by stage so the frontend sees real progress.

## 13. Acceptance Criteria

- [ ] Fresh database builds from Alembic migrations only, with `utf8mb4`, and emoji captions round-trip.
- [ ] A profile has multiple independent collections; older snapshots stay unchanged.
- [ ] Each collection has exactly 22 `module_results` rows, including skipped and unsupported ones.
- [ ] Posts and Reels are stored once per collection (`UNIQUE (collection_id, shortcode)`).
- [ ] Missing counts are `NULL`; no query treats them as zero.
- [ ] No username columns exist for followers, following, or commenters; comment authors are hashes only.
- [ ] `vibes.public_id` is the only ID exposed by the API; ownership queries always filter by `device_id`.
- [ ] Cache lookup, in-flight duplicate check, history, and glow-up use the listed indexes.
- [ ] Jobs have no percentage; claim uses `SKIP LOCKED`; stale jobs are recovered from `heartbeat_at`.
- [ ] Cooldown is stored in `system_state` and respected by the API and worker.
- [ ] Daily device and IP counters use hashed keys and expire after 7 days.
- [ ] Several reports per collection are preserved; vibes link to reports; failed AI never deletes collected data.
- [ ] Purge and opt-out delete all rows and cached image files with no orphans.
- [ ] All status, tone, depth, and job values match the shared value sets and `CHECK` constraints.

* [ ] `analysis_stages.kind` accepts `batch`, `analysis`, `synthesis`, `review`; `batch_no` is NOT NULL (0 for non-batch kinds), and a duplicate analysis or review row for the same inputs is rejected by the unique key.
* [ ] `jobs.job_type` accepts `ai_review`; `vibes.review_state` exists with its `CHECK` and defaults to `none`.
* [ ] Analysis and review rows are tone-independent, reused across vibes on the same collection, and deleted by cascade with the collection.
* [ ] `scan_counters` keeps separate daily counts for `scan` and `review`.
* [ ] A pending review is represented by its job; a `review` row exists only after the review finished.

## 14. Related Documents

`PRD.md`, `TRD.md`, `Architecture.md`, `API.md`, `Ai Analysis.md`, `UI-UX.md`, `Security.md`, `Testing.md`, `Development Phases.md`.
