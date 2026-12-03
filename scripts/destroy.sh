#!/usr/bin/env bash
# usage: scripts/destroy.sh <app>
# Unregister from Nagios first, so the removal is not mistaken for a failure, then tear down.
set -euo pipefail
app=$1
root=$(cd "$(dirname "$0")/.." && pwd)

"$root/scripts/nagios-app.sh" remove "$app"
"$root/scripts/haproxy-app.sh" remove "$app"
cd "$root/terraform"
if terraform workspace select "$app" >/dev/null 2>&1; then
  terraform destroy -auto-approve -input=false -var app_name="$app" -var server_count=1 -var ssh_base_port=0
  terraform workspace select default >/dev/null
  terraform workspace delete "$app" >/dev/null
fi
rm -f "$root"/ansible/inventory/"$app".ini "$root"/ansible/inventory/"$app".net.ini
