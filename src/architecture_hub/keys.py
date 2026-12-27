"""Keys: one for each agent and each person. The hub stores only their hashes."""

from __future__ import annotations

import hashlib
import secrets

from .db import Actor, record, transaction
from .personas import persona as check_persona


def create(dsn: str, name: str, person: str, kind: str, persona: str | None = None) -> str:
    """Make a key, or replace the one with this name. It is shown once. An agent always gets a persona."""
    if kind == "agent":
        check_persona(persona or "")
    key = f"ah_{kind}_{secrets.token_urlsafe(32)}"
    with transaction(dsn) as db:
        db.execute(
            "INSERT INTO access_key VALUES (%s, %s, %s, %s, %s) ON CONFLICT (name) DO UPDATE SET hash = EXCLUDED.hash, person = EXCLUDED.person, kind = EXCLUDED.kind, persona = EXCLUDED.persona",
            (hashlib.sha256(key.encode()).hexdigest(), name, person, kind, persona),
        )
        record(db, Actor(person), "key created", name, kind=kind, persona=persona)
    return key


def find(dsn: str, key: str, kind: str) -> Actor | None:
    """The person or agent behind a key. An agent key never opens a door for people."""
    with transaction(dsn) as db:
        row = db.execute(
            "SELECT * FROM access_key WHERE hash = %s AND kind = %s", (hashlib.sha256(key.encode()).hexdigest(), kind)
        ).fetchone()
    if not row:
        return None
    return Actor(row["person"], row["name"] if kind == "agent" else None, persona=row["persona"])
