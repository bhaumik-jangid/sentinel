#!/usr/bin/env bash
# Phase 6 automated check: dashboard tests, production build, backend tests.
# The end-to-end demo itself is done by hand in the browser: docs/demo.md
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
command -v npm >/dev/null || { echo "Install Node.js 20.19+ or 22+ first (sudo apt install nodejs npm)"; exit 1; }

cd "$root/frontend"
npm ci --no-audit --no-fund
npm test
npm run build

cd "$root/backend"
python3 -m unittest

echo "PASS (automated). Now run the demo in docs/demo.md"
