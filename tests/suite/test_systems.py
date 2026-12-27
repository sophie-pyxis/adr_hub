"""What must be true on macOS, Linux and Windows alike."""

import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg
import pytest

from architecture_hub import db
from architecture_hub.db import LocalServer, backup, binaries
from architecture_hub.gitrepo import GitRepo

from .conftest import Work, adr

SOURCE = Path(db.__file__).parent


@pytest.fixture
def folder() -> Iterator[Path]:
    with tempfile.TemporaryDirectory(
        prefix="ah it's-", dir="/tmp" if os.name == "posix" else None, ignore_cleanup_errors=True
    ) as name:
        yield Path(name)


@pytest.fixture
def postgres() -> None:
    try:
        binaries()
    except RuntimeError as error:
        pytest.skip(str(error))


@pytest.mark.usefixtures("postgres")
@pytest.mark.parametrize("port", [True, None])
def test_a_first_start_by_many_at_once_then_stop_and_start_again(folder: Path, port: bool | None) -> None:
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda _: LocalServer(folder, port).start(), range(4)))
    server = LocalServer(folder)
    try:
        assert server.running()
        server.stop()
        assert not server.running()
        server.start()
        with psycopg.connect(server.dsn) as link:
            assert link.execute("SELECT version FROM meta").fetchone() == (db.VERSION,)
        copy = folder / "copy.dump"
        backup(server.dsn, copy)
        assert copy.read_bytes().startswith(b"PGDMP")
        if server.by_port:
            listens = link_value(server.dsn, "SHOW listen_addresses")
            assert listens == "127.0.0.1"
            wrong = re.sub(r"password=\S+", "password=guess", server.dsn)
            with pytest.raises(psycopg.OperationalError):
                psycopg.connect(wrong)
        else:
            assert link_value(server.dsn, "SHOW listen_addresses") == ""
    finally:
        server.stop()


def link_value(dsn: str, question: str) -> str:
    with psycopg.connect(dsn) as link:
        row = link.execute(question.encode()).fetchone()
    assert row
    return str(row[0])


def test_a_long_folder_name_uses_a_port() -> None:
    assert LocalServer(Path("/" + "x" * 90)).by_port


@pytest.mark.parametrize(("system", "command"), [("win32", "winget"), ("linux", "apt"), ("darwin", "brew")])
def test_a_missing_postgres_names_the_command_of_the_system(
    system: str, command: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ADR_HUB_PG_BIN", raising=False)
    monkeypatch.setattr(db, "PLACES", ())
    monkeypatch.setattr("shutil.which", lambda _: None)
    monkeypatch.setattr("sys.platform", system)
    binaries.cache_clear()
    try:
        with pytest.raises(RuntimeError, match=command):
            binaries()
    finally:
        binaries.cache_clear()


def test_a_folder_of_windows_is_not_read_as_an_address(work: Callable[[str], Work]) -> None:
    one = work("shop")
    one.commit({"docs/adr/0001-a.md": adr("0001", "A")})
    one.git("config", "remote.origin.url", "C:/code/shop.git")
    assert GitRepo(one.path).origin().replace("\\", "/") == "C:/code/shop"


def test_no_code_uses_what_only_one_system_has() -> None:
    for file in SOURCE.rglob("*.py"):
        text = file.read_text(encoding="utf-8")
        assert not re.search(r"%-[dmHIMSj]", text), f"{file.name}: Windows has no such date format"
        assert not re.search(r"\.read_text\(\)", text), f"{file.name}: name the encoding"


def test_the_command_writes_accents_into_a_pipe_of_an_old_alphabet() -> None:
    code = "from architecture_hub import cli; cli.run = lambda: print('decisão → ok') or 0; cli.main()"
    done = subprocess.run(
        [sys.executable, "-c", code], env=os.environ | {"PYTHONIOENCODING": "cp1252"}, capture_output=True, check=True
    )
    assert done.stdout.decode().strip() == "decisão → ok"
