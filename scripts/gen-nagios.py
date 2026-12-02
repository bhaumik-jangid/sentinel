#!/usr/bin/env python3
"""Write nagios/conf.d/<app>.cfg from `terraform output -json servers` (stdin).

    terraform output -json servers | scripts/gen-nagios.py my-store
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# (description, check_command, check_interval in minutes or None for the template default, event handler)
SERVICES = [
    ("Nginx process", "sent_probe!proc nginx", 0.5, "sent_recover_nginx"),
    ("HTTP", "sent_check_http", 0.5, None),
    ("CPU", "sent_probe!cpu 80 100", None, None),
    ("Memory", "sent_probe!mem 90 95", None, None),
    ("Disk", "sent_probe!disk 90 95", None, None),
]


def render(app, servers):
    out = [f"define hostgroup {{\n  hostgroup_name sent-{app}\n  alias          {app} web servers\n}}\n"]
    for s in servers:
        name = s["name"]
        out.append(
            f"define host {{\n  use        sent-host\n  host_name  {name}\n  alias      {name}\n"
            f"  address    {name}\n  hostgroups sent-{app}\n  _APP       {app}\n}}\n"
        )
        for desc, cmd, interval, handler in SERVICES:
            lines = ["  use                 sent-service", f"  host_name           {name}",
                     f"  service_description {desc}", f"  check_command       {cmd}"]
            if interval is not None:
                lines.append(f"  check_interval      {interval}")
            if handler:
                lines.append(f"  event_handler       {handler}")
            out.append("define service {\n" + "\n".join(lines) + "\n}\n")
    return "\n".join(out)


def write_config(app, servers):
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,20}", app):
        raise ValueError(f"bad app name: {app!r}")
    (ROOT / "nagios" / "conf.d" / f"{app}.cfg").write_text(render(app, servers))


if __name__ == "__main__":
    write_config(sys.argv[1], json.load(sys.stdin))
