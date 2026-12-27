"""Postgres: a private local server, one transaction per use case, and a sealed history."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row

Row = dict[str, Any]
Db = psycopg.Connection[Row]
VERSION = "1"
HOME = Path(os.environ.get("ADR_HUB_HOME", "~/.local/share/adr-hub")).expanduser()


@dataclass(frozen=True)
class Actor:
    """Who acts. An agent always acts for a person."""

    person: str
    agent: str | None = None
    model: str | None = None
    client: str | None = None
    persona: str | None = None

    @property
    def name(self) -> str:
        return f"{self.agent} for {self.person}" if self.agent else self.person


def binaries() -> Path:
    named = os.environ.get("ADR_HUB_PG_BIN")
    places = [named] if named else ["/opt/homebrew/opt/postgresql@18/bin", "/usr/lib/postgresql/18/bin"]
    if not named and (found := shutil.which("initdb")):
        places.append(str(Path(found).parent))
    for place in places:
        if (Path(place) / "initdb").exists():
            return Path(place)
    raise RuntimeError("Postgres was not found: `brew install postgresql@18 pgvector`, or set ADR_HUB_PG_BIN")


class LocalServer:
    """A Postgres of our own. It listens on a socket inside a private folder and on no network port."""

    def __init__(self, folder: Path = HOME) -> None:
        self.folder = folder
        self.data = folder / "pg"
        self.dsn = f"host={folder} port=54329 dbname=adr_hub user=adr_hub"

    def _run(self, name: str, *words: str) -> None:
        # On macOS a locale from the environment makes Postgres start threads too early, and it stops.
        clean = os.environ | {"LC_ALL": "C"}
        # Output goes to a file: a server that keeps a pipe open would keep us waiting.
        with tempfile.TemporaryFile("w+") as said:
            done = subprocess.run([str(binaries() / name), *words], stdout=said, stderr=said, env=clean, check=False)
            said.seek(0)
            message = said.read().strip()
        if done.returncode:
            log = self.folder / "postgres.log"
            raise RuntimeError(f"{message}\n{log.read_text(encoding='utf-8')[-600:] if log.exists() else ''}".strip())

    def running(self) -> bool:
        try:
            self._run("pg_ctl", "-D", str(self.data), "status")
        except RuntimeError:
            return False
        return True

    def start(self, *options: str) -> None:
        if not self.data.exists():
            self.folder.mkdir(parents=True, exist_ok=True)
            self.folder.chmod(0o700)
            self._run("initdb", "-D", str(self.data), "-U", "adr_hub", "-A", "trust", "-E", "UTF8", "--locale=C")
        if not self.running():
            words = " ".join(
                ["-c listen_addresses=''", f"-c unix_socket_directories='{self.folder}'", "-c port=54329", *options]
            )
            self._run(
                "pg_ctl", "-D", str(self.data), "-w", "-l", str(self.folder / "postgres.log"), "-o", words, "start"
            )
        with psycopg.connect(self.dsn.replace("dbname=adr_hub", "dbname=postgres"), autocommit=True) as db:
            if not db.execute("SELECT 1 FROM pg_database WHERE datname = 'adr_hub'").fetchone():
                db.execute("CREATE DATABASE adr_hub")
        prepare(self.dsn)

    def stop(self) -> None:
        if self.running():
            self._run("pg_ctl", "-D", str(self.data), "-w", "-m", "fast", "stop")


def prepare(dsn: str) -> None:
    """Create the tables once. Safe when several processes start together."""
    with psycopg.connect(dsn) as db:
        db.execute("SELECT pg_advisory_xact_lock(4711, 0)")
        if db.execute("SELECT to_regclass('meta')").fetchone() == (None,):
            db.execute(files("architecture_hub").joinpath("schema.sql").read_text(encoding="utf-8").encode())
            db.execute("CREATE TABLE meta (version text NOT NULL)")
            db.execute("INSERT INTO meta VALUES (%s)", (VERSION,))
        found = db.execute("SELECT version FROM meta").fetchone()
        if found != (VERSION,):
            raise RuntimeError(f"this database has version {found}, and this program needs {VERSION}")


@contextmanager
def transaction(dsn: str) -> Iterator[Db]:
    with psycopg.connect(dsn, row_factory=dict_row) as db:
        db.execute("SET LOCAL timezone = 'UTC'")
        db.execute("SET LOCAL lock_timeout = '10s'")
        yield db


def _seal(previous: str, row: Row) -> str:
    text = json.dumps({key: row[key] for key in row if key != "seal"}, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(f"{previous}\n{text}".encode()).hexdigest()


def record(db: Db, actor: Actor, action: str, subject: str, **detail: object) -> None:
    """Add one event to the sealed history, in the transaction of the change itself."""
    db.execute("SELECT pg_advisory_xact_lock(4711, 2)")
    last = db.execute("SELECT id, seal FROM event ORDER BY id DESC LIMIT 1").fetchone() or {"id": 0, "seal": ""}
    row: Row = {
        "id": last["id"] + 1,
        "at": datetime.now(UTC).isoformat(timespec="microseconds"),
        "person": actor.person,
        "agent": actor.agent,
        "model": actor.model,
        "action": action,
        "subject": subject,
        "detail": json.loads(json.dumps(detail, default=str)),
    }
    db.execute(
        "INSERT INTO event VALUES (%(id)s, %(at)s, %(person)s, %(agent)s, %(model)s, %(action)s, %(subject)s, %(json)s, %(seal)s)",
        row | {"json": json.dumps(row["detail"]), "seal": _seal(last["seal"], row)},
    )


def broken_event(db: Db) -> int | None:
    """The first event that does not match its seal, or nothing."""
    previous, expected = "", 1
    for row in db.execute("SELECT * FROM event ORDER BY id"):
        if row["id"] != expected or _seal(previous, row) != row["seal"]:
            return int(row["id"])
        previous, expected = row["seal"], expected + 1
    return None


def backup(dsn: str, file: Path) -> None:
    """A full copy that `pg_restore` can read. It never replaces a file."""
    if file.exists():
        raise RuntimeError(f"{file} exists; choose another name")
    done = subprocess.run(
        [str(binaries() / "pg_dump"), "--format=custom", f"--file={file}", dsn],
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode:
        raise RuntimeError(done.stderr.strip())
    file.chmod(0o600)
