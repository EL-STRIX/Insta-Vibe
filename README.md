# InstaVibe — The Darkroom Vibe Check

[![CI](https://github.com/instavibe/instavibe/actions/workflows/ci.yml/badge.svg)](https://github.com/instavibe/instavibe/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

InstaVibe is an entertainment-first Instagram vibe-check web application built with a premium camera darkroom aesthetic. Given a public Instagram handle, it develops an evidence-based archetype, vibe score, Gen-Z roast lines, signals (red/green flags), deterministic radar scores, quests, and an on-demand coach-style Profile Review.

---

## 1. Principles & Free-Only Policy

- **100% Free Stack:** Zero paid APIs, no proxies, no cloud credits required. Runs entirely on free open-source infrastructure (FastAPI, MySQL, vanilla JS, Instaloader, and free-tier Groq API).
- **Public Data Only:** Never asks for Instagram passwords, cookies, or credentials.
- **Privacy First:** Never stores follower, following, or commenter usernames, raw IP addresses, or secrets. All cached collections auto-purge in 30 days. One-click opt-out available.
- **Worker Isolation:** The API never calls Instagram or Groq directly; background worker processes collection and AI synthesis asynchronously.
- **Deterministic Facts:** Python computes all statistics, radar axes, archetype assignment, and overall rating; AI text numbers must pass verification against computed facts.
- **Instagram Terms Note (PRD §13):** Automated collection may conflict with Instagram Terms of Use and datacenter IPs are frequently blocked. InstaVibe gracefully detects blocks and checkpoint challenges, triggers automatic cooldowns, and falls back to cached results or pre-packaged demo profiles.

---

## 2. Quick Start (Local Development)

### Prerequisites
- Python 3.11+
- MySQL 8.0+ (or SQLite in testing)
- Node.js / Modern Browser (Chrome, Safari, Firefox)

### Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/instavibe/instavibe.git
   cd instavibe
   ```

2. **Set up Python Virtual Environment:**
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate
   pip install -r backend/requirements.txt
   ```

3. **Configure Environment Variables:**
   ```bash
   cp .env.example .env
   # Set DEMO_MODE=true for testing without Instagram or Groq API keys
   ```

4. **Database Migrations:**
   ```bash
   alembic -c backend/alembic.ini upgrade head
   ```

5. **Start API Server:**
   ```bash
   uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
   ```

6. **Start Background Worker:**
   ```bash
   python -m backend.app.worker.worker
   ```

7. **Open App:**
   Visit `http://localhost:8000` in your browser.

---

## 3. Environment Variables Reference

| Variable | Default | Description |
| :--- | :--- | :--- |
| `APP_ENV` | `development` | Application environment (`development`, `testing`, `production`). |
| `DATABASE_URL` | `mysql+pymysql://...` | Database connection URL. |
| `HASH_SALT` | *required in prod* | Secret salt for device and IP hashing. |
| `DEMO_MODE` | `true` | When `true`, uses offline demo profiles without live Instagram calls. |
| `DATA_PROVIDER` | `instaloader` | Collection provider (`instaloader` or `demo`). |
| `GROQ_API_KEY` | `""` | Free-tier Groq API key (mocked fallback used if empty). |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Groq LLM model name. |
| `DAILY_SCANS_PER_DEVICE` | `10` | Daily scan cap per device ID. |
| `DAILY_SCANS_PER_IP` | `30` | Daily scan cap per hashed client IP. |
| `DAILY_REVIEWS_PER_DEVICE` | `3` | Daily profile review cap per device. |
| `DAILY_REVIEWS_PER_IP` | `10` | Daily profile review cap per hashed IP. |
| `MEDIA_PROXY_ENABLED` | `true` | Whether avatar and thumbnail proxy is enabled. |
| `PURGE_RETENTION_DAYS` | `30` | Number of days before stored collections auto-purge. |

---

## 4. Demo Profiles

When `DEMO_MODE=true` or when live scrapers are rate-limited, InstaVibe provides pre-packaged demo profiles:
- `@cozy_corner`: Wholesome coffee shop aesthetic (The Aesthetic Overthinker)
- `@fitness_freak`: Gym & motivation grind (The Main Character)
- `@tech_guru`: Developer life & desk setups (The Niche Nerd)
- `@wanderlust`: Travel reels & landscape photography (The Digital Nomad)

---

## 5. MySQL Backup and Restore

To take a complete backup of the database:
```bash
mysqldump -u instavibe_app -p instavibe > backup_instavibe_$(date +%Y%m%d).sql
```

To restore from a backup:
```bash
mysql -u instavibe_app -p instavibe < backup_instavibe_20261124.sql
```

---

## 6. Running Tests & Quality Checks

Run all unit, integration, and security tests:
```bash
# Run complete test suite (136 tests)
pytest backend/tests -v

# Run linter and formatting checks
ruff check .
ruff format --check .
```

---

## 7. License

MIT License. See [LICENSE](LICENSE) for details.
