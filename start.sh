#!/usr/bin/env bash
set -euo pipefail

echo "====================================================================="
echo "  StupidBot Studio — Smart Rebalancing Bot V2 (Open-Source)"
echo "  Powered by Stupid Bot Channel (@nutthawut10)"
echo "====================================================================="

if ! command -v python3 >/dev/null 2>&1; then
  echo "[ERROR] python3 is required (Python 3.10+)."
  exit 1
fi

if [ ! -d ".venv" ]; then
  echo "[1/3] Creating virtual environment (.venv)..."
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

echo "[2/3] Installing dependencies..."
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt

echo "[3/3] Opening http://127.0.0.1:8000 ..."
if command -v open >/dev/null 2>&1; then
  (sleep 2 && open "http://127.0.0.1:8000") &
elif command -v xdg-open >/dev/null 2>&1; then
  (sleep 2 && xdg-open "http://127.0.0.1:8000") &
fi

exec python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
