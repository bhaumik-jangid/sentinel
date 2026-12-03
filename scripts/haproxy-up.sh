#!/usr/bin/env bash
# Build and (re)start sent-haproxy, and attach it to every existing app network.
# App ports 8001-8020 and the stats page (http://127.0.0.1:8404/) are published on loopback only.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$root/haproxy/conf.d"

docker build -q -t sent-haproxy:latest "$root/docker/haproxy" >/dev/null
docker network inspect sent-infra-network >/dev/null 2>&1 || docker network create sent-infra-network >/dev/null
docker rm -f sent-haproxy >/dev/null 2>&1 || true

docker run -d --name sent-haproxy --network sent-infra-network \
  -p 127.0.0.1:8404:8404 -p 127.0.0.1:8001-8020:8001-8020 \
  -v "$root/haproxy/00-base.cfg:/etc/sent-haproxy/00-base.cfg:ro" \
  -v "$root/haproxy/conf.d:/etc/sent-haproxy/conf.d:ro" \
  sent-haproxy:latest haproxy -f /etc/sent-haproxy/00-base.cfg -f /etc/sent-haproxy/conf.d >/dev/null

for net in $(docker network ls --format '{{.Name}}' | grep -E '^sent-.+-network$' | grep -v '^sent-infra-network$' || true); do
  docker network connect "$net" sent-haproxy
done

sleep 2
if [ "$(docker inspect -f '{{.State.Running}}' sent-haproxy)" != true ]; then
  docker logs sent-haproxy 2>&1 | tail -20; echo "sent-haproxy exited" >&2; exit 1
fi
echo "sent-haproxy is up: stats at http://127.0.0.1:8404/"
