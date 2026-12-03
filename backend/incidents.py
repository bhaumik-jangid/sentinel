"""Ingest the recovery handler's events (logs/recovery.jsonl) into the incidents table.

Reading a file instead of exposing an HTTP endpoint to the Nagios container keeps the API on loopback.
Ingesting is idempotent, so replaying the whole file after a restart is safe.
"""
import json
import threading
import time

import db
import jobs


def _handle(event):
    if event.get("event") == "detected":
        db.execute(
            "INSERT OR IGNORE INTO incidents (app_name, server_name, detected_at, recovery_action, result) "
            "VALUES (?, ?, ?, ?, 'pending')",
            (event["app"], event["server"], event["at"], event.get("action")),
        )
    elif event.get("event") == "finished":
        detected = event.get("detected_at")
        if detected:
            sql, args = "WHERE server_name = ? AND detected_at = ?", (event["server"], detected)
        else:  # older log lines: assume the newest pending incident for that server
            sql = ("WHERE id = (SELECT id FROM incidents WHERE server_name = ? AND result = 'pending' "
                   "ORDER BY detected_at DESC LIMIT 1)")
            args = (event["server"],)
        db.execute(
            f"UPDATE incidents SET result = ?, resolved_at = ?, log = ? {sql}",
            (event["result"], event["at"], event.get("log"), *args),
        )


def ingest(offset=0):
    """Process complete lines after `offset`; returns the new offset."""
    path = jobs.ROOT / "logs" / "recovery.jsonl"
    if not path.exists():
        return offset
    with open(path, "rb") as f:
        f.seek(offset)
        data = f.read()
    end = data.rfind(b"\n") + 1  # ignore a half-written last line
    for line in data[:end].splitlines():
        try:
            _handle(json.loads(line))
        except (ValueError, KeyError):
            pass
    return offset + end


def _loop():
    offset = 0
    while True:
        offset = ingest(offset)
        time.sleep(2)


def start():
    threading.Thread(target=_loop, daemon=True).start()
