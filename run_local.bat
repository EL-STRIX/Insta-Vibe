@echo off
title InstaVibe Launcher
cd /d "%~dp0"

echo ===================================================
echo               Starting InstaVibe
echo ===================================================

echo [1/2] Starting Background Worker Daemon...
start "InstaVibe Worker" cmd /k ".venv\Scripts\python.exe -m backend.app.worker.main"

echo [2/2] Starting Web Server (FastAPI)...
start "InstaVibe Web Server" cmd /k ".venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload"

timeout /t 2 /nobreak >nul
echo.
echo InstaVibe is ready! Opening http://localhost:8000 in your browser...
start http://localhost:8000/
