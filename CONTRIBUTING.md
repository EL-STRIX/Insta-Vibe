# Contributing to InstaVibe

Thanks for your interest in improving **InstaVibe**! This guide covers local setup, code standards, and verification steps required before opening a pull request.

---

## 1. Local Development Setup

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # Windows PowerShell
# source .venv/bin/activate         # macOS / Linux

# 2. Install dependencies
pip install -r backend/requirements.txt

# 3. Configure environment & database
cp .env.example .env
alembic -c alembic.ini upgrade head
```

Run both services in separate terminals during development:
- **API:** `.venv\Scripts\uvicorn.exe backend.app.main:app --host 127.0.0.1 --port 8000 --reload`
- **Worker:** `.venv\Scripts\python.exe -m backend.app.worker.main`

---

## 2. Engineering Rules

- **Respect Module Boundaries:**
  - Only [instaloader_provider.py](backend/app/providers/instaloader_provider.py) may import `instaloader`.
  - Keep numeric scoring deterministic in `backend/app/stats/`—never let the LLM invent scores or follower/post counts.
  - Keep AI prompt payloads within the configured character and token budgets (`config.py`).
- **Clean Up Frontend Resources:**
  - Every view or sheet that registers timers (`setTimeout`/`setInterval`) or global event listeners (`window`/`document`) must clean them up in `destroy()` / `onClose()`.
  - Keep all frontend modules valid ES syntax with zero build-step requirements.
- **Protect Secrets & Local Artifacts:**
  - Never commit `.env`, `instavibe.db`, `media_cache/`, `Docs/`, or `.agent/` metadata.

---

## 3. Required Checks Before Opening a PR

Run all three checks after your final edit and ensure they pass cleanly:

```powershell
# 1. Backend tests (must pass with 0 failures)
.venv\Scripts\pytest.exe backend/tests -q

# 2. Python lint & formatting
.venv\Scripts\ruff.exe check backend/app backend/tests
.venv\Scripts\ruff.exe format --check backend/app backend/tests

# 3. Frontend JS syntax validation
Get-ChildItem -Path "frontend\js" -Recurse -Filter "*.js" | ForEach-Object { node --check $_.FullName }
```

---

## 4. Pull Request Checklist

- [ ] Focused, well-scoped diff with clear commit messages
- [ ] New logic covered by unit or integration tests in `backend/tests/`
- [ ] `pytest`, `ruff check`, and `node --check` all pass after the last edit
- [ ] No sensitive data, API keys, or local cache files included
