"""Questions about Docker state. Every call degrades to a safe default when Docker is unavailable."""
import json
import re
import subprocess
import urllib.request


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


def probe(port, n):
    """Send n separate requests to an application's HAProxy port. Returns each answer's X-Sent-Server (None on failure)."""
    answers = []
    for _ in range(n):
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{port}/", headers={"Connection": "close"})
            with urllib.request.urlopen(req, timeout=3) as r:
                answers.append(r.headers.get("X-Sent-Server"))
        except Exception:
            answers.append(None)
    return answers
