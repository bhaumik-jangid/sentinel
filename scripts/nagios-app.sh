#!/usr/bin/env bash
# usage: nagios-app.sh add <app>      (servers JSON from `terraform output -json servers` on stdin)
#        nagios-app.sh remove <app>
# No-op when sent-nagios is not running, so earlier phases keep working without it.
set -euo pipefail
action=$1 app=$2
root=$(cd "$(dirname "$0")/.." && pwd)
net="sent-$app-network"

if [ "$(docker inspect -f '{{.State.Running}}' sent-nagios 2>/dev/null || true)" != true ]; then
  exit 0
fi

case "$action" in
  add)
    docker network connect "$net" sent-nagios 2>/dev/null || true
    python3 "$root/scripts/gen-nagios.py" "$app"
    "$root/scripts/nagios-reload.sh" ;;
  remove)
    rm -f "$root/nagios/conf.d/$app.cfg"
    "$root/scripts/nagios-reload.sh"
    docker network disconnect "$net" sent-nagios 2>/dev/null || true ;;
  *) echo "usage: nagios-app.sh add|remove <app>" >&2; exit 2 ;;
esac
