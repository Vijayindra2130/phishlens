#!/bin/bash
# Installs what PhishLens needs and starts it at http://localhost:8000
cd "$(dirname "$0")" || exit 1

works() { [ -x "$1" ] && "$1" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; }

for PY in /opt/anaconda3/envs/phishlens/bin/python "$CONDA_PREFIX/bin/python" .venv/bin/python "$(command -v python3)"; do
  works "$PY" && break
  PY=""
done
[ -n "$PY" ] || { echo "ERROR: Python 3.11 or newer was not found."; exit 1; }

echo "Using $PY"
"$PY" -m pip install -q -r requirements.txt || exit 1
echo "Open http://localhost:8000 (Ctrl+C to stop)"
exec "$PY" -m uvicorn app.main:app --reload
