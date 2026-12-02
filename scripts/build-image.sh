#!/usr/bin/env bash
# Builds sent-webserver. Creates the Ansible SSH key once; the private key stays in .keys/ (git-ignored).
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
key="$root/.keys/sent_ansible"

if [ ! -f "$key" ]; then
  mkdir -p "$root/.keys"
  ssh-keygen -q -t ed25519 -N "" -C sent-ansible -f "$key"
fi
cp "$key.pub" "$root/docker/webserver/authorized_keys"
docker build -t sent-webserver:latest "$root/docker/webserver"
