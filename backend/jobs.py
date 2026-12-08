"""Deploy, scale and delete run one at a time on a single worker thread.

Terraform keeps its "current workspace" in one shared directory, so two runs at once could pick the wrong state.
The scripts do the real work; this module only runs them, logs them and records the outcome.
"""
import os
import queue
import signal
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import db
import infra

ROOT = Path(os.environ.get("SENT_ROOT", Path(__file__).resolve().parent.parent))
LOG_DIR = ROOT / "logs" / "deployments"
_queue = queue.Queue()
JOB_TIMEOUT = int(os.environ.get("SENT_JOB_TIMEOUT", "600"))  # seconds; a normal deploy takes 1 to 2 minutes


def ssh_base(app_id):
    return 2000 + app_id * 10


def http_port(app_id):
    return 8000 + app_id


def submit(app_name, action):
    """Queue a create, scale or delete for an existing application row. Returns the deployment id."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    dep_id = db.execute(
        "INSERT INTO deployments (app_name, action, status, started_at) VALUES (?, ?, 'queued', ?)",
        (app_name, action, db.now()),
    )
    db.execute("UPDATE deployments SET log_path = ? WHERE id = ?", (f"logs/deployments/{dep_id}.log", dep_id))
    _queue.put((dep_id, app_name, action))
    return dep_id


def _run_script(cmd, log):
    """Run a script in its own process group; if it exceeds JOB_TIMEOUT, stop everything it started."""
    proc = subprocess.Popen(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                            start_new_session=True)
    try:
        return proc.wait(timeout=JOB_TIMEOUT) == 0
    except subprocess.TimeoutExpired:
        log.write(f"\nTIMED OUT after {JOB_TIMEOUT} s; stopping it\n")
        log.flush()
        for sig, grace in ((signal.SIGTERM, 30), (signal.SIGKILL, 5)):  # TERM lets Terraform release its state lock
            try:
                os.killpg(proc.pid, sig)
                proc.wait(timeout=grace)
                break
            except (subprocess.TimeoutExpired, ProcessLookupError):
                continue
        return False


def _verify(app_id, log):
    """Design step 7: an HTTP request through HAProxy must succeed."""
    if not infra.is_running("sent-haproxy"):
        log.write("verify: sent-haproxy is not running, skipped\n")
        return True
    url = f"http://127.0.0.1:{http_port(app_id)}/"
    for _ in range(15):
        try:
            with urllib.request.urlopen(url, timeout=3) as r:
                if r.status == 200:
                    log.write(f"verify: {url} answered 200\n")
                    return True
        except Exception:
            pass
        time.sleep(2)
    log.write(f"verify: nothing healthy answered on {url}\n")
    return False


def _finish(dep_id, app, action, ok):
    # The row may have been removed (or its id reused) while the script ran; never write onto someone else's app.
    if not db.one("SELECT 1 FROM applications WHERE id = ? AND name = ?", (app["id"], app["name"])):
        db.execute("UPDATE deployments SET status = ?, finished_at = ? WHERE id = ?",
                   ("succeeded" if ok else "failed", db.now(), dep_id))
        return
    writes = [("UPDATE deployments SET status = ?, finished_at = ? WHERE id = ?",
               ("succeeded" if ok else "failed", db.now(), dep_id))]
    if not ok:
        writes.append(("UPDATE applications SET status = 'failed' WHERE id = ?", (app["id"],)))
    elif action == "delete":
        writes.append(("DELETE FROM applications WHERE id = ?", (app["id"],)))  # servers cascade
    else:
        writes.append(("DELETE FROM servers WHERE app_id = ?", (app["id"],)))
        for n in range(1, app["server_count"] + 1):
            writes.append(("INSERT INTO servers (app_id, name, ssh_port, config_status) VALUES (?, ?, ?, 'configured')",
                           (app["id"], f"sent-{app['name']}-web-{n:02d}", ssh_base(app["id"]) + n)))
        writes.append(("UPDATE applications SET status = 'running' WHERE id = ?", (app["id"],)))
    db.transaction(writes)


def _run(job):
    dep_id, name, action = job
    app = db.one("SELECT * FROM applications WHERE name = ?", (name,))
    if app is None:
        db.execute("UPDATE deployments SET status = 'failed', finished_at = ? WHERE id = ?", (db.now(), dep_id))
        return
    db.execute("UPDATE deployments SET status = 'running' WHERE id = ?", (dep_id,))
    scripts = ROOT / "scripts"
    if action == "delete":
        cmd = [str(scripts / "destroy.sh"), name]
    else:
        cmd = [str(scripts / "deploy.sh"), name, str(app["server_count"]), str(ssh_base(app["id"])),
               app["environment"], str(http_port(app["id"]))]
    with open(ROOT / "logs" / "deployments" / f"{dep_id}.log", "w") as log:
        log.write("$ " + " ".join(cmd) + "\n")
        log.flush()
        try:
            ok = _run_script(cmd, log)
        except OSError as e:
            log.write(f"could not run script: {e}\n")
            ok = False
        if ok and action != "delete":
            ok = _verify(app["id"], log)
    _finish(dep_id, app, action, ok)


def _worker():
    while True:
        job = _queue.get()
        try:
            _run(job)
        except Exception as e:  # never let one bad job kill the worker
            db.execute("UPDATE deployments SET status = 'failed', finished_at = ? WHERE id = ?", (db.now(), job[0]))
            db.execute("UPDATE applications SET status = 'failed' WHERE name = ?", (job[1],))
            print(f"job {job} crashed: {e!r}", flush=True)
        finally:
            _queue.task_done()


def wait_idle():
    """Block until every queued job has finished (used by tests)."""
    _queue.join()


def start():
    """Work still queued or running when the previous process stopped will never finish: mark it failed."""
    db.execute("UPDATE deployments SET status = 'failed', finished_at = ? WHERE status IN ('queued', 'running')", (db.now(),))
    db.execute("UPDATE applications SET status = 'failed' WHERE status IN ('deploying', 'scaling', 'deleting')")
    threading.Thread(target=_worker, daemon=True).start()
