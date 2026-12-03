"""Questions about Docker state. Every call degrades to a safe default when Docker is unavailable."""
import json
import re
import subprocess


def _docker(*args):
    return subprocess.run(["docker", *args], capture_output=True, text=True, timeout=15)


def is_running(container):
    try:
        r = _docker("inspect", "-f", "{{.State.Running}}", container)
        return r.returncode == 0 and r.stdout.strip() == "true"
    except Exception:
        return False


def container_ips(app):
    """{container name: ip} for the containers on the app's network."""
    try:
        r = _docker("network", "inspect", f"sent-{app}-network", "-f", "{{json .Containers}}")
        if r.returncode != 0:
            return {}
        return {c["Name"]: re.sub(r"/.*", "", c["IPv4Address"]) for c in json.loads(r.stdout).values()}
    except Exception:
        return {}
