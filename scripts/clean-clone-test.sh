#!/usr/bin/env bash
# Clones the repo as committed into a temp directory and runs every check there, to prove nothing depends on
# files that are not in git (keys, Terraform init, node_modules, generated configs are all rebuilt from scratch).
# Afterwards sent-nagios and sent-haproxy are removed (they would mount the temp directory); restart with scripts/start.sh.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
if [ -n "$(git -C "$root" status --porcelain)" ]; then
  echo "WARNING: uncommitted changes are not part of the clone. Commit first for a meaningful result." >&2
fi
dir=$(mktemp -d)
trap 'docker rm -f sent-nagios sent-haproxy >/dev/null 2>&1 || true; rm -rf "$dir"' EXIT
git clone -q "$root" "$dir/sentinel"
cd "$dir/sentinel"
./scripts/check-all.sh
