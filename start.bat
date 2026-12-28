@echo off
title StupidBot Studio v2.1.0 — Smart Rebalancing Bot
echo =====================================================================
echo   StupidBot Studio v2.1.0 — Smart Rebalancing Bot (Open-Source MIT)
echo   Powered by Stupid Bot Channel (@nutthawut10)
echo =====================================================================
echo.

where python >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python 3.10+ not found! Please install Python from https://www.python.org/
    pause
    exit /b 1
)

if not exist ".venv" (
    echo [1/3] Creating local Python virtual environment (.venv)...
    python -m venv .venv
)

call .venv\Scripts\activate.bat

echo [2/3] Installing/verifying required packages...
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt

echo [3/3] Launching StupidBot Studio v2.1.0 on http://127.0.0.1:8000 ...
echo       Browser will open automatically once /api/health is ready.
echo       Press CTRL+C in this window to stop the server safely.
echo.
python launcher.py
pause
