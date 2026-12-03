#!/usr/bin/env bash
# Runs every phase check and prints a summary (also saved to logs/check-report.txt).
#   scripts/check-all.sh          all checks, about 25 minutes, needs Docker, Terraform and Ansible
#   scripts/check-all.sh --quick  only the automated tests that need none of those (dashboard + backend)
# SENT_CHECKS="a b" replaces the list of checks (used to test this script).
set -uo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
if [ "${1:-}" = "--quick" ]; then
  default="scripts/check-phase6.sh"
else
  default="scripts/check-phase2.sh scripts/check-phase3.sh scripts/check-phase4.sh scripts/check-phase5.py scripts/check-phase6.sh"
  [ -z "${SENT_CHECKS:-}" ] && { "$root/scripts/doctor.sh" || exit 1; }
fi

mkdir -p "$root/logs"
rows=() overall=0
for c in ${SENT_CHECKS:-$default}; do
  echo "=================== $c"
  [[ $c = /* ]] && cmd=$c || cmd=./$c
  start=$(date +%s)
  if (cd "$root" && "$cmd"); then status=PASS; else status=FAIL; overall=1; fi
  rows+=("$(printf '%-30s %-5s %5ss' "$c" "$status" "$(( $(date +%s) - start ))")")
done

{
  echo "Sentinel checks, $(date -u +%Y-%m-%dT%H:%M:%SZ), commit $(git -C "$root" rev-parse --short HEAD 2>/dev/null || echo unknown)"
  printf '%s\n' "${rows[@]}"
  [ $overall -eq 0 ] && echo "ALL PASSED" || echo "SOME FAILED"
} | tee "$root/logs/check-report.txt"
exit $overall
