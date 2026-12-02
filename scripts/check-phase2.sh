#!/usr/bin/env bash
# Phase 2 exit check: two isolated apps, SSH works, scaling one leaves the other untouched. Cleans up after itself.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
key="$root/.keys/sent_ansible"
ssh_opts=(-i "$key" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=3)

apply() { # app count base
  terraform workspace select -or-create "$1" >/dev/null
  terraform apply -auto-approve -input=false -var app_name="$1" -var server_count="$2" -var ssh_base_port="$3" >/dev/null
}
destroy() {
  for a in check-a check-b; do
    terraform workspace select "$a" >/dev/null 2>&1 || continue
    terraform destroy -auto-approve -input=false -var app_name="$a" -var server_count=1 -var ssh_base_port=0 >/dev/null || true
    terraform workspace select default >/dev/null
    terraform workspace delete "$a" >/dev/null || true
  done
}

"$root/scripts/build-image.sh" >/dev/null
cd "$root/terraform"
terraform init -input=false >/dev/null
trap destroy EXIT

apply check-a 2 2010
apply check-b 1 2020
echo "--- sent- resources"
docker ps --filter name=sent- --format '{{.Names}}'
docker network ls --filter name=sent- --format '{{.Name}}'

echo "--- ssh as ansible, sudo works"
for p in 2011 2012 2021; do
  for i in 1 2 3 4 5; do ssh "${ssh_opts[@]}" -p "$p" ansible@127.0.0.1 'sudo whoami' 2>/dev/null && break; sleep 1; done
done

echo "--- scale check-a 2 -> 3, check-b must keep its container id"
before=$(docker inspect -f '{{.Id}}' sent-check-b-web-01)
apply check-a 3 2010
after=$(docker inspect -f '{{.Id}}' sent-check-b-web-01)
[ "$before" = "$after" ] && echo "isolated: OK" || { echo "FAIL: check-b was recreated"; exit 1; }
docker ps --filter name=sent-check-a --format '{{.Names}}'
