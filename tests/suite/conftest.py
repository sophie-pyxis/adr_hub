"""Small Git repositories for the tests of version 4."""

import os
import shutil
import subprocess
import tempfile
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path

import psycopg
import pytest

from architecture_hub.db import LocalServer, binaries, prepare

ADR = """# {number}: {title}

**Status:** {status} | **Architect:** Ana

## Context

Why {title}.

## Decision

Do {title}.

## Consequences

- One result.
"""


def adr(number: str, title: str, status: str = "accepted") -> str:
    return ADR.format(number=number, title=title, status=status)


class Work:
    """A repository on disk that a test can change like a person would."""

    def __init__(self, path: Path) -> None:
        self.path = path
        path.mkdir(parents=True)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        # A test decides its own line ends; Git on Windows would change them.
        self.git("config", "core.autocrlf", "false")

    def git(self, *words: str) -> str:
        return subprocess.run(
            ["git", "-C", str(self.path), *words], check=True, capture_output=True, encoding="utf-8"
        ).stdout

    def commit(self, files: dict[str, str | None], message: str = "change") -> None:
        for name, text in files.items():
            target = self.path / name
            if text is None:
                target.unlink()
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8", newline="")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)


@pytest.fixture
def work(tmp_path: Path) -> Callable[[str], Work]:
    return lambda name: Work(tmp_path / name)


@pytest.fixture(scope="session")
def server() -> Iterator[str]:
    """A Postgres that lives only for the tests, or the one named in ADR_HUB_TEST_DSN."""
    if named := os.environ.get("ADR_HUB_TEST_DSN"):
        yield named
        return
    try:
        binaries()
    except RuntimeError as error:
        pytest.skip(str(error))
    # A socket path has a limit of about 100 characters, so the folder is short. Windows has no such place.
    folder = Path(tempfile.mkdtemp(prefix="ah-", dir="/tmp" if os.name == "posix" else None))
    # ADR_HUB_TEST_PORT=yes runs the way of Windows on any system.
    local = LocalServer(folder, port=True if os.environ.get("ADR_HUB_TEST_PORT") else None)
    try:
        local.start("-c fsync=off", "-c full_page_writes=off")
        yield local.dsn
    finally:
        local.stop()
        shutil.rmtree(folder, ignore_errors=os.name == "nt")


@pytest.fixture
def fresh(server: str) -> Iterator[Callable[[], str]]:
    """Empty databases on demand: one schema for each call."""
    names = []

    def make() -> str:
        names.append(f"t_{uuid.uuid4().hex[:12]}")
        with psycopg.connect(server, autocommit=True) as db:
            db.execute(f"CREATE SCHEMA {names[-1]}")
        inner = f"{server} options='-c search_path={names[-1]}'"
        prepare(inner)
        return inner

    yield make
    with psycopg.connect(server, autocommit=True) as db:
        for name in names:
            db.execute(f"DROP SCHEMA {name} CASCADE")


@pytest.fixture
def dsn(fresh: Callable[[], str]) -> str:
    return fresh()


@pytest.fixture(autouse=True)
def own_places(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never touch the settings of the person who runs them."""
    monkeypatch.setattr("architecture_hub.hub.PLACES", tmp_path / "places.json")
    monkeypatch.setattr("architecture_hub.deploy.SETTINGS", tmp_path / "environments.toml")
