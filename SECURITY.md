# Security & Privacy Policy

InstaVibe is designed from the ground up as a **public-data-only, short-retention** web application.

---

## Privacy & Data Minimization Guarantees

1. **Zero Instagram Credentials:** InstaVibe never requests, accepts, or stores Instagram passwords, session cookies, or private OAuth tokens. Only publicly accessible grids are analyzed.
2. **Automatic 24-Hour Data Wipe:**
   - Every profile collection expires after **24 hours** (`CACHE_TTL_HOURS=24`, `RETENTION_DAYS=1`).
   - `PurgeService` ([purge.py](backend/app/worker/purge.py)) automatically removes expired collections, associated vibes, orphaned profiles, cached media files in `media_cache/`, old completed/failed jobs, and aged scan counters.
   - Users can also trigger immediate deletion of stored profile data at any time from the Settings sheet.
3. **PII Redaction Before AI Processing:**
   - [loader.py](backend/app/ai/loader.py) strips email addresses (`[email hidden]`) and phone numbers (`[phone hidden]`) from bios and captions before building AI prompts.
   - Client IPs and device identifiers are hashed with `HASH_SALT` before being stored in rate-limit counters.
4. **AI Safety & Content Guardrails:**
   - [safety.py](backend/app/ai/safety.py) scans bios and captions for indicators of possible minor accounts and automatically clamps `unhinged` tone down to `wholesome`.
   - Prompt-injection signatures (`<profile_data>`, instruction override attempts) and sensitive protected traits are actively filtered.
5. **Secret Isolation & Safe Link Previews:**
   - `GROQ_API_KEY`, `HASH_SALT`, and database credentials are loaded via environment variables (`.env`) and are never logged, serialized into API responses, or committed to git (`.env` is gitignored).
   - Server-rendered OpenGraph metadata at `/share/{vibe_id}` escapes all dynamic profile/report strings with `html.escape(..., quote=True)` to prevent XSS and redirects cross-device visitors safely to `/#/?u={username}`.

---

## Abuse Prevention & Rate Limiting

- **Per-Device & Per-IP Quotas:** Enforced via SlowAPI and database `ScanCounter` limits (`DAILY_SCANS_PER_DEVICE=5`, `DAILY_SCANS_PER_IP=20`, `DAILY_REVIEWS_PER_DEVICE=10`, `DAILY_REVIEWS_PER_IP=30`).
- **Upstream Circuit Breaker:** Detects Instagram rate-limiting (`429`) and checkpoint challenges, entering a temporary cooldown (`COOLDOWN_MINUTES=15`) rather than hammering upstream endpoints.

---

## Reporting a Vulnerability

If you discover a security or privacy issue in InstaVibe:

1. **Do not** open a public GitHub issue with exploit details or exposed secrets.
2. Contact the maintainer (**EL-STRIX**) directly with:
   - A clear description of the vulnerability and affected file/endpoint
   - Minimal steps to reproduce
   - Suggested remediation (if known)

Confirmed issues affecting privacy, PII handling, or secret exposure will be prioritized immediately.
