#!/usr/bin/env bash
# usage: scripts/deploy.sh <app> <server_count> <ssh_base_port> [environment [http_port]]
# Terraform -> inventory -> Ansible. Safe to rerun; rerunning with a new count scales the app.
set -euo pipefail
app=$1 count=$2 base=$3 env=${4:-development} port=${5:-}
root=$(cd "$(dirname "$0")/.." && pwd)
case "$app" in default|infra) echo "'$app' is a reserved name" >&2; exit 2 ;; esac

# Pause monitoring while the app changes, so containers coming and going are not treated as failures.
"$root/scripts/nagios-app.sh" remove "$app"

cd "$root/terraform"
[ -d .terraform ] || terraform init -input=false >/dev/null   # first deploy on a fresh clone
terraform workspace select -or-create "$app" >/dev/null
terraform apply -auto-approve -input=false -var app_name="$app" -var server_count="$count" -var ssh_base_port="$base"
servers=$(terraform output -json servers)
echo "$servers" | python3 "$root/scripts/gen-inventory.py" "$app" --env "$env"

cd "$root/ansible"
# JSON extra-vars: the key=value form cuts values at the first space.
extra=$(python3 -c 'import json,sys; print(json.dumps({"welcome_message": sys.argv[1]}))' "${WELCOME:-Deployed by Sentinel}")
ansible-playbook -i "inventory/$app.ini" site.yml -e "$extra"

# Start monitoring only once the servers are configured.
echo "$servers" | "$root/scripts/nagios-app.sh" add "$app"
# Put the app behind HAProxy (only when an HTTP port was given and sent-haproxy is running).
if [ -n "$port" ]; then
  echo "$servers" | "$root/scripts/haproxy-app.sh" add "$app" "$port"
fi
