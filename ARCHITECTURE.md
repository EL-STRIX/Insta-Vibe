# Architecture — InstaVibe

InstaVibe is built around **strict separation of concerns**: the web API never blocks on Instagram scraping or LLM calls, Python owns all numbers and scoring, and the AI layer focuses purely on creative synthesis within strict token and safety bounds.

---

## High-Level System Flow

```mermaid
flowchart LR
    UI["Frontend SPA (Vanilla JS + Canvas)"] -->|REST + Polling| API["FastAPI API (Uvicorn)"]
    API -->|Read / Enqueue| DB[("SQLite / MySQL")]
    API -->|Serve Cached Media| Cache["media_cache/"]
    Worker["Background Worker"] -->|Claim Jobs| DB
    Worker -->|Public Scrape| IG["InstaloaderProvider"]
    Worker -->|12-Module Facts + Scoring| Stats["Stats & Dossier Engine"]
    Stats -->|Capped Digest| AI["Groq AI + 4-Level Ladder"]
    Worker -->|24h Cleanup| Purge["PurgeService"]
```

---

## Core Components

### 1. Frontend (`frontend/`)
- **Zero-build Vanilla ES Modules** served directly by FastAPI (`/static` + `/`).
- **Hash Router** ([router.js](frontend/js/router.js)) coordinating `#/` (Landing + Solo/Battle mode & live cooldown banner), `#/scan/:id` (Developing view), `#/vibe/:id` (Dossier with Receipts + interactive Side Quests & 7-slide Story mode), and `#/battle/:vibeA/:vibeB` (Head-to-Head Vibe Battle).
- **Canvas Share Card Generator** ([share.js](frontend/js/share.js), [battle.js](frontend/js/views/battle.js)) rendering 9:16 Story (`1080x1920`), 1:1 Square (`1080x1080`), and 9:16 VS Battle PNGs locally in the browser with Roast Picker (`01`/`02`/`03`) and `Darkroom` / `Paper` theme switching.
- **Accessible Sheets & A11y** ([sheet.js](frontend/js/components/sheet.js), [a11y.js](frontend/js/a11y.js)) managing focus, `Escape` dismissal, sound synthesis, and reduced-motion preferences.

### 2. Web API (`backend/app/api/`)
- FastAPI application factory in [main.py](backend/app/main.py), including server-rendered OpenGraph link previews at `GET /share/{vibe_id}`.
- Head-to-Head Battle endpoints (`POST /api/v1/battle`, `GET /api/v1/battle/{vibe_a_id}/{vibe_b_id}`) in [battle.py](backend/app/api/routes/battle.py) and curated receipts (`GET /api/v1/vibes/{vibe_id}/receipts`) in [vibes.py](backend/app/api/routes/vibes.py).
- Enforces SlowAPI per-IP rate limits, `X-Request-Id` tracing, and standardized JSON error envelopes (`PROFILE_NOT_FOUND`, `PROFILE_PRIVATE`, `RATE_LIMITED`, etc.).
- Checks for valid cached `Collection` records (<24h) before enqueueing a new background job.

### 3. Background Worker & Job Lifecycle (`backend/app/worker/`)
- Runs independently via `python -m backend.app.worker.main`.
- Claims pending jobs atomically ([claim.py](backend/app/worker/claim.py)), emits heartbeats, recovers stale jobs ([recovery.py](backend/app/worker/recovery.py)), and protects against upstream Instagram blocks using a circuit breaker ([circuit_breaker.py](backend/app/worker/circuit_breaker.py)).
- Runs `PurgeService` ([purge.py](backend/app/worker/purge.py)) periodically to wipe expired profiles, collections, vibes, media files, and old scan counters after 24 hours.

### 4. Data Collection & 12-Module Pipeline (`backend/app/providers/`, `backend/app/pipeline/`)
- `InstaloaderProvider` ([instaloader_provider.py](backend/app/providers/instaloader_provider.py)) is the **only** module allowed to import `instaloader`.
- Translates upstream errors into typed `AppException` subclasses before they reach the pipeline or API.
- Extracts/derives 12 modules (`profile`, `posts`, `reels`, `likes`, `mentions`, `locations`, `hashtags`, `audio`, `collaboration`, `external-links`, `analytics`, `history`) up to `QUICK_MAX_POSTS=24` or `FULL_MAX_POSTS=50`.

### 5. Deterministic Scoring & AI Dossier (`backend/app/stats/`, `backend/app/ai/`)
- **Scoring, Battle & Receipts ([scoring.py](backend/app/stats/scoring.py), [battle.py](backend/app/stats/battle.py), [receipts.py](backend/app/stats/receipts.py)):** Deterministically computes the 6 Aura Radar axes, `vibe_score` (`0–100`), archetype, 1v1 compatibility score/superlatives, and up to 4 curated Dossier receipt highlights.
- **Digest Builder ([dossier.py](backend/app/stats/dossier.py)):** Compresses profile evidence into character-capped JSON budgets (`AI_WRITER_CHAR_BUDGET=12000`, `AI_ANALYST_CHAR_BUDGET=24000`, `AI_REVIEW_CHAR_BUDGET=16000`).
- **AI Synthesis & 4-Level Ladder ([groq_client.py](backend/app/ai/groq_client.py), [ladder.py](backend/app/ai/ladder.py)):**
  - **Level 1:** Primary Groq model (`qwen/qwen3.8-27b`) with strict output token caps (`950`).
  - **Level 2 / 3:** Fast repair / fallback model (`llama-3.3-70b-versatile`) with smart `429` bailout (`>8s` retry-after skips wasted retries).
  - **Level 4:** Deterministic profile-specific fallback builder so users always receive an accurate result even if upstream AI is rate-limited.
