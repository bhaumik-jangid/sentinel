"""Tiny SQLite helper. One short-lived connection per call, so any thread can use it."""
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(os.environ.get("SENT_DB", Path(__file__).resolve().parent / "sentinel.db"))
SCHEMA = Path(__file__).resolve().parent / "schema.sql"


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _connect():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init():
    conn = _connect()
    try:
        conn.executescript(SCHEMA.read_text())
    finally:
        conn.close()


def query(sql, args=()):
    conn = _connect()
    try:
        return [dict(r) for r in conn.execute(sql, args).fetchall()]
    finally:
        conn.close()


def one(sql, args=()):
    rows = query(sql, args)
    return rows[0] if rows else None


def execute(sql, args=()):
    """Run one write; returns the new row id."""
    conn = _connect()
    try:
        with conn:
            return conn.execute(sql, args).lastrowid
    finally:
        conn.close()


def transaction(statements):
    """Run several (sql, args) writes atomically."""
    conn = _connect()
    try:
        with conn:
            for sql, args in statements:
                conn.execute(sql, args)
    finally:
        conn.close()
