"""Postgres: a private local server, one transaction per use case, and a sealed history."""

from __future__ import annotations

import functools
import hashlib
import json
import os
import re
import secrets
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from typing import Any

import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo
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


WINDOWS = os.name == "nt"
OLDEST = 15
# Where the official packages of each system put the programs; the star is the version.
PLACES = (
    ("/opt/homebrew/opt", "postgresql@*/bin"),
    ("/usr/local/opt", "postgresql@*/bin"),
    ("/Applications/Postgres.app/Contents/Versions", "*/bin"),
    ("/usr/lib/postgresql", "*/bin"),
    ("/usr", "pgsql-*/bin"),
    (os.environ.get("PROGRAMFILES", "C:/Program Files") + "/PostgreSQL", "*/bin"),
)
HOW = {
    "darwin": "`brew install postgresql@18`",
    "win32": "`winget install PostgreSQL.PostgreSQL.18`",
    "linux": "`sudo apt install postgresql` (Debian, Ubuntu) or `sudo dnf install postgresql-server` (Fedora, Red Hat)",
}


def _program(folder: Path, name: str) -> Path:
    return folder / (f"{name}.exe" if WINDOWS else name)


def _version(folder: Path) -> int:
    """The main version, asked from the program itself; 0 when it does not run."""
    try:
        done = subprocess.run(
            [str(_program(folder, "initdb")), "--version"], stdin=subprocess.DEVNULL, capture_output=True, check=True
        )
    except (OSError, subprocess.CalledProcessError):
        return 0
    found = re.search(rb"(\d+)", done.stdout)
    return int(found[1]) if found else 0


@functools.cache
def binaries(version: int = 0) -> Path:
    """The folder with the programs of Postgres: the newest one, or the one that wrote the data."""
    if named := os.environ.get("ADR_HUB_PG_BIN"):
        places = [Path(named).expanduser()]
    else:
        places = [found for base, pattern in PLACES for found in Path(base).glob(pattern)]
        if on_path := shutil.which("initdb"):
            places.append(Path(on_path).parent)
    known = {_version(place): place for place in reversed(places) if _program(place, "initdb").exists()}
    fits = [v for v in known if (v == version if version else v >= OLDEST)]
    if fits:
        return known[max(fits)]
    if version:
        raise RuntimeError(f"your data was written by Postgres {version}, and that version is not on this computer")
    how = HOW.get(sys.platform, "install it with the tool of your system")
    raise RuntimeError(f"Postgres {OLDEST} or newer was not found: {how}, or set ADR_HUB_PG_BIN to its bin folder")


@contextmanager
def _alone(file: Path) -> Iterator[None]:
    """One process at a time: the pulse and the MCP server may start in the same second."""
    with file.open("a+b") as held:
        if sys.platform == "win32":
            import msvcrt

            held.seek(0)
            # Each call waits up to ten seconds; the first start of Postgres may take longer.
            for left in range(6, -1, -1):
                try:
                    msvcrt.locking(held.fileno(), msvcrt.LK_LOCK, 1)
                    break
                except OSError:
                    if not left:
                        raise RuntimeError("another adr-hub is still starting Postgres") from None
            try:
                yield
            finally:
                held.seek(0)
                msvcrt.locking(held.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            # The system opens the lock when the file closes, also after a crash.
            fcntl.flock(held, fcntl.LOCK_EX)
            yield


def _keep_private(folder: Path) -> None:
    """Only this person, and the system itself, may read the folder."""
    if not WINDOWS:
        folder.chmod(0o700)
        return
    # By full name: Git Bash has another program called whoami.
    tools = Path(os.environ.get("SYSTEMROOT", "C:/Windows")) / "System32"
    said = subprocess.run(
        [str(tools / "whoami.exe"), "/user", "/fo", "csv", "/nh"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=True,
    ).stdout.decode(errors="replace")
    person = re.search(r"S-1-[\d-]+", said)
    if not person:
        raise RuntimeError("Windows did not say who you are, so the folder of the hub cannot be made private")
    # The person is named, and not only the group of administrators: Postgres gives up the rights of that group.
    # The other two are the system and the administrators, by their fixed numbers.
    rights = [f"*{who}:(OI)(CI)F" for who in (person[0], "S-1-5-18", "S-1-5-32-544")]
    done = subprocess.run(
        [str(tools / "icacls.exe"), str(folder), "/inheritance:r", "/grant:r", *rights],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=False,
    )
    if done.returncode:
        raise RuntimeError(f"the folder {folder} could not be made private: {done.stderr.decode(errors='replace')}")


class LocalServer:
    """A Postgres of our own, for this person on this computer.

    On macOS and Linux it listens on a socket in a private folder and on no network port. Windows, and a folder whose
    name is too long for a socket, use a port that only this computer reaches, with a password kept in the same folder.
    """

    def __init__(self, folder: Path = HOME, port: bool | None = None) -> None:
        self.folder = folder
        self.data = folder / "pg"
        # A socket name has room for about 100 bytes on every system.
        self.by_port = (WINDOWS or len(os.fsencode(folder)) > 80 or "," in str(folder)) if port is None else port
        if self.data.exists():
            # Data that exists keeps the door it was made with.
            self.by_port = (folder / "password").exists()

    @property
    def dsn(self) -> str:
        words: dict[str, Any] = {"host": str(self.folder), "port": 54329}
        if self.by_port:
            words = {
                "host": "127.0.0.1",
                "port": int((self.folder / "port").read_text(encoding="ascii")),
                "password": (self.folder / "password").read_text(encoding="ascii"),
            }
        return make_conninfo("", dbname="adr_hub", user="adr_hub", **words)

    def _run(self, name: str, *words: str) -> None:
        # On macOS a locale from the environment makes Postgres start threads too early, and it stops.
        clean = os.environ | {"LC_ALL": "C"}
        written = self.data / "PG_VERSION"
        folder = binaries(int(written.read_text(encoding="ascii")) if written.exists() else 0)
        # Output goes to a file: a server that keeps a pipe open would keep us waiting.
        with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as said:
            done = subprocess.run(
                [str(_program(folder, name)), *words],
                # The input may carry MCP, which is not for Postgres.
                stdin=subprocess.DEVNULL,
                stdout=said,
                stderr=said,
                env=clean,
                check=False,
                # On Windows, Ctrl+C in the window of a person would also stop a server that shares it.
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
            )
            said.seek(0)
            message = said.read().strip()
        if done.returncode:
            log = self.folder / "postgres.log"
            tail = log.read_text(encoding="utf-8", errors="replace")[-600:] if log.exists() else ""
            raise RuntimeError(f"{message}\n{tail}".strip())

    def running(self) -> bool:
        if not self.data.exists():
            return False
        try:
            self._run("pg_ctl", "-D", str(self.data), "status")
        except RuntimeError:
            return False
        return True

    def _create(self) -> None:
        words = ["-U", "adr_hub", "-E", "UTF8", "--locale=C"]
        if self.by_port:
            secret = self.folder / "password"
            secret.touch(mode=0o600)
            secret.write_text(secrets.token_urlsafe(32), encoding="ascii")
            words += ["-A", "scram-sha-256", f"--pwfile={secret}"]
        else:
            words += ["-A", "trust"]
        # Made beside its place and moved when complete: a start that was cut leaves nothing half done.
        half = self.folder / "pg.new"
        shutil.rmtree(half, ignore_errors=True)
        self._run("initdb", "-D", str(half), *words)
        half.rename(self.data)

    def _settings(self) -> list[str]:
        if not self.by_port:
            return [
                "-c listen_addresses=",
                f"-c {shlex.quote(f'unix_socket_directories={self.folder}')}",
                "-c port=54329",
            ]
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            port = free.getsockname()[1]
        (self.folder / "port").write_text(str(port), encoding="ascii")
        return [
            "-c listen_addresses=127.0.0.1",
            f"-c port={port}",
            *([] if WINDOWS else ["-c unix_socket_directories="]),
        ]

    def start(self, *options: str) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        if not self.data.exists():
            _keep_private(self.folder)
        with _alone(self.folder / "starting"):
            if not self.data.exists():
                self._create()
            if not self.running():
                words = " ".join([*self._settings(), *options])
                self._run(
                    "pg_ctl", "-D", str(self.data), "-w", "-l", str(self.folder / "postgres.log"), "-o", words, "start"
                )
            with psycopg.connect(make_conninfo(self.dsn, dbname="postgres"), autocommit=True) as db:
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
    # The password goes in the environment: every user of a computer can read the words of a command.
    parts = conninfo_to_dict(dsn)
    secret = {"PGPASSWORD": str(parts.pop("password"))} if parts.get("password") else {}
    with psycopg.connect(dsn) as db:
        version = db.info.server_version // 10000
    try:
        folder = binaries(version)
    except RuntimeError:
        # A newer pg_dump also reads an older server.
        folder = binaries()
    done = subprocess.run(
        [str(_program(folder, "pg_dump")), "--format=custom", f"--file={file}", make_conninfo("", **parts)],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        env=os.environ | secret,
        check=False,
    )
    if done.returncode:
        raise RuntimeError(done.stderr.decode(errors="replace").strip())
    file.chmod(0o600)
