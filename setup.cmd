@echo off
setlocal
cd /d "%~dp0"
where.exe uv >nul 2>&1
if errorlevel 1 (
  echo Install uv or follow the manual setup instructions in README.md.
  exit /b 1
)
where.exe npm.cmd >nul 2>&1
if errorlevel 1 (
  echo Install Node.js 22.12 or newer including npm.
  exit /b 1
)
cd backend
if not exist ".venv\Scripts\python.exe" (
  uv venv --python 3.14
  if errorlevel 1 exit /b 1
)
uv pip install --python ".venv\Scripts\python.exe" -r requirements.txt
if errorlevel 1 exit /b 1
cd ..\frontend
call npm.cmd ci --no-audit --no-fund
if errorlevel 1 exit /b 1
call npm.cmd run build
if errorlevel 1 exit /b 1
echo PARADOX is ready. Run start.cmd from the project folder.
