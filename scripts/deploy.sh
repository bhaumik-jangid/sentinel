#!/usr/bin/env bash
# usage: scripts/deploy.sh <app> <server_count> <ssh_base_port> [environment]
# Terraform -> inventory -> Ansible. Safe to rerun; rerunning with a new count scales the app.
set -euo pipefail
app=$1 count=$2 base=$3 env=${4:-development}
root=$(cd "$(dirname "$0")/.." && pwd)

cd "$root/terraform"
terraform workspace select -or-create "$app" >/dev/null
terraform apply -auto-approve -input=false -var app_name="$app" -var server_count="$count" -var ssh_base_port="$base"
terraform output -json servers | python3 "$root/scripts/gen-inventory.py" "$app" --env "$env"

cd "$root/ansible"
# JSON extra-vars: the key=value form cuts values at the first space.
extra=$(python3 -c 'import json,sys; print(json.dumps({"welcome_message": sys.argv[1]}))' "${WELCOME:-Deployed by Sentinel}")
ansible-playbook -i "inventory/$app.ini" site.yml -e "$extra"
