# InstaVibe — Development Phases v2.1

**Replaces:** Development Phases.md v1.0 **Aligned with:** PRD v2.1, TRD v2.1, Architecture v2.1, API v2.1, Database v2.1, AI Analysis v2.1, UI/UX v2.1 (Darkroom), Security v2.1, Testing v2.1 **Audience:** the developer and the AI coding agent building the project **Rule:** free-only stack; no paid service in any phase.

**What changed in v2.1:** the plan now matches AI Analysis v2.1, API v2.1, Database v2.1, and UI/UX v2.1 (PRD, TRD, Architecture, Security, and Testing are now at v2.1 as well; all ten documents are consistent, and if two ever disagree the agent stops and asks). Phase 7 is rebuilt around the two-pass analysis, rubric, number verification, Profile Review, and evaluation harness; the review is added to Phases 2, 3, 5, 6, 11, 12, 13, and 14. Wherever this document says "v2.0" for a document name, read the latest version.

---

## 1. How to Use This Document

1. Work **in order**. A phase starts only when the previous phase's **gate** passes.
2. Before each phase, read the documents listed in its **Read** line. They are the source of truth; this document is the build order.
3. Each phase ends with a **gate**: concrete checks that must pass. Do not move on with failing tests, lint errors, or unchecked gate items.
4. Do not add features outside the scope. Do not invent endpoints, tables, statuses, or copy that the docs do not define; if something is missing, record it and ask.
5. Keep one shared source for value sets (`tone`, `depth`, statuses, job types, stage keys, error codes) in `backend/app/core/constants.py` and mirror it in `frontend/js/constants.js`. Never retype these strings elsewhere.
6. Backend work is verified with `DEMO_MODE=true` first, so nothing waits on Instagram. Live Instagram is tested only in the final phase, at low volume.

### 1.1 Definition of Done (every phase)

- [ ] Code merged with `ruff` clean and `pytest` green locally and in CI.
- [ ] New behavior covered by tests (unit, plus API or worker tests where relevant).
- [ ] Any schema change has an Alembic migration tested up and down.
- [ ] No secrets in Git; `.env.example` updated for new settings.
- [ ] Docs updated if behavior differs from the spec (never silently).
- [ ] Gate items checked.

### 1.2 Phase Order

```text
0 Docs alignment
1 Foundation --> 2 Database --> 3 Providers + demo --> 4 Jobs + collection pipeline
   --> 5 Derived data + statistics --> 6 API v2 --> 7 AI engine --> 8 Safety, privacy, media
   --> 9 Frontend foundation + Landing --> 10 Scan screen --> 11 Result roll
   --> 12 Sheets and sharing --> 13 Polish, accessibility, performance --> 14 Integration, hardening, release
```

Phases 9–13 can start as soon as Phase 6 is stable if one person works on the frontend in parallel, but Phase 7 (AI) must finish before Phase 11 shows real reports. Until then the frontend uses demo reports.

The Full Review sheet (Phase 12) needs the review endpoints (Phase 6) and the review job (Phase 7); until then it uses a demo review fixture.

## 2. Phase 0 — Docs Alignment and Decisions Freeze

**Objective:** make the documents consistent before any code.

**Read:** all current documents.

**Build**

- `Security.md` and `Testing.md` already exist (v2.1) and are part of the document set. Read them with the others: they collect the security rules and test requirements from the other documents and add no new rules.
- Confirm all ten documents are at v2.1 and consistent: PRD, TRD, Architecture, API, Database, AI Analysis, UI/UX, Security, Testing, Development Phases. Resolve any remaining conflict before coding.
- Confirm the working name, license, and repository layout (Architecture §13).
- Pin the Python version and choose the Groq model and the fallback model (environment variables only, never in code).
- Make sure no document references old Project Data docs; its content now lives in API §9–10.

**Gate**

- [ ] A search for `partially_completed`, `cancelled`, `progress`, `InsightSocial`, `SYSTEM_ARCHITECTURE`, "never types numbers", and "one AI call" (for Quick) finds nothing in the docs.
- [ ] Status, tone, depth, stage, job type (including `ai_review`), review state, and error values match across all documents.
- [ ] All ten documents are in `docs/` at v2.1 and reference each other by exact file names; old Project Data is not referenced anywhere.

## 3. Phase 1 — Foundation

**Objective:** a running skeleton with config, logging, errors, CI, and containers.

**Read:** TRD §2–4, §11–16; Architecture §1–3, §13.

**Build**

- Repository layout from Architecture §13; `README.md`; `.gitignore` (includes `.env`, `media_cache/`, `.venv/`).
- Python 3.11+ venv; `requirements.txt` generated after install and tested; `ruff` and `pytest` config.
- `core/config.py` with `pydantic-settings`; every variable in TRD §12; startup validation (refuse to start on invalid values; allow missing Groq key when `DEMO_MODE=true`).
- `core/constants.py` (value sets) and `core/exceptions.py` (typed exceptions with stable error codes, API §8).
- FastAPI app with the success and error envelopes, request ID middleware, structured logging, CORS limited to `FRONTEND_ORIGIN`, security headers, `GET /health` and `GET /health/worker` (stub).
- Static file serving for `frontend/` with a placeholder `index.html`.
- `docker-compose.yml` with `mysql`, `api`, `worker` (worker is an idle loop for now); `.env.example`.
- GitHub Actions: lint and tests on every push.

**Gate**

- [ ] `docker compose up` starts all three services; `/health` returns OK including a database check.
- [ ] Invalid environment values stop startup with a clear message.
- [ ] Errors return the envelope; no stack traces leak.
- [ ] CI is green.

## 4. Phase 2 — Database

**Objective:** the full MVP schema, repositories, and the module registry.

**Read:** Database v2.0 (all); Architecture §11; PRD §8 (module table).

**Build**

- MySQL 8.0+ database with `utf8mb4` / `utf8mb4_unicode_ci`; least-privilege app user (never `root`).
- SQLAlchemy models for every table in Database §4–8 (`profiles`, `collections`, `profile_snapshots`, `module_results`, `posts`, `comments`, `tagged_posts`, `hashtags`, `external_links`, `statistics`, `ai_reports`, `vibe_reports`, `analysis_stages`, `vibes`, `jobs`, `system_state`, `scan_counters`, `media_assets`). Do **not** create the Later tables.
- `CHECK` constraints for all value sets; explicit `ON DELETE` rules (Database §9); all indexes in §10.
- Alembic migration `0001` creating everything.
- Repositories for each aggregate (all queries live here; raw SQL only for the job claim, `GET_LOCK`, and counter upserts).
- Module registry in code (22 entries: key, number, class, phase, vibe section) and a function that creates the 22 `module_results` rows for a new collection.
- Idempotent upsert helpers keyed by the unique constraints.

**v2.1:** build exactly Database v2.1: `analysis_stages` with kinds `batch`, `analysis`, `synthesis`, `review` and `batch_no NOT NULL DEFAULT 0`; `vibes.review_state`; job type `ai_review`; `scan_counters.counter` (`scan`, `review`); the matching `CHECK` constraints and indexes.

**Gate**

- [ ] Fresh database builds from migrations only; downgrade to base and upgrade again works.
- [ ] Emoji and mixed-script captions round-trip unchanged.
- [ ] A new collection gets exactly 22 module rows; unique constraints reject duplicates; upserts are idempotent.
- [ ] Deleting a profile cascades to every dependent row (test counts rows in all tables).
- [ ] `NULL` counts stay `NULL` through save and load.

* [ ] A duplicate analysis or review row for the same inputs is rejected (the unique key works because `batch_no` is 0, never NULL); `ai_review`, `review_state`, and counter values pass their `CHECK` constraints.

## 5. Phase 3 — Provider Layer and Demo Mode

**Objective:** collection behind an interface, with demo data so the rest of the app never waits on Instagram.

**Read:** TRD §4.2–4.3; Architecture §6; API §9–10.

**Build**

- `providers/base.py`: `DataSourceProvider` protocol, data classes (`ProfileData`, `PostData`, `CommentData`), typed exceptions (`ProfileNotFound`, `ProfilePrivate`, `RateLimited`, `LoginRequired`, `TemporaryFailure`, `Unsupported`).
- `DemoProvider` with JSON fixtures: a normal profile, a tiny sample (3 posts), an emoji-heavy profile, non-English captions, a possible-minor profile, hidden likes, an injection caption ("ignore your rules"), and a private profile.
- `InstaloaderProvider`: version check at startup, capability map, public-only logged-out access, low connection attempts, request pacing with random delay, mapping of Instaloader errors to the typed exceptions, selection strategy for Full Scan (60 / 30 / 10, deduplicated).
- Provider factory driven by `DATA_PROVIDER` and `DEMO_MODE`.
- Nothing outside `providers/` imports Instaloader.

**v2.1:** demo fixtures also include a fixture `analysis`, a fixture report for each tone, and a fixture Profile Review, so demo mode produces a complete result and a complete review with no Groq access.

**Gate**

- [ ] Contract tests pass for `DemoProvider` and for `InstaloaderProvider` using a mocked Instaloader (no network).
- [ ] Each Instaloader failure mode maps to the correct typed exception.
- [ ] An import check (test or lint rule) proves Instaloader appears only in `InstaloaderProvider`.
- [ ] With `DEMO_MODE=true` the app starts without any Instagram or Groq credentials.

* [ ] Demo mode returns a complete report and a complete review from fixtures.

## 6. Phase 4 — Job System and Collection Pipeline

**Objective:** reliable background execution of the collection stages.

**Read:** Architecture §4–6; TRD §5; Database §8; PRD §6, §9–10.

**Build**

- Worker loop: claim with `FOR UPDATE SKIP LOCKED`, heartbeat, stale-job recovery, bounded retries with `run_after` delay, graceful shutdown.
- Collector exclusivity with `GET_LOCK('collector', 0)`; AI-only jobs may run alongside.
- Circuit breaker: on `RateLimited`, unexpected `LoginRequired`, or checkpoint, stop, mark remaining modules `restricted`, store `cooldown_until` in `system_state`, finish as `partial` or `failed`.
- Pipeline runner with stages `resolve_profile`, `collect_posts`, `collect_comments`, `collect_tagged`, `derive` (hook only), `statistics` (hook only), `finalize`; commit after each stage; optional stages never stop the pipeline.
- Quick and Full limits from configuration, capped by hard maximums; sampling object recorded per module.
- Cache reuse (completed collection under `CACHE_TTL_HOURS`) as a repository query.
- Status derivation rules: module statuses from the attempt, job and collection status from module outcomes (`partial` vs `failed`).

**Gate**

- [ ] With the demo provider, a collection finishes with correct module statuses (completed, sampled, skipped, unsupported) and sampling data.
- [ ] Two workers never run the same job; only one collection runs at a time.
- [ ] A killed worker's job is recovered after the stale timeout with no duplicate rows.
- [ ] A simulated `RateLimited` triggers cooldown, marks modules `restricted`, and blocks further live collection until it expires.
- [ ] A private profile ends as `failed` with `PROFILE_PRIVATE`; a profile with posts but failed comments ends as `partial`.
- [ ] Retry limits and `run_after` delays work.

## 7. Phase 5 — Derived Modules, Statistics, and Scoring

**Objective:** every number the product shows, computed deterministically.

**Read:** AI Analysis §3; API §9 (derived modules); PRD §11.

**Build**

- Derived processors: likes counts, mentions, locations, hashtags, collaboration, external links, analytics, history snapshot comparison; results stored in `module_results.data`, `hashtags`, `external_links`.
- Facts engine (`stats/metrics.py`): all metrics in AI Analysis §3, each returning `{value, sample_size, period, is_estimate}`; `NULL` handling and re-weighting.
- Scores (`stats/scores.py`): six radar axes, `vibe_score`, archetype rules (`archetypes.py`) with config for the 12 archetypes; glow-up deltas.
- Statistics persisted to `statistics`.
- Pure functions only; no database access inside formulas.

**v2.1 addition:** the seven baseline category scores (Bio, Content, Consistency, Engagement, Hashtags, Interaction, Branding), the size-band configuration (`config/size_bands.json`), the category weights, the overall rating and its label from the rubric bands (AI Analysis §3.1, §10.1), and the `topics_available` computation.

**Gate**

- [ ] Unit tests with fixtures cover every metric, every radar axis, `vibe_score`, every archetype rule (one fixture per archetype), `NULL` inputs, and fewer-than-5-posts `low_sample`.
- [ ] Hidden likes never become zero in any metric.
- [ ] The same input always produces the same output.
- [ ] Glow-up deltas are correct on two fixture snapshots.

* [ ] Baseline category scores and the overall rating are unit-tested for every score band and size band, re-weight around `NULL` inputs, and are deterministic.

## 8. Phase 6 — API v2

**Objective:** every endpoint in API v2.0, verified in demo mode.

**Read:** API v2.0 (all); Database §8–10; Architecture §4.1.

**Build**

- Device identity: `X-Device-Id` validation; ownership filter on every vibe query; foreign vibes return `404 NOT_FOUND`.
- `POST /vibes` (validation, daily caps hook, in-flight duplicate, cache hit, cooldown check, job creation, `tone_applied` clamp hook), `GET /vibes/{id}` (stages, coverage summary, `poll_after_ms`, report when ready), `GET /vibes`, `POST /vibes/{id}/reports`, `GET /vibes/{id}/reports`, `GET /vibes/{id}/reports/{version}`, `POST /vibes/{id}/retry`, `GET /vibes/{id}/glowup/{other_id}`, `GET /vibes/{id}/modules`, `GET /vibes/{id}/modules/{module_key}`, `GET /vibes/{id}/posts`, `GET /vibes/{id}/statistics`, `GET /meta`.
- Pagination, error codes, and `Retry-After` exactly as API §2 and §8; OpenAPI UI only in development.
- Public IDs are UUIDs; sequential IDs never appear.

**v2.1 additions:** `POST /vibes/{id}/review` and `GET /vibes/{id}/review` (a cached review returns `200`, otherwise `202`; idempotent while pending; `409 VIBE_NOT_READY` before the analysis exists); the daily review cap (`DAILY_REVIEWS_PER_DEVICE`, `DAILY_REVIEWS_PER_IP`, error `DAILY_LIMIT_REACHED` with `details.scope`); `collection.provider` and `review_state` on `GET /vibes/{id}`; `profile_type` and the new report fields in the report response. The review job is a stub until Phase 7.

**Gate**

- [ ] API tests cover every endpoint, every error code in API §8, ownership isolation between two device IDs, duplicate and cache behavior, and cooldown responses.
- [ ] A demo scan can be created and polled to completion through the API alone (report may be a stub until Phase 7).
- [ ] No endpoint contacts Instagram or Groq; verified by tests with network access blocked.
- [ ] Response shapes match API v2.0 examples.

* [ ] Review endpoints are tested: cached `200` versus new `202`, idempotent duplicates, `409 VIBE_NOT_READY`, the daily review cap, and ownership isolation.
* [ ] `collection.provider` is returned and equals `demo` in demo mode; `review_state` appears on `GET /vibes/{id}`.

## 9. Phase 7 — AI Analysis Engine

**Objective:** reports that always arrive, in the Gen-Z voice, with full profile coverage, a deep two-pass analysis, and an on-demand Profile Review.

**Read:** AI Analysis v2.0 (all); TRD §7; Database §7.

**Build**

- `loader.py` (dataset from MySQL: profile, posts, comment sample, tagged, derived modules, previous snapshot, coverage) and `digest.py` (Analyst and Writer dossiers, aliases `P01..`, privacy stripping, per-pass character budgets, trimming order).
- Use the Python facts, scores, baseline category scores, and archetype from Phase 5; the AI never changes them.
- `groq_client.py`: SDK wrapper, JSON mode, per-pass temperatures, timeouts, semaphore, backoff with jitter, `retry-after`, token usage capture.
- Prompts as versioned files (`analyst.txt`, `analyst_batch.txt`, `writer.txt`, `review.txt`, `repair.txt`, `examples/`), the rubric in `rubric.py`, and Pydantic schemas for `Analysis`, `Report`, `Review`, and stage outputs.
- `validator.py` and `numbers.py`: schema, **number verification** with tolerance, evidence references, the coverage rule, rubric limits (adjustments within the limit, overall rating recomputed), the specificity check (banned generic phrases), pass consistency, safety, voice limits, and the injection check.
- `safety.py`: minor detection, tone clamp (`tone_applied`), private-profile refusal, sensitive-topic check.
- `analyst.py` (Pass 1: Quick = one call; Full = batches saved in `analysis_stages`, then one synthesis call), `writer.py` (Pass 2), `review.py` (on demand), and `service.py` orchestration. The saved `analysis` is reused for every tone and for the review.
- `ladder.py` (per pass), `fallback_analysis.py` (Python-built analysis and review from facts), and `templates/` (rule bank and composer: at least 40 rules, 6 variants each, all three tones, plus review tips).
- Wire the `ai_analysis` job (Analyst, then Writer) and the new `ai_review` job; `POST /vibes/{id}/review` now enqueues it and updates `vibes.review_state`; a new tone regeneration runs only the Writer.
- Evaluation harness: `evals/` with the golden set (15–20 fixtures), a runner that records the AI Analysis §10.5 metrics, and a mocked Groq client for CI.

**Gate**

- [ ] With a mocked Groq client every ladder level in each pass is exercised and ends in a valid result; when the Analyst fails at every level the Writer still runs on a Python-built analysis; when the Writer fails the template composer finishes the report.
- [ ] Template-only reports and reviews pass the same validators and cover every available topic.
- [ ] Number verification works: matching numbers pass; a wrong or invented number is rejected and repaired; unverified numbers appear only in advice fields.
- [ ] Rubric limits hold: adjustments beyond the limit are rejected and the overall rating is always recomputed by Python.
- [ ] Generic tips are rejected; the injection fixture does not change the output; a possible minor forces `wholesome` and sets `tone_applied`; the review never roasts.
- [ ] Quick uses exactly 2 model calls; Full resumes from saved batch notes; a tone change runs only the Writer; the review reuses the saved analysis with no extra Analyst call.
- [ ] The review job moves `vibes.review_state` through its states, handles cached, fallback, and failed cases, and omits posting times when fewer than 12 timed posts exist.
- [ ] Groq down, quota exhausted, invalid key, invalid JSON, timeout, and job budget exceeded all end in a saved report (and a template review).
- [ ] The golden-set evaluation runs and its results are stored in `evals/`, with evidence validity, topic coverage, and safety at 100%.
- [ ] One real Groq run (free tier, manual) for the demo profile returns a valid report and review; read all three tones and the review by eye (specific, no generic tips, right voice) and record token usage per scan and per review to size the daily caps.

## 10. Phase 8 — Safety, Privacy, and Abuse Protection

**Objective:** the protections that keep the free app alive and respectful.

**Read:** PRD §13; Security.md (v2.1); TRD §9, §11; Database §9, §11.

**Build**

- Per-IP request limiter (slowapi) and daily scan caps in `scan_counters` (device and hashed IP; cache hits are free).
- Media proxy: host allow-list, type and size limits, SSRF protections, disk cache with `media_assets` rows, placeholder on failure.
- `DELETE /profiles/{username}/data` as a single transactional service (files first, then rows).
- Purge job: expired collections, orphaned media, old counters; scheduled by the worker.
- Salted hashing for IPs and comment authors (`HASH_SALT`).
- Security headers and a basic Content-Security-Policy compatible with the pinned frontend libraries and Google Fonts.
- Log hygiene: no secrets, no user text at INFO.

**Gate**

- [ ] Rate limits return `429` with `Retry-After`; daily caps return `DAILY_LIMIT_REACHED` and reset at UTC midnight.
- [ ] Media proxy rejects non-Instagram hosts, redirects to other hosts, private IPs, oversized files, and wrong types.
- [ ] Opt-out and purge remove all rows and cached files with no orphans.
- [ ] No usernames of followers, following, or commenters exist anywhere in the database.
- [ ] A scan of an opted-out username can be run again normally (opt-out deletes data; it does not blacklist).

## 11. Phase 9 — Frontend Foundation and Landing

**Objective:** the design system and the first screen, running against the real API.

**Read:** UI/UX v2.0 §1–6, §11, §13–14; TRD §10.

**Build**

- `tokens.css` (dark and Paper), `base.css` (reset, type, grain), `components.css`, `motion.css` with reduced-motion rules; self-hosted fonts (Inter Tight, Instrument Serif, DM Mono) with fallbacks.
- Hash router (`#/`, `#/scan/:id`, `#/vibe/:id`), `api.js` (device ID, envelope handling, timeout), `constants.js`, `copy.js`, `settings.js`, `a11y.js`, `aura.js`.
- Components: sheet (focus trap, `Esc`, swipe down), chips, toast, counter, stamp, shutter, grain.
- Landing: handle input with URL parsing and live validation, tone chips, depth switch, Develop it button (no double submit, handles `existing`, `cached`, errors), Your Rolls shelf from `GET /vibes`, demo rolls from `GET /meta`, footer line and Privacy sheet.
- Settings sheet and theme switching (Dark, Paper, Auto).

**Gate**

- [ ] Landing fits one 390 × 700 screen with at most 12 visible words and no gradient or hero art.
- [ ] Invalid handles shake and show one line; valid handles create a vibe via the API in demo mode.
- [ ] Past rolls and demo rolls render correctly, including the empty state.
- [ ] Both themes pass contrast checks; keyboard and screen reader basics work; reduced motion removes the cycling word and shutter animation.
- [ ] Frontend contains no secrets and no `innerHTML` with untrusted data (lint check).

## 12. Phase 10 — Scan Screen

**Objective:** the "developing" experience driven by real progress.

**Read:** UI/UX §7–8; API §4.2.

**Build**

- Scan view: photo through the media proxy, sharpening one step per completed stage (never backward), stage line with rotating variants, stage dots and mono counter, live region announcements.
- Polling by `poll_after_ms`, pause when hidden, stop at terminal status, long-wait state, *Skip* after the first stage.
- Guess game (local only) with `guess.js`.
- Completion: confetti on `completed` only, success haptic, hand-off to the result.
- All failure and edge states from UI §8 mapped from API error codes and vibe `error`, including cooldown and daily-limit screens with local times, retry, and demo alternatives.

**Gate**

- [ ] A demo scan shows each stage in order; the photo sharpens per completed stage; no percentages appear anywhere.
- [ ] Every row of the UI §8 table is reproducible (use demo fixtures and simulated API errors) and shows the specified primary action.
- [ ] Reduced motion shows a plain stage list instead of the sharpening photo; guess game and confetti are skippable.
- [ ] Switching tabs pauses polling; returning resumes it.

## 13. Phase 11 — Result Roll

**Objective:** the nine frames, rendered from the report.

**Read:** UI/UX §9; API §5; AI Analysis §6–7.

**Build**

- Story viewer: tap zones, swipe, hold to pause, segmented progress bars, mono frame counter and date stamp, dock, keyboard support; print eject entry.
- Frames 1–9 with their interactions: Aura (tilt, tagline re-roll, shake), Roast (scratch with tap alternative, reactions), The Full Tea (topic sub-swipe), Contact sheet (best and flop prints, flip tiles, guess comparison), Dial, Flag stack, Plot twist (hold to reveal), Quests (local XP), Share frame.
- Skip frames that have no data; show stamps for Sample, Estimate, Tiny sample, Backup roast, Demo data, and data age.
- Token-substituted text rendered with `textContent`; thumbnails via the media proxy with initial-letter fallback.

**v2.1:** Frame 1 shows the `profile_type` label; the "Demo data" stamp reads `collection.provider`.

**Gate**

- [ ] A demo result renders all nine frames in fixed order; a fixture with no comments skips the relevant content cleanly.
- [ ] Every number appears once per frame; estimates are stamped and explain themselves on tap.
- [ ] Every gesture has a button or key alternative; the dial has a table equivalent.
- [ ] A fallback report shows the "Backup roast" stamp; `tone_applied` differences show the one-line note.

* [ ] Frame 1 shows the profile type label; the Demo data stamp appears when `collection.provider` is `demo`.

## 14. Phase 12 — Sheets, Sharing, and Remaining Features

**Objective:** everything else in the feature coverage map.

**Read:** UI/UX §2, §9.2, §10; API §4.4–4.5b, §6–7.

**Build**

- Under the Hood (coverage summary, filters, all 22 modules with word statuses and sampling detail, data age, provider, model, prompt version).
- Past Rolls sheet; Glow-Up sheet with then/now slider and `comparable: false` handling.
- Full Summary sheet; More sheet: Change tone (new report version, "Developing again" overlay, version tabs), Try again, Remove my data (type-to-confirm flow with returned counts).
- Share: client-side Story (1080 × 1920) and Post (1080 × 1080) cards, photo off and handle on by default, Web Share, save image, copy "roast a friend" link (handle prefilled).
- Privacy sheet text and settings (clear this device's history).

**v2.1 — Full Review sheet (UI/UX §10.8):** More → Full review with the states none, pending, ready, fallback, and failed, plus the daily cap and not-ready handling; rating gauge with seven category bars and baseline notch; strengths and weaknesses; quick wins; 4-week plan; posting-times strip or the not-enough-data line; hashtag keep/drop/try with copy; caption tips; content ideas; bio rewrite with character counts and copy buttons; local checklists (`review-done:{vibe_id}`); a dot on More when a review finishes; no share card.

**Gate**

- [ ] Under the Hood shows exactly 22 modules with real statuses and never displays unsupported or restricted modules as completed.
- [ ] Changing tone creates a new report version without recollecting data and works offline of Instagram.
- [ ] Glow-Up works only for two scans of the same profile on the same device.
- [ ] Share cards export at both sizes with the safe defaults; the link prefills the landing input.
- [ ] Remove my data deletes server data and the UI confirms with counts; a following scan starts clean.

* [ ] The Full Review works end to end in demo mode (none, pending, ready), including a cached open, the daily cap, the not-ready case, failed with Try again, and the Backup review stamp.
* [ ] The gauge and bars have text equivalents, copy buttons work, checklists persist per vibe, and reduced motion shows final values.

## 15. Phase 13 — Polish, Accessibility, and Performance

**Objective:** premium feel without breaking the budget or inclusivity.

**Read:** UI/UX §5, §13, §16.

**Build**

- Motion pass (spring tokens, stagger, press feedback), haptics patterns, optional sounds (off by default, one mute control).
- Accessibility audit: contrast in both themes, focus order and rings, 44 px targets, live regions, `role="alert"` errors, reduced-motion parity for every signature moment, screen reader labels.
- Performance pass: payload ≤ 250 KB excluding images, JS ≤ 60 KB gzipped before optional libraries, lazy-load `canvas-confetti` and `html-to-image`, image aspect ratios fixed, one active canvas.
- Anti-slop review against UI §1.1: delete anything that carries no data or action; check copy budgets.
- Cross-browser and device checks (Chrome, Safari iOS, Firefox, a low-end Android device).

**Gate**

- [ ] Lighthouse mobile: Performance ≥ 85, Accessibility ≥ 95.
- [ ] LCP ≤ 2.0 s and animations hold 60 fps on a mid-range phone.
- [ ] The complete journey works with reduced motion on, with keyboard only, and with a screen reader spot check.
- [ ] The anti-slop checklist in UI §1.1 passes for every screen.

* [ ] The Full Review sheet passes the keyboard, focus-trap, and screen-reader checks and meets the contrast rules in both themes.

## 16. Phase 14 — Integration, Hardening, and Release

**Objective:** prove the whole system works, including under failure, and ship.

**Read:** Testing.md (v2.1); Security.md (v2.1); TRD §14–18; every acceptance list.

**Build and verify**

- End-to-end suite (demo mode): landing → scan → result → share; cache hit; in-flight duplicate; tone change; glow-up; retry; opt-out.
- **Failure drills:** kill the worker mid-collection; simulate Instagram `429` and checkpoint; stop MySQL briefly; disable Groq and the key; exceed the daily cap; send hostile captions and bios.
- **Live Instagram test (manual, low volume, a few public profiles you own or have permission to test):** one Quick Scan each; confirm collection, statuses, media proxy, and report; confirm that a block triggers cooldown rather than retries. Record what Instagram returned and any module that behaves differently from API §9; update the docs.
- **Free-hosting smoke test:** deploy with Docker Compose on a free option or locally; document that datacenter IPs are often blocked and that Demo mode and cached results keep the app usable.
- Security checklist (Security.md §9); dependency and license review; `HASH_SALT` and secrets rotation notes.
- Backup and restore of MySQL tested once; `README.md` with setup, environment variables, demo mode, known limitations, and the Instagram terms note (PRD §13).
- Final documentation pass: every doc matches the shipped behavior.

**v2.1 additions:** include the review flow (request, cached open, cap, failure, fallback) in the end-to-end suite; run the golden-set evaluation; add a Groq-down drill during a review; measure real token use per scan and per review and set `DAILY_SCANS_PER_DEVICE`, `DAILY_SCANS_PER_IP`, `DAILY_REVIEWS_PER_DEVICE`, and `DAILY_REVIEWS_PER_IP` from it.

**Where the checks are defined:** the failure drills, the live Instagram protocol, and the release checklist are in Testing.md §6, §7, and §10; the golden-set evaluation pass marks are in Testing.md §5; the security checklist is Security.md §9. Use those, and do not invent different ones.

**Gate (MVP Definition of Done)**

- [ ] Every acceptance-criteria list in PRD §20, TRD §18, Architecture §15, API §12, Database §13, AI Analysis §14, and UI/UX §16 is checked.
- [ ] A first-time user can paste a handle, wait without confusion, swipe through nine frames, and share a card, with no dead ends and no unhandled error.
- [ ] Every failure drill ends in a clear state: result, partial result, cached or demo alternative, or a friendly error with an action.
- [ ] No paid service is required to run the whole app.
- [ ] CI is green on the release commit and the version is tagged.

* [ ] The review flow and the golden-set evaluation are part of the end-to-end suite; real token usage per scan and per review is recorded and the daily caps are set from it.

## 17. Traceability: PRD Requirements to Phases

| FR | Requirement | Phases |
| --- | --- | --- |
| FR-01 | Validate and normalize input | 6, 9 |
| FR-02 | Distinguish error types | 4, 6, 10 |
| FR-03 | Tone and depth options | 6, 9 |
| FR-04 | Background collection via provider | 3, 4 |
| FR-05 | Per-module and job status, stage progress | 4, 6, 10 |
| FR-06 | Limits, collector concurrency of 1 | 4 |
| FR-07 | Circuit breaker and cooldown | 3, 4, 10 |
| FR-08 | MySQL storage with deduplication | 2, 4 |
| FR-09 | Deterministic statistics and scores | 5 |
| FR-10 | Validated report with fallback | 7 |
| FR-11 | Report versions, regeneration | 6, 7, 12 |
| FR-12 | Reuse collections under 24 h | 4, 6 |
| FR-13 | Per-device history and comparison | 6, 9, 12 |
| FR-14 | Media proxy | 8, 10, 11 |
| FR-15 | Demo mode | 3, 9–12 |
| FR-16 | Opt-out, retention, rate limits | 8, 12 |
| FR-17 | Share card export | 12 |
| FR-18 | 22-module coverage view | 6, 12 |

**v2.1:** add **FR-19 Profile Review** (on demand, evidence-based, never roasts) → Phases 2, 5, 6, 7, 12, 14. FR-10 (validated report with fallback) now covers both AI passes in Phase 7. Add FR-19 to PRD §15.

UI feature coverage (UI/UX §2) is built in Phases 9–12 and verified in Phase 13–14.

## 18. Risk Register

| Risk | Impact | Mitigation | Phase |
| --- | --- | --- | --- |
| Instagram blocks Instaloader | Live scans fail | Provider layer, cache, cooldown, demo mode, honest error screens | 3, 4, 14 |
| Groq quota, model, or terms change | No AI text | Configurable model, fallback model, template reports, quota semaphore | 7 |
| Free host IP blocked by Instagram | Live scans fail in production | Document; demo and cache; run collector from a home or office connection if needed | 14 |
| Number hallucination or unsafe roast | Trust and safety | Number tokens, evidence rules, banned-topic checks, template fallback | 7 |
| Scope creep (Followers, Stories, Battle) | Delays | MVP table in PRD §4; Later items stay out | all |
| Docs drift from code | Rework | Phase 0 alignment; docs updated in each Definition of Done | all |
| Heavy animation hurts low-end phones | Poor experience | Budgets, reduced-motion parity, performance gate | 13 |
| Privacy complaints | Reputation | Public-only data, minimal storage, opt-out, 30-day retention, safe share defaults | 8, 12 |

**v2.1 risks:** (1) two-pass scans and reviews exhaust the free Groq quota → reuse the saved analysis, generate reviews only on demand, cap reviews, measure tokens (Phases 7 and 14); (2) analysis quality varies → rubric, few-shot examples, golden-set evaluation (Phase 7); (3) a provider model update changes behavior → version prompts and re-run the evaluation before changing `GROQ_MODEL`.

## 19. Rules for the AI Coding Agent

1. Implement one phase at a time; summarize what was built and which gate items passed before starting the next.
2. Never change a status, tone, depth, stage, error code, or schema field name without updating all documents and `constants` files.
3. Never call Instagram or Groq from the API process; never import Instaloader outside `InstaloaderProvider`.
4. Never add a paid dependency or a service that needs a credit card.
5. Never store follower, following, or commenter usernames, raw IPs, or Instagram credentials.
6. Python computes all facts, scores, the archetype, and the overall rating; every number in AI text must pass number verification against stored facts.
7. Tests accompany code in the same phase; mock Instagram and Groq in tests.
8. When a document is ambiguous or two documents disagree, stop, list the conflict, and ask; do not guess.

**v2.1 additions to these rules:** never let the AI set an overall rating, the archetype, or any fact; every number in AI text must pass number verification; the Profile Review is generated only on demand and never roasts; reuse the saved analysis instead of calling the Analyst again.

## 20. Related Documents

`PRD.md`, `TRD.md`, `Architecture.md`, `API.md`, `Database.md`, `Ai Analysis.md`, `UI-UX.md`, `Security.md`, `Testing.md`.
