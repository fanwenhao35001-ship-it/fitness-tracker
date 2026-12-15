@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe python -m venv .venv
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail
call npm ci --no-audit --no-fund
if errorlevel 1 goto fail
call npm run build
if errorlevel 1 goto fail
echo Open http://127.0.0.1:8765
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
exit /b
:fail
echo Setup failed. Check Python, Node.js and your network connection.
pause
exit /b 1
