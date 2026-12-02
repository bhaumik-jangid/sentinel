#!/usr/bin/env bash
# usage: nagios-state.sh <host> <service>
# Prints "<OK|WARNING|CRITICAL|UNKNOWN> <HARD|SOFT>", "PENDING" before the first check, or "NOT FOUND".
set -euo pipefail
docker exec sent-nagios awk -F= -v h="$1" -v s="$2" '
  /^servicestatus/ { hn = ""; sd = ""; cs = ""; st = ""; hb = "" }
  $1 ~ /host_name$/           { hn = $2 }
  $1 ~ /service_description$/ { sd = $2 }
  $1 ~ /current_state$/       { cs = $2 }
  $1 ~ /state_type$/          { st = $2 }
  $1 ~ /has_been_checked$/    { hb = $2 }
  /^[ \t]*}/ && hn == h && sd == s {
    found = 1
    if (hb == 0) { print "PENDING"; exit }
    split("OK WARNING CRITICAL UNKNOWN", n, " ")
    print n[cs + 1], (st == 1 ? "HARD" : "SOFT"); exit
  }
  END { if (!found) print "NOT FOUND" }' /var/lib/nagios4/status.dat
