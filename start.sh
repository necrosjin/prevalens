#!/usr/bin/env bash
# Starts Prevalens on macOS or Linux (run ./setup.sh first).
set -euo pipefail
cd "$(dirname "$0")/desktop"
if [ ! -f dist/index.html ] || [ ! -d node_modules/electron ]; then
  echo "Prevalens is not installed yet. Run ./setup.sh in this folder first."
  exit 1
fi
exec npx --no-install electron .
