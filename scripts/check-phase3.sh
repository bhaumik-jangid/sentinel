#!/usr/bin/env bash
# Phase 3 exit check: deploy, serve, idempotent rerun, tags, service recovery. Cleans up after itself.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
app=check-c
command -v ansible-playbook >/dev/null || { echo "install ansible first"; exit 1; }

cleanup() {
  cd "$root/terraform"
  terraform workspace select "$app" >/dev/null 2>&1 || return 0
  terraform destroy -auto-approve -input=false -var app_name="$app" -var server_count=1 -var ssh_base_port=0 >/dev/null || true
  terraform workspace select default >/dev/null
  terraform workspace delete "$app" >/dev/null || true
  rm -f "$root"/ansible/inventory/"$app".*ini
}
trap cleanup EXIT

"$root/scripts/build-image.sh" >/dev/null
(cd "$root/terraform" && terraform init -input=false >/dev/null)

echo "--- deploy (2 servers)"
"$root/scripts/deploy.sh" "$app" 2 2030 development | tail -n 6

ips=$(cd "$root/terraform" && terraform output -json servers | python3 -c 'import json,sys; print(*[s["ip"] for s in json.load(sys.stdin)])')
echo "--- every server serves the app on port 80"
for ip in $ips; do curl -fsS "http://$ip/" | grep -E '<h1>|<p>|Server:'; done

cd "$root/ansible"
echo "--- rerun must change nothing"
out=$(ansible-playbook -i inventory/$app.ini site.yml -e '{"welcome_message":"Deployed by Sentinel"}')
echo "$out" | grep -E '^sent-' 
if echo "$out" | grep -qE 'changed=[1-9]'; then echo "FAIL: not idempotent"; exit 1; fi

echo "--- tags: deploy only"
ansible-playbook -i inventory/$app.ini site.yml --tags deploy -e '{"welcome_message":"Tagged run"}' | grep -E '^sent-'
curl -fsS "http://${ips%% *}/" | grep 'Tagged run'

echo "--- recovery: stop Nginx on web-01, recover.yml brings it back"
docker exec sent-$app-web-01 service nginx stop >/dev/null
curl -fsS --max-time 3 "http://${ips%% *}/" >/dev/null 2>&1 && { echo "FAIL: nginx still up"; exit 1; } || true
ansible-playbook -i inventory/$app.ini recover.yml -l sent-$app-web-01 | grep -E '^sent-'
curl -fsS "http://${ips%% *}/" >/dev/null && echo "recovered: OK"
