#!/usr/bin/env bash
# Phase 4 exit check (demo steps 3 and 4 from docs/requirements.md):
#   - Nagios registers the app's servers and all five services turn OK
#   - Nginx stopped on one server -> Nagios HARD CRITICAL -> Ansible restarts it -> incident "recovered"
#   - Nginx made unrecoverable on another -> incident "failed", service stays CRITICAL
# Takes about 5 minutes. Cleans up the app afterwards; sent-nagios stays up for you to look at.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
app=check-d
log="$root/logs/recovery.jsonl"
web1=sent-$app-web-01 web2=sent-$app-web-02

state() { "$root/scripts/nagios-state.sh" "$@"; }
state_is() { [ "$(state "$1" "$2")" = "$3" ]; }
new_events() { tail -n +"$((base + 1))" "$log" 2>/dev/null || true; }
finished() { new_events | grep -qE "\"event\":\"finished\",\"app\":\"$app\",\"server\":\"$1\",\"at\":\"[^\"]*\",\"action\":\"restart nginx\",\"result\":\"$2\""; }
diagnose() {
  echo "----- diagnostics -----"
  docker ps -a --filter name=sent- --format 'table {{.Names}}\t{{.Status}}'
  echo "--- docker logs sent-nagios (last 20)"; docker logs --tail 20 sent-nagios 2>&1 || true
  echo "--- nagios.log (last 15)"; docker exec sent-nagios tail -n 15 /var/log/nagios4/nagios.log 2>&1 || true
  echo "--- service states for $web1"
  for svc in "Nginx process" HTTP CPU Memory Disk; do printf '%s: ' "$svc"; state "$web1" "$svc" 2>&1 || true; done
  echo "--- plugin output for Nginx process"
  docker exec sent-nagios awk -F= '/^servicestatus/{p=0} $1~/service_description$/&&$2=="Nginx process"{p=1} p&&/plugin_output/{print}' /var/lib/nagios4/status.dat 2>&1 | head -4 || true
  echo "-----------------------"
}
wait_for() { # <description> <timeout seconds> <command...>
  local what=$1 t=$2 i; shift 2
  for ((i = 0; i < t; i += 5)); do
    if "$@" >/dev/null 2>&1; then echo "ok: $what"; return 0; fi
    sleep 5
  done
  echo "TIMEOUT: $what"; diagnose; return 1
}

trap '"$root/scripts/destroy.sh" "$app" >/dev/null 2>&1 || true' EXIT

"$root/scripts/build-image.sh" >/dev/null
(cd "$root/terraform" && terraform init -input=false >/dev/null)
"$root/scripts/nagios-up.sh"
sleep 5
[ "$(docker inspect -f '{{.State.Running}}' sent-nagios)" = true ] || { echo "sent-nagios exited:"; docker logs sent-nagios 2>&1 | tail -30; exit 1; }
base=0; [ -f "$log" ] && base=$(wc -l < "$log")

echo "--- deploy $app (2 servers); Nagios registers them after Ansible finishes"
"$root/scripts/deploy.sh" "$app" 2 2040 development >/dev/null

for h in $web1 $web2; do
  for svc in "Nginx process" HTTP CPU Memory Disk; do
    wait_for "$h / $svc is OK" 240 state_is "$h" "$svc" "OK HARD"
  done
done

echo "--- demo step 3: stop Nginx on web-02, expect automatic recovery"
docker exec "$web2" service nginx stop >/dev/null
wait_for "web-02 incident recovered" 300 finished "$web2" recovered
ip=$(docker inspect -f "{{(index .NetworkSettings.Networks \"sent-$app-network\").IPAddress}}" "$web2")
curl -fsS "http://$ip/" >/dev/null && echo "ok: web-02 serves again"
wait_for "web-02 Nginx back to OK HARD" 120 state_is "$web2" "Nginx process" "OK HARD"
if new_events | grep -q "\"server\":\"$web1\""; then echo "FAIL: web-01 had an incident"; exit 1; fi
echo "ok: web-01 untouched"

echo "--- demo step 4: make Nginx unrecoverable on web-01, expect a failed incident"
# Stop first: the init script exits early once the binary is not executable, so it could no longer stop Nginx.
docker exec "$web1" sh -c 'service nginx stop && chmod 000 /usr/sbin/nginx' >/dev/null
wait_for "web-01 incident failed" 300 finished "$web1" failed
state_is "$web1" "Nginx process" "CRITICAL HARD" && echo "ok: web-01 stays CRITICAL HARD"

echo "--- incidents recorded:"
new_events
echo "PASS"
