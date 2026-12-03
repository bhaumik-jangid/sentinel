"""API tests. Terraform/Docker are replaced by stub scripts, so these run anywhere:  cd backend && python3 -m unittest -v"""
import json
import os
import stat
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

_tmp = tempfile.mkdtemp(prefix="sent-test-")
os.environ["SENT_ROOT"] = _tmp
os.environ["SENT_DB"] = str(Path(_tmp) / "test.db")
os.environ["SENT_DIST"] = str(Path(_tmp) / "dist")
os.environ["SENT_NAGIOS_URL"] = "http://127.0.0.1:9/none"  # nothing listens: Nagios "unreachable"

import app as appmod  # noqa: E402  (must come after the environment is set)
import db  # noqa: E402
import incidents  # noqa: E402
import infra  # noqa: E402
import jobs  # noqa: E402
import nagios  # noqa: E402

STUB = """#!/bin/bash
# stub for deploy.sh / destroy.sh: $1 is the app name
case "$1" in bad-*) echo "stub failure"; exit 1 ;; slow-*) sleep 2 ;; esac
echo "stub ok $@"
"""


def setUpModule():
    # Hermetic: whatever Docker is doing on this machine (e.g. a running sent-haproxy) must not matter.
    for name, value in (("is_running", False), ("container_ips", {})):
        patcher = mock.patch.object(infra, name, return_value=value)
        patcher.start()
        unittest.addModuleCleanup(patcher.stop)
    scripts = Path(_tmp) / "scripts"
    scripts.mkdir()
    for name in ("deploy.sh", "destroy.sh"):
        p = scripts / name
        p.write_text(STUB)
        p.chmod(p.stat().st_mode | stat.S_IEXEC)


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = appmod.create_app(background=False).test_client()

    def setUp(self):
        jobs.wait_idle()
        for table in ("servers", "applications", "deployments", "incidents"):
            db.execute(f"DELETE FROM {table}")

    def wait_status(self, name, want, timeout=10):
        end = time.time() + timeout
        while time.time() < end:
            r = self.client.get(f"/api/apps/{name}")
            if r.status_code == 404 and want is None:
                return
            if r.status_code == 200 and r.json["status"] == want:
                return r.json
            time.sleep(0.1)
        self.fail(f"{name} never reached {want!r}")

    def create(self, name, count=2, **extra):
        return self.client.post("/api/apps", json={"name": name, "server_count": count, **extra})

    def test_create_deploys_and_lists_servers(self):
        r = self.create("shop", 3, environment="production")
        self.assertEqual(r.status_code, 202)
        self.assertEqual(r.json["app"]["status"], "deploying")
        app = self.wait_status("shop", "running")
        self.assertEqual(app["http_port"], 8001)
        servers = self.client.get("/api/apps/shop/servers").json
        self.assertEqual([s["name"] for s in servers], ["sent-shop-web-01", "sent-shop-web-02", "sent-shop-web-03"])
        self.assertEqual([s["ssh_port"] for s in servers], [2011, 2012, 2013])
        self.assertTrue(all(s["health"] == "unknown" for s in servers))  # Nagios unreachable in tests
        with self.client.get(f"/api/deployments/{r.json['deployment_id']}/log") as log:
            self.assertIn("stub ok shop 3 2010 production 8001", log.get_data(as_text=True))

    def test_validation(self):
        bad = [{"name": "Shop", "server_count": 2}, {"name": "a", "server_count": 2}, {"name": "x" * 22, "server_count": 2},
               {"name": "default", "server_count": 2}, {"name": "infra", "server_count": 2}, {"name": "../x", "server_count": 2},
               {"name": "ok-app", "server_count": 0}, {"name": "ok-app", "server_count": 6},
               {"name": "ok-app", "server_count": "3"}, {"name": "ok-app", "server_count": True},
               {"name": "ok-app", "server_count": 2, "environment": "staging"}, {}]
        for body in bad:
            self.assertEqual(self.client.post("/api/apps", json=body).status_code, 400, body)
        self.assertEqual(self.client.get("/api/apps").json, [])

    def test_duplicate_is_409_and_unknown_is_404(self):
        self.assertEqual(self.create("dup").status_code, 202)
        self.assertEqual(self.create("dup").status_code, 409)
        self.assertEqual(self.client.get("/api/apps/nope").status_code, 404)
        self.assertEqual(self.client.delete("/api/apps/nope").status_code, 404)

    def test_ports_are_reused_after_delete(self):
        self.create("one"), self.wait_status("one", "running")
        self.create("two"), self.wait_status("two", "running")
        self.assertEqual(self.client.get("/api/apps/two").json["http_port"], 8002)
        self.assertEqual(self.client.delete("/api/apps/one").status_code, 202)
        self.wait_status("one", None)
        self.create("three"), self.wait_status("three", "running")
        self.assertEqual(self.client.get("/api/apps/three").json["http_port"], 8001)

    def test_scale_changes_server_rows_and_busy_apps_are_locked(self):
        self.create("grow", 2), self.wait_status("grow", "running")
        self.assertEqual(self.client.patch("/api/apps/grow", json={"server_count": 5}).status_code, 202)
        self.wait_status("grow", "running")
        self.assertEqual(len(self.client.get("/api/apps/grow/servers").json), 5)
        self.assertEqual(self.client.patch("/api/apps/grow", json={"server_count": 9}).status_code, 400)
        self.create("slow-app", 1)
        self.assertEqual(self.client.patch("/api/apps/slow-app", json={"server_count": 2}).status_code, 409)
        self.assertEqual(self.client.delete("/api/apps/slow-app").status_code, 409)
        self.wait_status("slow-app", "running")

    def test_failed_deploy_is_recorded_and_can_be_deleted(self):
        self.create("bad-app"), self.wait_status("bad-app", "failed")
        self.assertEqual(self.client.get("/api/apps/bad-app/servers").json, [])
        self.assertEqual(self.client.get("/api/deployments?app=bad-app").json[0]["status"], "failed")
        self.assertEqual(self.client.delete("/api/apps/bad-app").status_code, 202)  # stub fails deletes of bad-* too
        self.wait_status("bad-app", "failed")

    def test_delete_removes_app_but_keeps_history(self):
        self.create("gone"), self.wait_status("gone", "running")
        self.client.delete("/api/apps/gone"), self.wait_status("gone", None)
        history = self.client.get("/api/deployments?app=gone").json
        self.assertEqual([(d["action"], d["status"]) for d in history], [("delete", "succeeded"), ("create", "succeeded")])
        self.assertEqual(db.query("SELECT * FROM servers"), [])

    def test_incident_ingest_is_idempotent_and_overview_reports_active(self):
        self.create("web"), self.wait_status("web", "running")
        logs = Path(_tmp) / "logs"
        logs.mkdir(exist_ok=True)
        ev = lambda **kw: json.dumps({"app": "web", "action": "restart nginx", **kw}) + "\n"
        (logs / "recovery.jsonl").write_text(
            ev(event="detected", server="sent-web-web-01", at="2026-01-01T10:00:00Z", result="pending")
            + ev(event="finished", server="sent-web-web-01", at="2026-01-01T10:00:09Z", result="recovered",
                 log="a.log", detected_at="2026-01-01T10:00:00Z")
            + ev(event="detected", server="sent-web-web-02", at="2026-01-01T11:00:00Z", result="pending")
            + ev(event="finished", server="sent-web-web-02", at="2026-01-01T11:00:20Z", result="failed", log="b.log")  # old format
            + '{"event":"detected","app":"web","ser')  # half-written line is ignored
        offset = incidents.ingest(0)
        incidents.ingest(0)  # replay: must not duplicate
        self.assertGreater(offset, 0)
        got = self.client.get("/api/incidents?app=web").json
        self.assertEqual([(i["server_name"], i["result"]) for i in got],
                         [("sent-web-web-02", "failed"), ("sent-web-web-01", "recovered")])
        ov = self.client.get("/api/overview").json
        self.assertEqual((ov["applications"], ov["servers"]), (1, 2))
        self.assertEqual([i["server_name"] for i in ov["active_incidents"]], ["sent-web-web-02"])
        self.assertEqual([i["server_name"] for i in ov["recent_recoveries"]], ["sent-web-web-01"])
        # a later recovery clears the failed incident from "active"
        with open(logs / "recovery.jsonl", "a") as f:
            f.write("\n" + ev(event="detected", server="sent-web-web-02", at="2026-01-01T12:00:00Z", result="pending")
                    + ev(event="finished", server="sent-web-web-02", at="2026-01-01T12:00:05Z", result="recovered",
                         log="c.log", detected_at="2026-01-01T12:00:00Z"))
        incidents.ingest(offset)
        self.assertEqual(self.client.get("/api/overview").json["active_incidents"], [])


class ManualFixTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = appmod.create_app(background=False).test_client()

    def test_failed_incident_stops_being_active_once_the_server_is_healthy(self):
        jobs.wait_idle()
        for table in ("servers", "applications", "incidents"):
            db.execute(f"DELETE FROM {table}")
        db.execute("INSERT INTO applications (id, name, server_count, environment, status, created_at) VALUES (1, 'fixme', 1, 'development', 'running', 'x')")
        db.execute("INSERT INTO servers (app_id, name, ssh_port, config_status) VALUES (1, 'sent-fixme-web-01', 2011, 'configured')")
        db.execute("INSERT INTO incidents (app_name, server_name, detected_at, resolved_at, recovery_action, result) "
                   "VALUES ('fixme', 'sent-fixme-web-01', '2026-01-01T10:00:00Z', '2026-01-01T10:00:20Z', 'restart nginx', 'failed')")
        svc = lambda status: {"sent-fixme-web-01": {"Nginx process": {"status": status, "plugin_output": ""}, "HTTP": {"status": status, "plugin_output": ""}}}
        with mock.patch.object(nagios, "app_services", return_value=svc(nagios.CRITICAL)):
            self.assertEqual(len(self.client.get("/api/overview").json["active_incidents"]), 1)
        with mock.patch.object(nagios, "app_services", return_value=svc(nagios.OK)):
            ov = self.client.get("/api/overview").json
            self.assertEqual(ov["active_incidents"], [])
            self.assertEqual(self.client.get("/api/incidents").json[0]["result"], "failed")  # history is kept


class DashboardServingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = appmod.create_app(background=False).test_client()

    def test_explains_when_the_dashboard_is_not_built(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 404)
        self.assertIn("npm run build", r.json["error"])

    def test_serves_built_files_and_keeps_api_errors_json(self):
        dist = Path(_tmp) / "dist"
        (dist / "assets").mkdir(parents=True, exist_ok=True)
        (dist / "index.html").write_text("<html>sentinel</html>")
        (dist / "assets" / "app.js").write_text("console.log(1)")
        with self.client.get("/") as r:
            self.assertIn("sentinel", r.get_data(as_text=True))
        with self.client.get("/assets/app.js") as r:
            self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.get("/assets/missing.js").status_code, 404)
        self.assertEqual(self.client.get("/api/nothing").json, {"error": "not found"})


class HealthSummaryTest(unittest.TestCase):
    def svc(self, nginx=nagios.OK, http=nagios.OK):
        s = lambda status, out="": {"status": status, "plugin_output": out}
        return {"Nginx process": s(nginx), "HTTP": s(http), "CPU": s(nagios.OK, "OK - cpu 17% | cpu=17%;80;100"),
                "Memory": s(nagios.OK, "OK - mem 41% | x"), "Disk": s(nagios.WARNING, "WARNING - disk 91% | x")}

    def test_states(self):
        h = nagios.summarize(self.svc())
        self.assertEqual(h["health"], "healthy")
        self.assertEqual(h["metrics"], {"cpu": 17, "memory": 41, "disk": 91})
        self.assertEqual(h["services"]["Disk"], "WARNING")
        self.assertEqual(nagios.summarize(self.svc(nginx=nagios.CRITICAL))["health"], "unhealthy")
        self.assertEqual(nagios.summarize(self.svc(http=nagios.CRITICAL), recovering=True)["health"], "recovering")
        self.assertEqual(nagios.summarize(self.svc(nginx=nagios.PENDING))["health"], "pending")
        self.assertEqual(nagios.summarize(None)["health"], "unknown")
        self.assertEqual(nagios.summarize({})["health"], "pending")  # host known but no services yet


if __name__ == "__main__":
    unittest.main()
