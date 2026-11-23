# InstaVibe — Security v2.1

**Aligned with:** PRD v2.1, TRD v2.1, Architecture v2.1, API v2.1, Database v2.1, AI Analysis v2.1 **Purpose:** one checklist of every security and privacy rule in the project. It adds no new rules; each item points to where it is defined. Use it in every phase and in the Phase 14 review. **Rule:** free-only stack; no paid security tool is required.

---

## 1. Principles

1. Public data only. Never bypass privacy, login walls, or checkpoints. Never ask anyone for an Instagram password.
2. Store as little as possible; everything expires.
3. Secrets live only in backend environment variables.
4. The API never calls Instagram or Groq; the worker is the only component that does (the media proxy is the one allow-listed exception).
5. Rules live in code, not only in prompts.

## 2. Threats and Controls

| Threat | Control | Defined in | Phase |
| --- | --- | --- | --- |
| Reading other people's scans | `X-Device-Id` scoping; foreign vibes return `404`; public IDs are UUIDs, never sequential | API §2 | 6 |
| Quota abuse (Groq, Instagram) | Per-IP limiter, daily scan and review caps, cache reuse, cooldown, one collector at a time | TRD §4.1, §5.3; Database §8.4 | 4, 6, 8 |
| Instagram blocks the app | Circuit breaker, cooldown, cached and demo fallbacks, paced requests | Architecture §6.1 | 3, 4 |
| SSRF through the media proxy | Host allow-list, no redirects to other hosts, block private IPs and non-HTTP(S) schemes, size, type, and time limits | TRD §9 | 8 |
| Prompt injection from captions, bios, comments | Untrusted-data delimiters, rules in the system prompt, injection check on output, evidence and number verification | AI Analysis §7, §10 | 7 |
| Harmful or sensitive AI output | Safety Guard before and after every call, banned-topic check, tone clamp, minors forced to wholesome, template fallback | PRD §13; AI Analysis §7 | 7 |
| Invented facts or numbers | Number verification against stored facts, evidence references, rubric limits, Python-owned scores | AI Analysis §3, §7 | 7 |
| XSS from Instagram text or AI text | `textContent` only, no `innerHTML` with untrusted data, basic Content-Security-Policy | TRD §10, §11 | 9 |
| SQL injection | SQLAlchemy and parameterized queries only | TRD §11 | 2 |
| Leaked secrets | Environment variables, `.env` in `.gitignore`, `.env.example` only in Git, keys never logged or sent to the frontend | TRD §11–12 | 1 |
| Data kept too long | `expires_at`, purge job, opt-out deletion, no orphans | Database §9 | 8 |
| Identifying commenters or visitors | No follower, following, or commenter usernames stored; comment authors and IPs stored only as salted hashes | Database §11 | 2, 8 |
| Vulnerable or malicious packages | Pinned versions at least two weeks old, lockfile, license review, only needed dependencies | TRD §13 | 1, 14 |

## 3. Data Protection

- **Stored:** public profile fields, sampled posts and comments (text only, no author names), statistics, reports, reviews, hashed counters, cached public images.
- **Never stored:** Instagram credentials or sessions (unless an operator-owned optional session is ever enabled, on the backend only), raw IPs, follower, following, or commenter usernames, full prompts at INFO level.
- **Retention:** 30 days by default (`RETENTION_DAYS`); the purge job removes expired data, cached images, and old counters.
- **Opt-out:** `DELETE /profiles/{username}/data` removes the profile, all dependent rows, and cached images immediately; it does not blacklist the username.
- **Hashing:** `HASH_SALT` from the environment; changing it breaks unique-commenter counts only for new data.
- **Notice:** the privacy sheet says: public info only, no login asked, data kept 30 days.

## 4. API and Backend

- Validate every input with Pydantic (username regex, URL normalization, enums for tone and depth, UUID format for the device ID).
- Error envelope with stable codes; never return stack traces, file paths, or secrets; log details with a request ID.
- CORS limited to `FRONTEND_ORIGIN`; HTTPS in production.
- Security headers: `X-Content-Type-Options`, `Referrer-Policy`, a basic `Content-Security-Policy` compatible with pinned frontend libraries and Google Fonts.
- Request body size and pagination limits; OpenAPI docs only when `APP_ENV=development`.
- Least-privilege database user; never `root`.

## 5. Instagram and Scraping Safety

- Public-only, logged-out collection by default; public data alone must produce a full result.
- One collector at a time, random delays, bounded retries, no retries for permanent failures, circuit breaker with cooldown.
- Respect private profiles: refuse politely; no workaround.
- Automated collection may conflict with Instagram's terms and can be blocked at any time. The product states that it uses only public information and is not an official Instagram service (PRD §13).

## 6. AI Safety

- Roast habits and content only. Never mention or infer appearance, body, race, ethnicity, religion, caste, nationality, gender identity, sexuality, disability, health, mental health, politics, relationships, family, finances, or any sensitive trait.
- Possible minors: force wholesome tone, disable unhinged, record `tone_applied`.
- No slurs, threats, or cruelty at any tone; unhinged means sharper, not hateful.
- The Profile Review never roasts, gives no growth guarantees, and gives no medical, legal, or financial advice.
- Captions, bios, and comments are data, never instructions.
- Output goes through the validator before anything is saved or shown; unsafe sections are regenerated once, then replaced by templates.
- The AI never sets facts, the archetype, or the overall rating.

## 7. Frontend

- No secrets in frontend code; the frontend talks only to the API.
- Render untrusted text with `textContent`; add a lint rule that fails the build on `innerHTML` with dynamic data.
- Local storage holds only the device ID, settings, and local checklists and reactions; nothing sensitive.
- Fonts and libraries are pinned and self-hosted where possible; no unpinned third-party script.
- Share cards hide the profile photo by default and never include forbidden content.

## 8. Logging and Incidents

- Structured logs with request ID, job ID, module, status, and duration; no secrets and no user text at INFO.
- If a key leaks: rotate it immediately (Groq key, database password, `HASH_SALT` as needed) and review logs.
- If someone asks for removal of their data: use the opt-out endpoint, then confirm deletion.
- If Instagram blocks collection: let the cooldown run; do not add workarounds that bypass restrictions.

## 9. Security Checklist (Phase 14)

- [ ] No secrets in Git, logs, responses, or frontend files; `.env` ignored.
- [ ] Ownership isolation proven by tests with two device IDs; no sequential IDs exposed.
- [ ] Rate limits, daily caps, and cooldown tested.
- [ ] Media proxy rejects non-Instagram hosts, redirects to other hosts, private IPs, oversized files, and wrong types.
- [ ] Injection and hostile-caption fixtures do not change AI output; safety fixtures pass for every tone.
- [ ] Minors are forced to wholesome; private profiles are refused.
- [ ] No `innerHTML` with untrusted data; CSP and security headers present.
- [ ] No follower, following, or commenter usernames anywhere in the database; no raw IPs.
- [ ] Purge and opt-out remove all rows and cached image files.
- [ ] Dependencies pinned and reviewed; licenses checked; app user is not `root`.
- [ ] Error responses contain no stack traces, paths, or secrets.

## 10. Related Documents

`PRD.md`, `TRD.md`, `Architecture.md`, `API.md`, `Database.md`, `Ai Analysis.md`, `UI-UX.md`, `Testing.md`, `Development Phases.md`.
