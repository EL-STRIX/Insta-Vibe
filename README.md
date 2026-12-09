# InstaVibe — The Darkroom Vibe Check

> Enter a public Instagram handle. Watch the film develop. Get a brutally honest (or wholesome) Gen-Z vibe dossier—built from real grid signals, deterministic scoring, and AI synthesis.

InstaVibe is an entertainment-first Instagram profile analyzer wrapped in a **camera darkroom** aesthetic. Instead of generic templates or empty guesses, it inspects a public profile's actual posts, captions, hashtags, cadence, and engagement patterns—computes a deterministic 6-axis **Aura Radar** and **Vibe Score** in Python—and pairs those facts with an AI-written Gen-Z roast, green/red flags, side quests, full profile story, and shareable **9:16 / 1:1** darkroom cards.

---

## Why InstaVibe?

Most "profile analyzer" tools either ask for your Instagram password (a huge security risk) or spit out the exact same horoscope-style copy for every account. InstaVibe takes a different approach:

- **Zero-Login, Public Grid Only:** Never asks for Instagram passwords, cookies, or OAuth tokens.
- **Deterministic Math First, AI Second:** Python computes all statistics, radar axes (`Main char`, `Aesthetic`, `Consistency`, `Chaos`, `Hype`, `Mystery`), archetype, and Vibe Score (`0–100`). The LLM only writes the narrative around verified facts.
- **12-Module Profile Pipeline:** Extracts and derives signals across profile metadata, posts, reels, likes/hidden-likes, mentions, locations, hashtags, audio, collaborations, external links, analytics, and snapshot history.
- **3 Tone Modes & 2 Scan Depths:**
  - **Tones:** `Soft` (`wholesome`), `Medium` (`medium`), and `Unhinged` (`unhinged`)
  - **Depths:** `Quick` (up to **24** posts) and `Deep` (up to **50** posts)
- **Built-in Share Cards & Coach Review:** Export high-DPI **9:16 Story** or **1:1 Square** PNG cards with Aura Radar, Vibe DNA, and highlight roast (`by EL-STRIX`), or request an on-demand Coach Review with a 4-week plan and bio/hashtag ideas.
- **24-Hour Auto-Wipe Privacy:** Every cached profile, collection, vibe report, and media asset is automatically purged after **24 hours**, with one-click manual deletion also available in Settings.

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Backend API** | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, SlowAPI |
| **Background Worker** | Async job loop (`backend.app.worker.main`) + 24h `PurgeService` |
| **Database** | SQLAlchemy 2 + Alembic (SQLite for local dev, MySQL 8.0+ ready) |
| **Collection** | `InstaloaderProvider` (zero-login public profile & post scraping) |
| **AI Synthesis** | Groq API (`qwen/qwen3.8-27b` primary, `llama-3.3-70b-versatile` fallback) with 4-level ladder |
| **Frontend** | Vanilla ES Modules (no build step), CSS Darkroom/Paper themes, Canvas 2D share renderer |
| **Testing & Lint** | `pytest` (128 tests), `ruff`, `node --check` |

---

## Quick Start (Local Development)

### Prerequisites
- **Python 3.11+**
- **Node.js** *(optional, for `node --check` JS syntax verification)*
- A free **Groq API Key** *(optional in `testing`; if unset or `mock_*` in dev/test, mock AI responses are used)*

### 1. Clone & Create Virtual Environment

```powershell
git clone <your-repo-url>
cd "Insta Vibe"

python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r backend/requirements.txt
```

### 2. Configure Environment Variables

Copy `.env.example` to `.env` and set your `GROQ_API_KEY` and `HASH_SALT`:

```powershell
cp .env.example .env
```

### 3. Run Database Migrations

```powershell
alembic -c alembic.ini upgrade head
```

### 4. Start the App (Two Terminals Required)

InstaVibe separates web requests from scraping and AI synthesis, so run the API server and worker side-by-side:

**Terminal 1 — FastAPI Web Server (`uvicorn`):**
```powershell
.venv\Scripts\uvicorn.exe backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 — Background Worker:**
```powershell
.venv\Scripts\python.exe -m backend.app.worker.main
```

Then open **http://127.0.0.1:8000** in your browser.

---

## Key Features at a Glance

- **Darkroom Scan Experience:** Live 5-stage progress tracker (`Resolving public profile` → `Reading posts & reels` → `Computing grid signals` → `Writing Gen-Z vibe check` → `Finalizing dossier`) with optional sound & reduced-motion controls.
- **Dossier & Story Modes:** Switch seamlessly between the full scrollable dossier and a 7-slide swipeable Story view.
- **Smart Edge States:** Friendly Gen-Z feedback when a profile is private/locked, doesn't exist, or hits an Instagram cooldown.
- **Darkroom & Paper Themes:** Instant dark/light mode toggle across landing, scan, dossier, and share cards.

---

## Environment Variables Reference

All configuration lives in [config.py](backend/app/core/config.py) via `pydantic-settings`:

| Variable | Default | Description |
|---|---|---|
| `APP_ENV` | `development` | `development`, `testing`, or `production` |
| `DATABASE_URL` | `None` *(SQLite/MySQL)* | Full SQLAlchemy connection string |
| `DATA_PROVIDER` | `instaloader` | Data collection backend |
| `GROQ_API_KEY` | `""` | Groq API key (required outside `testing`) |
| `GROQ_MODEL` | `qwen/qwen3.8-27b` | Primary Groq LLM |
| `GROQ_FALLBACK_MODEL` | `llama-3.3-70b-versatile` | Fast fallback Groq LLM |
| `QUICK_MAX_POSTS` | `24` | Max posts scanned in Quick mode |
| `FULL_MAX_POSTS` | `50` | Max posts scanned in Deep mode |
| `CACHE_TTL_HOURS` | `24` | Cached scan lifetime in hours |
| `RETENTION_DAYS` | `1` | Days before stored data auto-purges (24h) |
| `DAILY_SCANS_PER_DEVICE` | `5` | Daily scan limit per device ID |
| `DAILY_SCANS_PER_IP` | `20` | Daily scan limit per hashed IP |
| `DAILY_REVIEWS_PER_DEVICE` | `10` | Daily Coach Review limit per device |
| `DAILY_REVIEWS_PER_IP` | `30` | Daily Coach Review limit per hashed IP |
| `HASH_SALT` | `change_me` | Salt for device/IP privacy hashing |

---

## Verification & Quality Checks

```powershell
# Run backend test suite (128 tests)
.venv\Scripts\pytest.exe backend/tests -q

# Lint & formatting check
.venv\Scripts\ruff.exe check backend/app backend/tests

# Frontend JS syntax check (PowerShell)
Get-ChildItem -Path "frontend\js" -Recurse -Filter "*.js" | ForEach-Object { node --check $_.FullName }
```

---

## Project Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — System design, 12-module pipeline, scoring engine, and AI fallback ladder
- [SECURITY.md](SECURITY.md) — Privacy model, 24h auto-purge, PII & prompt-injection guards, and reporting
- [CONTRIBUTING.md](CONTRIBUTING.md) — Local workflow, code standards, and pull request checklist

---

## Author & License

Built by **EL-STRIX**.  
Licensed under the **MIT License**.
