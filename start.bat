@echo off
title StupidBot Studio — Smart Rebalancing Bot V2
echo =====================================================================
echo   StupidBot Studio — Smart Rebalancing Bot V2 (Open-Source)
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

echo [3/3] Launching StupidBot Studio V2 at http://127.0.0.1:8000 ...
echo       Press CTRL+C in this window to stop the server safely.
echo.
start "" "http://127.0.0.1:8000"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
