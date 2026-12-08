"""Sentinel API and dashboard. Run:  python3 backend/app.py   (127.0.0.1:5000, no authentication).
The dashboard is served from frontend/dist after `npm run build`."""
import os
import re
import sqlite3
from collections import Counter
from pathlib import Path

from flask import Flask, jsonify, request, send_file, send_from_directory

import db
import incidents
import infra
import jobs
import nagios

NAME_RE = re.compile(r"[a-z][a-z0-9-]{1,20}")
RESERVED = {"default", "infra"}  # "default" is Terraform's own workspace, "infra" is sent-infra-network
ENVIRONMENTS = ("development", "production")
MAX_APPS = 20  # ports 8001-8020
BUSY = ("deploying", "scaling", "deleting")
DIST = Path(os.environ.get("SENT_DIST", Path(__file__).resolve().parent.parent / "frontend" / "dist"))


def _valid_count(v):
    return isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 5


def _app_json(a):
    return {"name": a["name"], "server_count": a["server_count"], "environment": a["environment"],
            "status": a["status"], "http_port": jobs.http_port(a["id"]), "created_at": a["created_at"],
            "last_deployment": db.one("SELECT id, action, status, started_at, finished_at FROM deployments "
                                      "WHERE app_name = ? ORDER BY id DESC LIMIT 1", (a["name"],))}


def _pending_servers(app_name):
    rows = db.query("SELECT server_name FROM incidents WHERE app_name = ? AND result = 'pending'", (app_name,))
    return {r["server_name"] for r in rows}


def _server_views(a):
    services = nagios.app_services(a["name"])
    pending = _pending_servers(a["name"])
    ips = infra.container_ips(a["name"])
    out = []
    for s in db.query("SELECT name, ssh_port, config_status FROM servers WHERE app_id = ? ORDER BY name", (a["id"],)):
        live = nagios.summarize(None if services is None else services.get(s["name"]), s["name"] in pending)
        out.append({**s, "ip": ips.get(s["name"]), **live})
    return out


def create_app(background=True):
    app = Flask(__name__)
    db.init()
    jobs.start()
    if background:
        incidents.start()

    def err(message, code):
        return jsonify(error=message), code

    def find(name):
        return db.one("SELECT * FROM applications WHERE name = ?", (name,))

    @app.errorhandler(404)
    def not_found(_):
        return err("not found", 404)

    @app.errorhandler(405)
    def bad_method(_):
        return err("method not allowed", 405)

    @app.get("/")
    def index():
        if not (DIST / "index.html").exists():
            return err("dashboard not built: cd frontend && npm install && npm run build", 404)
        return send_from_directory(DIST, "index.html")

    @app.get("/assets/<path:filename>")
    def assets(filename):
        return send_from_directory(DIST / "assets", filename)

    @app.get("/api/apps")
    def list_apps():
        return jsonify([_app_json(a) for a in db.query("SELECT * FROM applications ORDER BY name")])

    @app.post("/api/apps")
    def create():
        data = request.get_json(silent=True) or {}
        name, count, env = data.get("name"), data.get("server_count"), data.get("environment", "development")
        if not isinstance(name, str) or not NAME_RE.fullmatch(name):
            return err("name must be 2-21 characters: lowercase letters, digits, hyphens, starting with a letter", 400)
        if name in RESERVED:
            return err(f"'{name}' is reserved", 400)
        if not _valid_count(count):
            return err("server_count must be an integer from 1 to 5", 400)
        if env not in ENVIRONMENTS:
            return err("environment must be development or production", 400)
        if find(name):
            return err("application already exists", 409)
        used = {r["id"] for r in db.query("SELECT id FROM applications")}
        free = [i for i in range(1, MAX_APPS + 1) if i not in used]
        if not free:
            return err(f"limit of {MAX_APPS} applications reached", 409)
        try:
            db.execute("INSERT INTO applications (id, name, server_count, environment, status, created_at) "
                       "VALUES (?, ?, ?, ?, 'deploying', ?)", (free[0], name, count, env, db.now()))
        except sqlite3.IntegrityError:
            return err("application already exists", 409)
        dep = jobs.submit(name, "create")
        return jsonify(deployment_id=dep, app=_app_json(find(name))), 202

    @app.get("/api/apps/<name>")
    def detail(name):
        a = find(name)
        return jsonify(_app_json(a)) if a else err("not found", 404)

    @app.patch("/api/apps/<name>")
    def scale(name):
        a = find(name)
        if not a:
            return err("not found", 404)
        if a["status"] in BUSY:
            return err(f"application is {a['status']}; wait for it to finish", 409)
        count = (request.get_json(silent=True) or {}).get("server_count")
        if not _valid_count(count):
            return err("server_count must be an integer from 1 to 5", 400)
        db.execute("UPDATE applications SET server_count = ?, status = 'scaling' WHERE id = ?", (count, a["id"]))
        dep = jobs.submit(name, "scale")
        return jsonify(deployment_id=dep, app=_app_json(find(name))), 202

    @app.delete("/api/apps/<name>")
    def delete(name):
        a = find(name)
        if not a:
            return err("not found", 404)
        if a["status"] in BUSY:
            return err(f"application is {a['status']}; wait for it to finish", 409)
        db.execute("UPDATE applications SET status = 'deleting' WHERE id = ?", (a["id"],))
        dep = jobs.submit(name, "delete")
        return jsonify(deployment_id=dep, app=_app_json(find(name))), 202

    @app.post("/api/apps/<name>/redeploy")
    def redeploy(name):
        """Re-run the idempotent deploy for the application: puts every server back to the configured state."""
        a = find(name)
        if not a:
            return err("not found", 404)
        if a["status"] in BUSY:
            return err(f"application is {a['status']}; wait for it to finish", 409)
        db.execute("UPDATE applications SET status = 'scaling' WHERE id = ?", (a["id"],))
        dep = jobs.submit(name, "scale")
        return jsonify(deployment_id=dep, app=_app_json(find(name))), 202

    @app.post("/api/apps/<name>/probe")
    def probe(name):
        """Send separate requests through the application's HAProxy port and report which server answered each."""
        a = find(name)
        if not a:
            return err("not found", 404)
        if a["status"] != "running":
            return err("application is not running", 409)
        n = (request.get_json(silent=True) or {}).get("requests", 12)
        if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 50:
            return err("requests must be an integer from 1 to 50", 400)
        counts = Counter(h for h in infra.probe(jobs.http_port(a["id"]), n) if h)
        expected = [s["name"] for s in db.query("SELECT name FROM servers WHERE app_id = ? ORDER BY name", (a["id"],))]
        answered = sum(counts.values())
        return jsonify(requests=n, answered=answered, failed=n - answered, by_server=dict(counts),
                       expected=expected, silent=[e for e in expected if e not in counts])

    @app.get("/api/config")
    def config():
        return jsonify(nagios_ui=nagios.UI_URL, haproxy_stats="http://127.0.0.1:8404/")

    @app.get("/api/apps/<name>/servers")
    def servers(name):
        a = find(name)
        return jsonify(_server_views(a)) if a else err("not found", 404)

    @app.get("/api/incidents")
    def list_incidents():
        app_name = request.args.get("app")
        where, args = ("WHERE app_name = ?", (app_name,)) if app_name else ("", ())
        return jsonify(db.query(f"SELECT * FROM incidents {where} ORDER BY detected_at DESC, id DESC LIMIT 100", args))

    @app.get("/api/deployments")
    def list_deployments():
        app_name = request.args.get("app")
        where, args = ("WHERE app_name = ?", (app_name,)) if app_name else ("", ())
        return jsonify(db.query(f"SELECT * FROM deployments {where} ORDER BY id DESC LIMIT 100", args))

    @app.get("/api/deployments/<int:dep_id>/log")
    def deployment_log(dep_id):
        path = jobs.LOG_DIR / f"{dep_id}.log"
        return send_file(path, mimetype="text/plain") if path.exists() else err("not found", 404)

    @app.get("/api/overview")
    def overview():
        apps = db.query("SELECT * FROM applications")
        health = {"healthy": 0, "unhealthy": 0, "recovering": 0, "pending": 0, "unknown": 0}
        server_health = {}
        for a in apps:
            if a["status"] != "running":
                continue
            for s in _server_views(a):
                health[s["health"]] += 1
                server_health[s["name"]] = s["health"]
        candidates = db.query(
            "SELECT * FROM incidents i WHERE app_name IN (SELECT name FROM applications) AND "
            "(result = 'pending' OR (result = 'failed' AND NOT EXISTS (SELECT 1 FROM incidents j "
            "WHERE j.server_name = i.server_name AND j.detected_at > i.detected_at AND j.result = 'recovered'))) "
            "ORDER BY detected_at DESC")
        # A failed incident stays active only while its server is not healthy (it may have been fixed by hand).
        active = [i for i in candidates if i["result"] == "pending" or server_health.get(i["server_name"]) != "healthy"]
        recent = db.query("SELECT * FROM incidents WHERE result = 'recovered' ORDER BY resolved_at DESC LIMIT 5")
        return jsonify(applications=len(apps),
                       servers=db.one("SELECT COUNT(*) AS n FROM servers")["n"],
                       health=health, active_incidents=active, recent_recoveries=recent)

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
