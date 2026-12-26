"""SQLite storage. Each write and its audit event share one transaction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS record (
        number     TEXT PRIMARY KEY,
        kind       TEXT NOT NULL,
        level      INTEGER,
        title      TEXT NOT NULL,
        sections   TEXT NOT NULL,
        status     TEXT NOT NULL,
        author     TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sequence (prefix TEXT PRIMARY KEY, last INTEGER NOT NULL)
    """,
    """
    CREATE TABLE IF NOT EXISTS link (
        source   TEXT NOT NULL REFERENCES record(number),
        relation TEXT NOT NULL,
        target   TEXT NOT NULL REFERENCES record(number),
        PRIMARY KEY (source, relation, target)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS event (
        id     INTEGER PRIMARY KEY,
        number TEXT NOT NULL REFERENCES record(number),
        at     TEXT NOT NULL,
        actor  TEXT NOT NULL,
        action TEXT NOT NULL,
        reason TEXT NOT NULL
    )
    """,
    """
    CREATE TRIGGER IF NOT EXISTS event_no_update BEFORE UPDATE ON event
        BEGIN SELECT RAISE(ABORT, 'the audit trail is append-only'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS event_no_delete BEFORE DELETE ON event
        BEGIN SELECT RAISE(ABORT, 'the audit trail is append-only'); END
    """,
)


class Store:
    def __init__(self, path: Path | str) -> None:
        self.path = str(path)
        with self.transaction() as db:
            for statement in SCHEMA:
                db.execute(statement)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """BEGIN IMMEDIATE takes the write lock first, so two requests never share a number."""
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()


def next_number(db: sqlite3.Connection, prefix: str) -> str:
    row = db.execute(
        "INSERT INTO sequence VALUES (?, 1) "
        "ON CONFLICT (prefix) DO UPDATE SET last = last + 1 RETURNING last",
        (prefix,),
    ).fetchone()
    return f"{prefix}-{row['last']:04d}"


def insert(db: sqlite3.Connection, record: dict) -> None:
    db.execute(
        "INSERT INTO record VALUES "
        "(:number, :kind, :level, :title, :sections, :status, :author, :created_at)",
        record | {"sections": json.dumps(record["sections"])},
    )


def fetch(db: sqlite3.Connection, number: str) -> dict | None:
    row = db.execute("SELECT * FROM record WHERE number = ?", (number,)).fetchone()
    return dict(row) | {"sections": json.loads(row["sections"])} if row else None


def search(db: sqlite3.Connection, text: str, status: str | None, limit: int) -> list[dict]:
    rows = db.execute(
        "SELECT number, kind, level, title, status, author, created_at FROM record "
        "WHERE (instr(lower(title), lower(?)) OR instr(lower(sections), lower(?))) "
        "AND (? IS NULL OR status = ?) ORDER BY created_at DESC, number DESC LIMIT ?",
        (text, text, status, status, limit),
    )
    return [dict(row) for row in rows]


def add_link(db: sqlite3.Connection, source: str, relation: str, target: str) -> None:
    db.execute("INSERT OR IGNORE INTO link VALUES (?, ?, ?)", (source, relation, target))


def links(db: sqlite3.Connection, number: str) -> list[dict]:
    rows = db.execute("SELECT * FROM link WHERE source = ? OR target = ?", (number, number))
    return [dict(row) for row in rows]


def set_status(db: sqlite3.Connection, number: str, status: str) -> None:
    db.execute("UPDATE record SET status = ? WHERE number = ?", (status, number))


def add_event(db: sqlite3.Connection, number: str, actor: str, action: str, reason: str) -> None:
    db.execute(
        "INSERT INTO event (number, at, actor, action, reason) VALUES (?, ?, ?, ?, ?)",
        (number, now(), actor, action, reason),
    )


def events(db: sqlite3.Connection, number: str) -> list[dict]:
    rows = db.execute(
        "SELECT at, actor, action, reason FROM event WHERE number = ? ORDER BY id", (number,)
    )
    return [dict(row) for row in rows]


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")
