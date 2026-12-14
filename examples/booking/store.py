"""Slot inventory and idempotent reservations. A single local SQLite database."""

from __future__ import annotations

import secrets
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

DATABASE_ID = 0x53545544  # Identifies the disposable studio schema.
SLOTS = (
    ("sat-am", "周六上午", "10:00 – 12:00", 1),
    ("sat-pm", "周六下午", "14:00 – 16:00", 4),
    ("sun-am", "周日上午", "10:00 – 12:00", 0),
    ("sun-pm", "周日下午", "14:00 – 16:00", 3),
)
SCHEMA = """
CREATE TABLE IF NOT EXISTS slot (
    code TEXT PRIMARY KEY, title TEXT NOT NULL, time TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity >= 0)
);
CREATE TABLE IF NOT EXISTS booking (
    id TEXT PRIMARY KEY,
    owner TEXT NOT NULL, request_key TEXT NOT NULL,
    slot TEXT NOT NULL REFERENCES slot(code),
    active INTEGER NOT NULL CHECK (active IN (0,1)),
    UNIQUE(owner, request_key)
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active
ON booking(owner) WHERE active=1;
CREATE INDEX IF NOT EXISTS used ON booking(slot, active);
"""


class Conflict(Exception):
    """Business outcome safe to return to a client."""


@contextmanager
def session(path: Path, *, write=False):
    # Explicit read snapshots keep the badge and remaining seats consistent.
    with closing(sqlite3.connect(path, timeout=5, isolation_level=None)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        with db:
            yield db


def initialize(path: Path) -> None:
    existing = path.exists()
    if existing and (not path.is_file() or path.is_symlink()):
        raise ValueError("请选择普通的演练库文件")
    with closing(sqlite3.connect(path)) as db:
        if existing and db.execute("PRAGMA application_id").fetchone()[0] != DATABASE_ID:
            raise ValueError("此文件不属于预约演练，已停止")
        if not existing:
            db.execute(f"PRAGMA application_id={DATABASE_ID}")
        db.executescript(SCHEMA)
        with db:
            db.executemany("INSERT OR IGNORE INTO slot VALUES (?, ?, ?, ?)", SLOTS)


def state(path: Path, owner: str) -> dict:
    with session(path) as db:
        slots = db.execute("""
            SELECT s.code, s.title, s.time, s.capacity - COUNT(b.id) AS free
            FROM slot s LEFT JOIN booking b ON b.slot=s.code AND b.active=1
            GROUP BY s.code ORDER BY s.rowid
        """)
        available = [dict(row) for row in slots]
        mine = db.execute("SELECT id, slot FROM booking WHERE owner=? AND active=1", (owner,)).fetchone()
        return {"slots": available, "mine": dict(mine) if mine else None}


def book(path: Path, owner: str, slot: str, key: str) -> dict:
    """Lock before checking capacity. An old request can never revive a cancellation."""
    with session(path, write=True) as db:
        old = db.execute(
            "SELECT id, slot, active FROM booking WHERE owner=? AND request_key=?", (owner, key)
        ).fetchone()
        if old:
            if old["slot"] != slot:
                raise Conflict("key_mismatch")
            return {"id": old["id"], "active": bool(old["active"])}
        if db.execute("SELECT 1 FROM booking WHERE owner=? AND active=1", (owner,)).fetchone():
            raise Conflict("already_booked")
        capacity = db.execute("SELECT capacity FROM slot WHERE code=?", (slot,)).fetchone()
        if not capacity:
            raise Conflict("unknown_slot")
        used = db.execute("SELECT COUNT(*) FROM booking WHERE slot=? AND active=1", (slot,)).fetchone()[0]
        if used >= capacity[0]:
            raise Conflict("full")
        reservation = secrets.token_hex(16)
        db.execute("INSERT INTO booking VALUES (?, ?, ?, ?, 1)", (reservation, owner, key, slot))
        return {"id": reservation, "active": True}


def cancel(path: Path, owner: str, reservation: str) -> dict:
    """Tie retries to the original receipt, never to the current active row."""
    with session(path, write=True) as db:
        row = db.execute(
            "SELECT active FROM booking WHERE owner=? AND id=?", (owner, reservation)
        ).fetchone()
        if not row:
            raise Conflict("not_found")
        if row["active"]:
            db.execute("UPDATE booking SET active=0 WHERE id=? AND owner=?", (reservation, owner))
        return {"id": reservation, "active": False}
