#!/usr/bin/env bash
# Installs or repairs Prevalens on macOS or Linux: the Python environment, the desktop app's packages and
# the built pages. Safe to run again; your data (in the user-data folder, see README.md) is never touched.
#
#   ./setup.sh
#
# Needs Python 3.12 or newer, Node.js 20 or newer (with npm), and git.
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  for c in python3.13 python3.12 python3; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 12))'; then PY="$c"; break; fi
  done
fi
if [ -z "$PY" ]; then echo "Python 3.12 or newer is needed (set PYTHON=/path/to/python3.12 to choose one)."; exit 1; fi
command -v npm >/dev/null 2>&1 || { echo "Node.js 20 or newer (with npm) is needed."; exit 1; }

echo "[1/3] Python environment ($PY)"
[ -x .venv/bin/python3 ] || "$PY" -m venv .venv
.venv/bin/python3 -m pip install --disable-pip-version-check -r requirements.txt

echo "[2/3] Desktop app packages"
(cd desktop && npm install --no-fund --no-audit)

echo "[3/3] Building the pages"
(cd desktop && npm run build)

cat <<'EOF'

Prevalens is ready.
  Start it:            ./start.sh
  Connect Claude:      .venv/bin/python3 register_mcp.py
  Daily backup (cron): 0 21 * * * cd /path/to/prevalens && .venv/bin/python3 backup_routine.py
EOF
