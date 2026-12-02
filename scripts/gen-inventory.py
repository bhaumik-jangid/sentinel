#!/usr/bin/env python3
"""Write the Ansible inventories for one app.

    terraform output -json servers | scripts/gen-inventory.py my-store [--env production]

Writes ansible/inventory/<app>.ini      (host side: 127.0.0.1 + published SSH port)
       ansible/inventory/<app>.net.ini  (Nagios side: container name + port 22)
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SSH_ARGS = "-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"


def render(app, env, hosts, key):
    group = app.replace("-", "_")
    return (
        f"[{group}]\n" + "\n".join(hosts) + "\n\n"
        f"[{group}:vars]\n"
        f"app_name={app}\napp_env={env}\nansible_user=ansible\n"
        f"ansible_ssh_private_key_file={key}\n"
        f"ansible_ssh_common_args='{SSH_ARGS}'\n"
    )


def write_inventories(app, servers, env="development", net_key="/keys/sent_ansible"):
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,20}", app):
        raise ValueError(f"bad app name: {app!r}")
    if not re.fullmatch(r"[a-z]+", env):
        raise ValueError(f"bad environment: {env!r}")
    inv = ROOT / "ansible" / "inventory"
    host = [f"{s['name']} ansible_host=127.0.0.1 ansible_port={s['ssh_port']}" for s in servers]
    net = [f"{s['name']} ansible_host={s['name']} ansible_port=22" for s in servers]
    (inv / f"{app}.ini").write_text(render(app, env, host, ROOT / ".keys" / "sent_ansible"))
    (inv / f"{app}.net.ini").write_text(render(app, env, net, net_key))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("app")
    p.add_argument("--env", default="development")
    p.add_argument("--net-key", default="/keys/sent_ansible")
    a = p.parse_args()
    write_inventories(a.app, json.load(sys.stdin), a.env, a.net_key)
