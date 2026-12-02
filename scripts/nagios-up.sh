#!/usr/bin/env bash
# Build and (re)start sent-nagios, and attach it to every existing app network.
# UI: http://127.0.0.1:8080/nagios4/
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$root/logs" "$root/.keys" "$root/nagios/conf.d"

docker build -q -t sent-nagios:latest "$root/docker/nagios" >/dev/null
docker network inspect sent-infra-network >/dev/null 2>&1 || docker network create sent-infra-network >/dev/null
docker rm -f sent-nagios >/dev/null 2>&1 || true

docker run -d --name sent-nagios --network sent-infra-network \
  --add-host host.docker.internal:host-gateway \
  -e SENT_API_URL="${SENT_API_URL:-http://host.docker.internal:5000}" \
  -p 127.0.0.1:8080:80 \
  -v "$root/nagios/sent-base.cfg:/etc/nagios4/sent-base.cfg:ro" \
  -v "$root/nagios/conf.d:/etc/nagios4/sent.d:ro" \
  -v "$root/nagios/handlers:/opt/sent/handlers:ro" \
  -v "$root/ansible:/opt/sent/ansible:ro" \
  -v "$root/.keys:/keys-src:ro" \
  -v "$root/logs:/var/log/sent" \
  sent-nagios:latest >/dev/null

for net in $(docker network ls --format '{{.Name}}' | grep -E '^sent-.+-network$' | grep -v '^sent-infra-network$' || true); do
  docker network connect "$net" sent-nagios
done
echo "sent-nagios is up: http://127.0.0.1:8080/nagios4/"
