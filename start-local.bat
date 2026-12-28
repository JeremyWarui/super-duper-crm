@echo off
rem Starts Shabaha on this computer: updates the local database, then opens the
rem backend (port 8000), the frontend (port 5173) and the site in your browser.
set "DATABASE_URL="
cd /d "%~dp0backend"
if not exist .env (
  echo backend\.env is missing. See README.md to set it up.
  pause
  exit /b 1
)
rem Never touch an online database: stop unless DATABASE_URL is blank or on this computer.
findstr /R /B /C:"DATABASE_URL=..*" .env | findstr /V /I "localhost 127.0.0.1" >nul
if not errorlevel 1 (
  echo backend\.env points to an online database, so nothing was started.
  echo Blank DATABASE_URL in backend\.env to use the database on this computer.
  pause
  exit /b 1
)
start "Shabaha backend" cmd /k "uv run alembic upgrade head && uv run uvicorn backend.main:app --port 8000"
cd /d "%~dp0frontend"
if exist node_modules (
  start "Shabaha frontend" cmd /k "npm run dev"
) else (
  start "Shabaha frontend" cmd /k "npm install && npm run dev"
)
timeout /t 15 /nobreak >nul
start "" http://localhost:5173
