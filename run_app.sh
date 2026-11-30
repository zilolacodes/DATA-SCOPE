#!/usr/bin/env bash
# DATA-SCOPE launcher for Linux and macOS.
# Creates .venv on first run, installs requirements, then starts the app on port 8501.
set -euo pipefail
cd "$(dirname "$0")"

PORT="${PORT:-8501}"
URL="http://localhost:${PORT}"

if [ ! -x ".venv/bin/streamlit" ]; then
    PY="$(command -v python3.11 || command -v python3 || true)"
    if [ -z "$PY" ]; then
        echo "Python 3.11 or newer is required. Install it, then run this script again." >&2
        exit 1
    fi
    echo "First run: creating .venv and installing requirements (1-2 minutes)..."
    "$PY" -m venv .venv
    .venv/bin/python -m pip install --quiet --upgrade pip
    .venv/bin/python -m pip install --quiet -r requirements.txt
fi

if command -v lsof >/dev/null 2>&1 && lsof -ti tcp:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "Port ${PORT} is already in use: an older DATA-SCOPE may still be running."
    read -r -p "Stop it and start the latest code? [y/N] " answer
    if [[ "$answer" =~ ^[Yy]$ ]]; then
        lsof -ti tcp:"$PORT" -sTCP:LISTEN | xargs kill
        sleep 2
    else
        echo "Opening the running server: ${URL}"
        (command -v open >/dev/null && open "$URL") || (command -v xdg-open >/dev/null && xdg-open "$URL") || true
        exit 0
    fi
fi

echo "Starting DATA-SCOPE at ${URL} (Ctrl+C to stop). Files stay on this computer."
exec .venv/bin/streamlit run app.py --server.port "$PORT" --server.headless false
