@echo off
title AI Playground

echo.
echo  ✦  AI Playground — starting...
echo.

:: ── Install backend deps if missing ──────────────────────────────────────────
pip show fastapi >nul 2>&1 || (
  echo  Installing backend dependencies...
  pip install -r backend\requirements.txt
)

:: ── Start backend on port 8000 ────────────────────────────────────────────────
echo  Starting backend on http://localhost:8000 ...
start "AI Playground Backend" cmd /k "cd /d "%~dp0backend" && uvicorn main:app --reload --port 8000"

timeout /t 2 /nobreak >nul

:: ── Start frontend on port 5173 ───────────────────────────────────────────────
echo  Starting frontend on http://localhost:5173 ...
start "AI Playground Frontend" cmd /k "cd /d "%~dp0frontend" && python -m http.server 5173"

timeout /t 2 /nobreak >nul

:: ── Open browser ─────────────────────────────────────────────────────────────
echo  Opening browser...
start "" "http://localhost:5173"

echo.
echo  ✦  All done!
echo     Frontend : http://localhost:5173
echo     Backend  : http://localhost:8000
echo     API Docs : http://localhost:8000/docs
echo.
