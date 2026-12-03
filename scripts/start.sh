#!/usr/bin/env bash
# One command to bring everything up: image, Nagios, HAProxy, dashboard build, then the API in the foreground.
# Dashboard and API: http://127.0.0.1:5000   (Ctrl-C stops the API; Nagios and HAProxy keep running)
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
"$root/scripts/doctor.sh"
"$root/scripts/build-image.sh" >/dev/null
"$root/scripts/nagios-up.sh"
"$root/scripts/haproxy-up.sh"
if [ ! -f "$root/frontend/dist/index.html" ]; then
  (cd "$root/frontend" && npm ci --no-audit --no-fund && npm run build)
fi
echo "Dashboard: http://127.0.0.1:5000"
exec python3 "$root/backend/app.py"
