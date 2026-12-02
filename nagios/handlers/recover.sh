#!/bin/bash
# Nagios event handler for the "Nginx process" service.
# Args: $SERVICESTATE$ $SERVICESTATETYPE$ $HOSTNAME$ $_HOSTAPP$
# Acts only on HARD CRITICAL. Restarts Nginx with Ansible and records the incident.
state=$1 type=$2 server=$3 app=$4
[ "$state" = CRITICAL ] && [ "$type" = HARD ] || exit 0

# Values come from Nagios config, but they end up in file paths and JSON: refuse anything unexpected.
[[ $app =~ ^[a-z][a-z0-9-]{1,20}$ ]] && [[ $server =~ ^sent-$app-web-[0-9]{2}$ ]] || { echo "recover.sh: bad arguments" >&2; exit 1; }

umask 000
LOG_DIR=${SENT_LOG_DIR:-/var/log/sent}
ANSIBLE_DIR=${SENT_ANSIBLE_DIR:-/opt/sent/ansible}
export HOME=/tmp/sent-home ANSIBLE_HOME=/tmp/sent-ansible ANSIBLE_LOCAL_TEMP=/tmp/sent-ansible/tmp
mkdir -p "$HOME" "$LOG_DIR"

now() { date -u +%Y-%m-%dT%H:%M:%SZ; }

# One JSON line per event in recovery.jsonl; also POSTed to the API when SENT_API_URL is set and reachable.
emit() {
  echo "$1" >> "$LOG_DIR/recovery.jsonl"
  if [ -n "${SENT_API_URL:-}" ]; then
    curl -fsS --max-time 3 -X POST -H 'Content-Type: application/json' -d "$1" "$SENT_API_URL/api/incidents" >/dev/null 2>&1
  fi
  return 0
}

emit "{\"event\":\"detected\",\"app\":\"$app\",\"server\":\"$server\",\"at\":\"$(now)\",\"action\":\"restart nginx\",\"result\":\"pending\"}"

ansible_log="$LOG_DIR/recover-$server-$(date +%s).log"
cd "$ANSIBLE_DIR" || exit 1
if ansible-playbook -i "inventory/$app.net.ini" recover.yml -l "$server" > "$ansible_log" 2>&1; then
  result=recovered
else
  result=failed
fi

emit "{\"event\":\"finished\",\"app\":\"$app\",\"server\":\"$server\",\"at\":\"$(now)\",\"action\":\"restart nginx\",\"result\":\"$result\",\"log\":\"$(basename "$ansible_log")\"}"
[ "$result" = recovered ]
