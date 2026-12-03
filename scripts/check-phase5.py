#!/usr/bin/env python3
"""Phase 5 exit check, driven through the Flask API (demo steps 2, 5 and 6 from docs/requirements.md):

  2. each app answers through its own HAProxy port, spread across all its servers
  5. scaling one app leaves the other app's containers untouched
  6. deleting an app removes its containers, network, Nagios and HAProxy entries

Takes about 8 minutes. Uses a temporary database; removes everything it created.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "http://127.0.0.1:5000"


def sh(*cmd, check=True):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} failed:\n{r.stdout}{r.stderr}")
    return r.stdout.strip()


def api(method, path, body=None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def wait(what, fn, timeout, interval=3):
    end = time.time() + timeout
    while time.time() < end:
        try:
            got = fn()
            if got:
                print(f"ok: {what}")
                return got
        except Exception:
            pass
        time.sleep(interval)
    raise TimeoutError(what)


def served_by(port, n):
    """X-Sent-Server header values seen in n separate requests through HAProxy."""
    seen = set()
    for _ in range(n):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/", headers={"Connection": "close"}, ), timeout=3) as r:
                seen.add(r.headers.get("X-Sent-Server"))
        except Exception:
            pass
    return seen


def create(name, count):
    code, body = api("POST", "/api/apps", {"name": name, "server_count": count, "environment": "development"})
    assert code == 202, (code, body)
    return body["app"]["http_port"]


def app_status(name, want_count=None):
    code, a = api("GET", f"/api/apps/{name}")
    return code == 200 and a["status"] == "running" and (want_count is None or a["server_count"] == want_count)


def container_id(name):
    return sh("docker", "inspect", "-f", "{{.Id}}", name)


def leftovers(app):
    names = sh("docker", "ps", "-a", "--filter", f"name=sent-{app}-", "--format", "{{.Names}}")
    nets = sh("docker", "network", "ls", "--filter", f"name=sent-{app}-network", "--format", "{{.Name}}")
    return names + nets


def diagnose(flask_log):
    print("\n----- diagnostics -----")
    try:
        for d in api("GET", "/api/deployments")[1]:
            if d["status"] == "failed":
                print(f"--- failed deployment {d['id']} ({d['app_name']} {d['action']}) log tail:")
                print("\n".join((ROOT / d["log_path"]).read_text().splitlines()[-25:]))
    except Exception as e:
        print("could not read deployments:", e)
    print("--- flask log tail:")
    print("\n".join(Path(flask_log).read_text().splitlines()[-15:]))
    print("-----------------------")


def main():
    sh("python3", "-c", "import flask")  # fails with a clear import error if Flask is missing
    if leftovers("check-e") or leftovers("check-f"):
        sys.exit("leftover check-e / check-f resources found; run scripts/destroy.sh check-e and check-f first")

    print("--- build images, start Nagios and HAProxy")
    sh("scripts/build-image.sh")
    sh("terraform", "-chdir=terraform", "init", "-input=false")
    print(sh("scripts/nagios-up.sh"))
    print(sh("scripts/haproxy-up.sh"))

    tmp = tempfile.mkdtemp(prefix="sent-check5-")
    flask_log = f"{tmp}/flask.log"
    flask = subprocess.Popen([sys.executable, "backend/app.py"], cwd=ROOT, stdout=open(flask_log, "w"), stderr=subprocess.STDOUT,
                             env={**os.environ, "SENT_DB": f"{tmp}/check.db"})
    ok = False
    try:
        wait("API is up", lambda: api("GET", "/api/apps")[0] == 200, 30, 1)

        print("--- deploy check-e (3 servers) through the API")
        port_e = create("check-e", 3)
        wait("check-e running", lambda: app_status("check-e"), 420)

        print("--- demo step 2: traffic is spread across all servers")
        seen = wait("3 different servers answer via HAProxy", lambda: (s := served_by(port_e, 9)) if len(served_by(port_e, 9)) == 3 else None, 90)
        print("   ", sorted(seen))
        servers = api("GET", "/api/apps/check-e/servers")[1]
        assert len(servers) == 3 and all(s["ip"] for s in servers), servers
        wait("Nagios reports all 3 healthy", lambda: all(s["health"] == "healthy" for s in api("GET", "/api/apps/check-e/servers")[1]), 240)
        m = api("GET", "/api/apps/check-e/servers")[1][0]["metrics"]
        print("    metrics:", m)

        print("--- deploy check-f (2 servers)")
        port_f = create("check-f", 2)
        wait("check-f running", lambda: app_status("check-f"), 420)
        wait("2 servers answer for check-f", lambda: len(served_by(port_f, 6)) == 2, 90)
        f_before = container_id("sent-check-f-web-01")

        print("--- demo step 5: scale check-e 3 -> 5")
        code, _ = api("PATCH", "/api/apps/check-e", {"server_count": 5})
        assert code == 202
        wait("check-e running with 5", lambda: app_status("check-e", 5), 420)
        wait("5 servers answer via HAProxy", lambda: len(served_by(port_e, 15)) == 5, 90)
        assert container_id("sent-check-f-web-01") == f_before, "check-f was recreated while scaling check-e"
        print("ok: check-f containers untouched")
        assert len(served_by(port_f, 4)) == 2, "check-f stopped serving"

        print("--- demo step 6: delete check-f")
        code, _ = api("DELETE", "/api/apps/check-f")
        assert code == 202
        wait("check-f gone from the API", lambda: api("GET", "/api/apps/check-f")[0] == 404, 300)
        assert leftovers("check-f") == "", leftovers("check-f")
        for path in ("nagios/conf.d/check-f.cfg", "haproxy/conf.d/check-f.cfg", "ansible/inventory/check-f.ini"):
            assert not (ROOT / path).exists(), path
        print("ok: containers, network, Nagios, HAProxy and inventory entries removed")
        assert len(served_by(port_e, 15)) == 5, "check-e affected by deleting check-f"
        print("ok: check-e unaffected")

        ov = api("GET", "/api/overview")[1]
        assert (ov["applications"], ov["servers"]) == (1, 5), ov
        print("ok: overview", {k: ov[k] for k in ("applications", "servers", "health")})
        ok = True
    except BaseException:
        diagnose(flask_log)
        raise
    finally:
        print("--- cleanup")
        for name in ("check-f", "check-e"):
            try:
                api("DELETE", f"/api/apps/{name}")
                wait(f"{name} removed", lambda n=name: api("GET", f"/api/apps/{n}")[0] == 404, 300)
            except Exception:
                subprocess.run(["scripts/destroy.sh", name], cwd=ROOT, capture_output=True)
        flask.terminate()
    if ok:
        print("PASS")


if __name__ == "__main__":
    main()
