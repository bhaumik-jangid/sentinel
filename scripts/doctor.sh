#!/usr/bin/env bash
# Checks that this machine can run Sentinel. One line per requirement; exits 1 if any is missing.
bad=0
ok()   { printf '  ok    %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1"; bad=1; }
ver_ge() { [ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -n1)" = "$2" ]; }   # ver_ge <have> <need>
version() { sed -E 's/^[^0-9]*([0-9]+(\.[0-9]+)*).*/\1/'; }

echo "Tools"
for t in git curl python3 npm; do command -v "$t" >/dev/null && ok "$t" || fail "$t is not installed"; done
if docker info >/dev/null 2>&1; then ok "docker daemon reachable"; else fail "docker is not running, or your user is not in the docker group"; fi
if command -v terraform >/dev/null; then
  v=$(terraform version | sed -n 1p | version)
  ver_ge "$v" 1.4 && ok "terraform $v" || fail "terraform $v is older than 1.4"
else fail "terraform is not installed"; fi
command -v ansible-playbook >/dev/null && ok "$(ansible-playbook --version 2>/dev/null | sed -n 1p)" || fail "ansible is not installed (sudo apt install ansible)"
python3 -c 'import flask' 2>/dev/null && ok "python3 flask" || fail "flask is missing (sudo apt install python3-flask)"
if command -v node >/dev/null; then
  v=$(node -v | version)
  ver_ge "$v" 20.19 && ok "node $v" || fail "node $v is older than 20.19"
else fail "node is not installed (sudo apt install nodejs npm)"; fi

echo "Ports"
busy() { ss -ltn "( sport = :$1 )" 2>/dev/null | grep -q LISTEN; }
busy 5000 && fail "port 5000 is in use (is the API already running?)" || ok "port 5000 free"
if docker ps --format '{{.Names}}' 2>/dev/null | grep -qE '^sent-(nagios|haproxy)$'; then
  ok "ports 8080, 8404, 8001-8020 (held by Sentinel's own containers, which will be recreated)"
else
  clash=""
  for p in 8080 8404 $(seq 8001 8020); do busy "$p" && clash="$clash $p"; done
  [ -z "$clash" ] && ok "ports 8080, 8404, 8001-8020 free" || fail "ports in use by something else:$clash"
fi

[ $bad -eq 0 ] && echo "Ready." || echo "Fix the FAIL lines above first."
exit $bad
