#!/usr/bin/env python3
"""Write haproxy/conf.d/<app>.cfg from `terraform output -json servers` (stdin).

    terraform output -json servers | scripts/gen-haproxy.py my-store 8001

Each app gets its own listening port (8001 to 8020) and its own backend, so apps never share servers.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def render(app, port, servers):
    lines = [
        f"frontend sent-{app}-in",
        f"  bind *:{port}",
        f"  default_backend sent-{app}-web",
        "",
        f"backend sent-{app}-web",
        "  balance roundrobin",
        "  option httpchk GET /",
        "  default-server check inter 5s fall 2 rise 2 resolvers docker init-addr libc,none",
    ]
    lines += [f"  server {s['name']} {s['name']}:80" for s in servers]
    return "\n".join(lines) + "\n"


def write_config(app, port, servers):
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,20}", app):
        raise ValueError(f"bad app name: {app!r}")
    if not 8001 <= int(port) <= 8020:
        raise ValueError(f"port out of range: {port!r}")
    (ROOT / "haproxy" / "conf.d" / f"{app}.cfg").write_text(render(app, int(port), servers))


if __name__ == "__main__":
    write_config(sys.argv[1], sys.argv[2], json.load(sys.stdin))
