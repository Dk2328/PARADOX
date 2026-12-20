@echo off
setlocal
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" (
  echo Run setup.cmd first to install Python dependencies.
  exit /b 1
)
if not exist "frontend\dist\index.html" (
  echo Run setup.cmd first to build the editor.
  exit /b 1
)
echo Open http://127.0.0.1:8000 in Chrome or Edge. Press Ctrl+C here to stop.
cd backend
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
