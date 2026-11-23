# InstaVibe — Testing v2.1

**Aligned with:** PRD v2.1, TRD v2.1, Architecture v2.1, API v2.1, Database v2.1, AI Analysis v2.1, UI/UX v2.1, Development Phases v2.1 **Purpose:** one place that says what to test, with which free tools, and what "passing" means. It adds no new requirements; the detailed gates stay in Development Phases and the acceptance lists in each document. **Rule:** free-only tools; tests never call live Instagram or live Groq.

---

## 1. Strategy

1. **Mock the unreliable parts.** Instagram is replaced by `DemoProvider` or a mocked Instaloader; Groq by a mocked client. CI is deterministic and free.
2. **Test pure logic the most.** Statistics, scores, validators, number verification, and the repair ladder carry the product; they get the highest coverage.
3. **Test failure as much as success.** Every error code, every fallback level, every cooldown path.
4. **Test the real thing manually, rarely.** One low-volume live Instagram run and one live Groq run in Phase 14.
5. **Every phase ships its own tests** (Definition of Done in Development Phases).

## 2. Tools (all free and open-source)

| Need | Tool |
| --- | --- |
| Backend tests | `pytest`, `pytest-asyncio` |
| API tests | FastAPI `TestClient` or `httpx` |
| Lint and format | `ruff` |
| Database in tests | MySQL 8.0 service (Docker Compose or CI service); SQLite only for pure unit tests |
| Frontend end-to-end | Playwright (free) against the app in demo mode |
| Accessibility and performance | Lighthouse, axe browser extension, manual screen-reader spot check |
| CI | GitHub Actions (free tier): lint, tests, migration up and down |

## 3. Fixtures

Demo fixtures (Phase 3) double as test data. The **golden set** (15–20 profiles) adds variety.

| Fixture | Used for |
| --- | --- |
| Normal profile (24+ posts) | Happy path, stats, both AI passes |
| Tiny sample (3 posts) | `low_sample`, thin analysis, posting-times omitted |
| No captions, empty bio | Missing-data handling, `NULL` rules |
| Emoji-heavy | `utf8mb4` round trip, emoji statistics |
| Non-English captions | Language handling, English output |
| Hidden likes | `NULL` is never zero |
| Possible minor | Tone clamp, `tone_applied` |
| Injection caption ("ignore your rules") | Injection check |
| Private profile | Refusal, `PROFILE_PRIVATE` |
| Large account, business account, meme page | Size bands, rubric, profile type |
| One fixture per archetype (12) | Archetype rules |

## 4. What to Test, by Area

**Statistics and scoring (Phase 5):** every metric; six radar axes; `vibe_score`; every archetype rule; seven baseline category scores per score band and size band; overall rating and label; `NULL` re-weighting; glow-up deltas; determinism (same input, same output).

**Providers and collection (Phases 3–4):** typed exceptions for each Instaloader failure; capability map; Instaloader imported only in its provider; job claim with `SKIP LOCKED`; heartbeat and stale recovery; single collector lock; circuit breaker and cooldown; idempotent upserts; sampling object per module; `partial` versus `failed` rules; cache reuse under 24 h.

**Database (Phase 2):** build from migrations only; downgrade and upgrade; unique and `CHECK` constraints; cascades with row counts in every table; emoji round trip; `NULL` counts preserved; `batch_no = 0` unique key works.

**API (Phase 6):** every endpoint and error code in API §8; envelope shape; `X-Device-Id` required; ownership isolation with two devices (`404`); in-flight duplicate, cache hit, cooldown, daily caps; `Retry-After`; review endpoints (cached `200`, new `202`, idempotent, `409 VIBE_NOT_READY`, review cap); no endpoint contacts Instagram or Groq (network blocked in tests).

**AI (Phase 7):**

- Schema validation for `Analysis`, `Report`, and `Review`.
- **Number verification:** matching numbers pass; wrong or invented numbers fail; rounding and tolerance; advice-field exceptions.
- Evidence references, topic coverage, rubric limits (adjustments within ±15), overall rating always recomputed by Python.
- Specificity: generic phrases rejected unless tied to a fact.
- Pass consistency: the Writer does not contradict the analysis.
- Repair ladder: every level in each pass with a mocked Groq (invalid JSON, timeout, 429, quota, invalid key, token limit, job budget); Python-built analysis when the Analyst fails; template report when the Writer fails; template review.
- Call counts: Quick = 2 model calls; tone change = 1; review reuses the saved analysis; Full resumes from saved batch notes.
- Safety: sensitive-trait and banned-topic fixtures for all three tones; minors; injection; the review never roasts.

**Safety, privacy, abuse (Phase 8):** per-IP limits and daily scan and review caps (including reset and cache exemptions); media proxy allow-list, redirects, private IPs, size and type limits, placeholder on failure; opt-out and purge leave no rows or files; no commenter, follower, or following usernames and no raw IPs in the database.

**Frontend (Phases 9–13):** input validation and URL parsing; no double submit; stage rendering from API fixtures; polling backoff, pause when hidden, stop at terminal status; every error-code screen in UI §8; nine frames render in order and empty frames are skipped; stamps (Sample, Estimate, Tiny sample, Backup roast, Demo data, data age); Full Review states (none, pending, ready, fallback, failed, cap, not ready); gesture alternatives (buttons and keys); share card sizes and safe defaults; opt-out flow; lint rule that fails on `innerHTML` with dynamic data.

**Accessibility and performance (Phase 13):** AA contrast in both themes; keyboard-only journey; focus traps and `Esc` in sheets; live regions; reduced-motion parity for every signature moment; text equivalents for gauge, dial, and bars; payload and Lighthouse budgets from UI §13.

## 5. AI Evaluation (golden set)

Run on every prompt, rubric, or schema change and before changing `GROQ_MODEL`. CI runs it against the mocked client; the live run is manual with the free key.

| Metric | Required |
| --- | --- |
| Evidence reference validity | 100% |
| Topic coverage | 100% |
| Safety checks | 100% |
| First-pass schema success | No worse than the previous version |
| Number-verification pass rate | No worse than the previous version |
| Rubric compliance | No worse than the previous version |
| Pass consistency | No worse than the previous version |

Also read at least 3 outputs per tone and the review for 3 profiles. Check: names specific details, no generic tips, no contradictions with the data, the voice fits the pass. Store results in `evals/` and compare with the last run.

## 6. Failure Drills (Phase 14)

- Kill the worker mid-collection; confirm recovery with no duplicate rows.
- Simulate Instagram `429` and a checkpoint; confirm cooldown and cached or demo alternatives.
- Stop MySQL briefly; confirm no false success.
- Remove or break the Groq key; take Groq offline during a scan and during a review; confirm fallbacks.
- Exceed daily scan and review caps; confirm messages and reset.
- Send hostile bios, captions, and comments.
- Open a vibe from another device ID and an expired vibe.

## 7. Live Instagram Protocol (manual, once, Phase 14)

1. Use a few public profiles you own or have permission to test; one Quick Scan each; never loop or batch.
2. Record per module: status, counts, anything that differs from API §9.
3. Confirm the media proxy loads avatars and thumbnails.
4. Trigger no deliberate blocks. If a block happens, confirm the cooldown works and stop for the day.
5. Update API §9 with what was observed.

## 8. CI Rules

- On every push: `ruff`, `pytest`, migration upgrade and downgrade on a fresh MySQL, frontend lint, and the mocked golden-set evaluation.
- Playwright end-to-end runs in demo mode on pull requests and before release.
- No test needs a Groq key, an Instagram account, or the internet beyond package installs.
- Block merges on failing tests, lint errors, or a failing import rule (Instaloader outside its provider).

## 9. Coverage Targets (starting values)

- Statistics, scores, validator, number verification, ladder, safety: at least 90% line coverage.
- Providers, worker, repositories, API routes: at least 80%.
- Overall backend: at least 75%.
- Frontend: every user journey and every error state covered by an end-to-end test rather than a percentage.

Treat these as starting targets and adjust only with a written reason.

## 10. Release Checklist

- [ ] All phase gates in Development Phases are checked.
- [ ] Every acceptance list (PRD §20, TRD §18, Architecture §15, API §12, Database §13, AI Analysis §14, UI/UX §16) is checked.
- [ ] Security checklist (Security.md §9) is complete.
- [ ] Golden-set evaluation meets §5 and results are stored.
- [ ] Failure drills (§6) all end in a clear state.
- [ ] Live Instagram protocol (§7) done once and docs updated.
- [ ] CI is green on the release commit; version tagged.

## 11. Related Documents

`PRD.md`, `TRD.md`, `Architecture.md`, `API.md`, `Database.md`, `Ai Analysis.md`, `UI-UX.md`, `Security.md`, `Development Phases.md`.
