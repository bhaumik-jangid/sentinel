#!/usr/bin/env bash
# Validate the HAProxy config, then reload it (master-worker mode: HUP). Does nothing if the config is invalid.
set -euo pipefail
if ! out=$(docker exec sent-haproxy haproxy -c -f /etc/sent-haproxy/00-base.cfg -f /etc/sent-haproxy/conf.d 2>&1); then
  echo "$out" | tail -n 20 >&2
  echo "HAProxy config is invalid; not reloading." >&2
  exit 1
fi
docker kill -s HUP sent-haproxy >/dev/null
