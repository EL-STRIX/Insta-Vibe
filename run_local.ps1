# InstaVibe Local Runner
Set-Location $PSScriptRoot

Write-Host "===================================================" -ForegroundColor Cyan
Write-Host "               Starting InstaVibe                 " -ForegroundColor Cyan
Write-Host "===================================================" -ForegroundColor Cyan

Write-Host "[1/2] Starting Background Worker Daemon..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "& { Write-Host '=== InstaVibe Worker Daemon ===' -ForegroundColor Yellow; .\.venv\Scripts\python.exe -m backend.app.worker.main }"

Write-Host "[2/2] Starting Web Server (FastAPI)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "& { Write-Host '=== InstaVibe Web Server ===' -ForegroundColor Green; .\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload }"

Start-Sleep -Seconds 2
Start-Process "http://localhost:8000/"
Write-Host "`nInstaVibe is running at http://localhost:8000/" -ForegroundColor Cyan
