#!/usr/bin/env bash
# usage: haproxy-app.sh add <app> <port>   (servers JSON from `terraform output -json servers` on stdin)
#        haproxy-app.sh remove <app>
# No-op when sent-haproxy is not running.
set -euo pipefail
action=$1 app=$2
root=$(cd "$(dirname "$0")/.." && pwd)
net="sent-$app-network"

if [ "$(docker inspect -f '{{.State.Running}}' sent-haproxy 2>/dev/null || true)" != true ]; then
  exit 0
fi

case "$action" in
  add)
    docker network connect "$net" sent-haproxy 2>/dev/null || true
    python3 "$root/scripts/gen-haproxy.py" "$app" "$3"
    "$root/scripts/haproxy-reload.sh" ;;
  remove)
    rm -f "$root/haproxy/conf.d/$app.cfg"
    "$root/scripts/haproxy-reload.sh"
    docker network disconnect "$net" sent-haproxy 2>/dev/null || true ;;
  *) echo "usage: haproxy-app.sh add <app> <port> | remove <app>" >&2; exit 2 ;;
esac
