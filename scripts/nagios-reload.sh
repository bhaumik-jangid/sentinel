#!/usr/bin/env bash
# Validate the Nagios config, then reload it. Does nothing if the config is invalid.
set -euo pipefail
if ! out=$(docker exec sent-nagios /usr/sbin/nagios4 -v /etc/nagios4/nagios.cfg 2>&1); then
  echo "$out" | tail -n 20 >&2
  echo "Nagios config is invalid; not reloading." >&2
  exit 1
fi
docker kill -s HUP sent-nagios >/dev/null
