"""Read live health from Nagios' JSON CGI (the UI port is published on loopback)."""
import json
import os
import re
import urllib.request
from datetime import datetime, timezone

URL = os.environ.get("SENT_NAGIOS_URL", "http://127.0.0.1:8080/nagios4/cgi-bin/statusjson.cgi")
UI_URL = URL.split("cgi-bin/")[0] if "cgi-bin/" in URL else URL.rsplit("/", 1)[0] + "/"  # e.g. http://127.0.0.1:8080/nagios4/
PENDING, OK, WARNING, UNKNOWN, CRITICAL = 1, 2, 4, 8, 16
NAMES = {PENDING: "PENDING", OK: "OK", WARNING: "WARNING", UNKNOWN: "UNKNOWN", CRITICAL: "CRITICAL"}


def app_services(app):
    """{host: {service: {...}}} for one app, or None when Nagios is unreachable or does not know the app."""
    url = f"{URL}?query=servicelist&details=true&hostgroup=sent-{app}"
    try:
        with urllib.request.urlopen(url, timeout=3) as r:
            return json.load(r)["data"]["servicelist"]
    except Exception:
        return None


def _percent(service):
    m = re.search(r"(\d+)%", (service or {}).get("plugin_output", ""))
    return int(m.group(1)) if m else None


def _when(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if ms else None


def _check(s):
    """What Nagios knows about one check: state, whether it is confirmed (HARD), retry counter, output, timing."""
    return {"state": NAMES.get(s.get("status"), "UNKNOWN"), "hard": s.get("state_type") == 1,
            "attempt": f"{s.get('current_attempt', 0)}/{s.get('max_attempts', 0)}", "output": s.get("plugin_output", ""),
            "last_check": _when(s.get("last_check")), "next_check": _when(s.get("next_check"))}


def summarize(services, recovering=False):
    """Turn one host's service dict into what the dashboard shows."""
    if services is None:
        return {"health": "unknown", "services": {}, "checks": {}, "metrics": {}}
    states = {name: NAMES.get(s.get("status"), "UNKNOWN") for name, s in services.items()}
    core = [services.get(n, {}).get("status") for n in ("Nginx process", "HTTP")]
    if CRITICAL in core:
        health = "recovering" if recovering else "unhealthy"
    elif PENDING in core or None in core:
        health = "pending"
    else:
        health = "healthy"
    metrics = {k: _percent(services.get(v)) for k, v in (("cpu", "CPU"), ("memory", "Memory"), ("disk", "Disk"))}
    return {"health": health, "services": states, "checks": {n: _check(s) for n, s in services.items()}, "metrics": metrics}
