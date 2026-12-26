"""Prove that keys are private, and that the command line works as the README says.

What it does: creates keys, looks at the files, and runs the commands in a temporary folder.
Who calls it: pytest, on every push.
What it returns: nothing; a failed assertion stops the CI.

    first run -> keys on the screen -> only hashes on the disk -> key replaced -> old key refused
"""

# Lets annotations use modern forms on every supported version.
from __future__ import annotations

# File permissions differ between systems.
import os

# The database is edited to test the audit command.
import sqlite3

# Runs git to check the ignored folder.
import subprocess

# closing() ends a connection even after an error.
from contextlib import closing

# Paths work the same on all systems.
from pathlib import Path

# The test framework.
import pytest

# The command line.
from adr_hub.__main__ import main, prepare

# Keys and people.
from adr_hub.access import AccessBook, Person

# The three roles.
from adr_hub.domain import Role

# The repository is the folder above tests/.
ROOT = Path(__file__).resolve().parents[1]


# The promise of the README about secrets.
def test_the_disk_keeps_only_hashes(tmp_path: Path) -> None:
    """The key works, and no file contains it."""
    # A new list of people.
    book = AccessBook(tmp_path / "access.json")
    # The only moment in which the key is visible.
    key = book.create("bia", Role.APPROVER)
    # It leads to the right person.
    assert book.find(key) == Person("bia", Role.APPROVER)
    # Neither the list nor a forgotten draft holds it.
    assert all(key not in file.read_text(encoding="utf-8") for file in tmp_path.iterdir())
    # A wrong key, an empty one and a strange one lead to nobody.
    assert [book.find(wrong) for wrong in (key[:-1], "", "ç\ud800")] == [None, None, None]


# Someone who leaves the team must lose access now, not at the next restart.
def test_a_new_key_ends_the_old_one(tmp_path: Path) -> None:
    """One person has one key, and other people keep theirs."""
    # A new list of people.
    book = AccessBook(tmp_path / "access.json")
    # Two people, each with one key.
    old, other = book.create("bia", Role.APPROVER), book.create("ana", Role.AUTHOR)
    # A new key with a smaller role.
    new = book.create("bia", Role.READER)
    # The old key is refused at once.
    assert book.find(old) is None
    # The new role counts, and ana was not touched.
    assert (book.find(new), book.find(other)) == (Person("bia", Role.READER), Person("ana", Role.AUTHOR))


# Failed on version 2: "Ana" could approve the text of "ana".
@pytest.mark.parametrize("name", ["Ana", "ana ", "ána", "", "a" * 41, "ana\n"])
def test_two_spellings_cannot_be_two_people(tmp_path: Path, name: str) -> None:
    """Only one way to write a name is accepted."""
    # The error reaches the command line as a sentence.
    with pytest.raises(ValueError, match="small letters"):
        # Nothing is written.
        AccessBook(tmp_path / "access.json").create(name, Role.APPROVER)


# Windows has no such bits; there the rights of the folder count.
@pytest.mark.skipif(os.name == "nt", reason="Windows protects files by the rights of the folder")
def test_files_belong_to_the_owner_only(tmp_path: Path) -> None:
    """Other accounts of the computer cannot read keys, data or helper files."""
    # The folder that the first run creates.
    folder = tmp_path / "var"
    # Data and keys.
    store, _ = prepare(folder, empty=True)
    # The helper files of SQLite exist while a connection is open.
    with store.transaction() as db:
        # Something to write.
        db.execute("INSERT INTO sequence VALUES ('X', 1)")
        # The last three digits are the rights.
        modes = {file.name: file.stat().st_mode & 0o777 for file in [folder, *folder.iterdir()]}
    # The folder can be opened, and the files read, by the owner only.
    assert modes.pop("var") == 0o700 and set(modes.values()) == {0o600}
    # The helper files were part of the check.
    assert "adr_hub.db-wal" in modes


# A secret in Git stays there for ever.
def test_git_ignores_the_private_folder() -> None:
    """The folder of keys and data cannot be committed by accident."""
    # Git itself answers the question.
    answer = subprocess.run(["git", "check-ignore", "-q", "var/access.json"], cwd=ROOT, check=False)
    # Zero means that the path is ignored.
    assert answer.returncode == 0


# The first run and the second run say different things.
def test_keys_are_shown_only_once(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The first run prints three keys and creates the sample; the second prints none."""
    # The first run.
    store, book = prepare(tmp_path / "var", empty=False)
    # The lines with a name, a role and a key.
    lines = [line.split() for line in capsys.readouterr().out.splitlines() if line.startswith("  ")]
    # Each printed key works.
    assert [book.find(key) for _, _, key in lines] == [Person(name, Role(role)) for name, role, _ in lines]
    # One person per role.
    assert len(lines) == 3
    # The sample is there.
    with store.transaction(write=False) as db:
        # The story has twelve records.
        assert db.execute("SELECT count(*) FROM record").fetchone()[0] == 12
    # The second run.
    prepare(tmp_path / "var", empty=False)
    # It explains how to get a new key.
    printed = capsys.readouterr().out
    # The old keys are not there, because nobody has them any more.
    assert "tasks.py key" in printed and not any(key in printed for _, _, key in lines)


# The commands of the README, one after the other.
def test_the_commands_of_the_readme(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """key, verify and backup work, and problems are one sentence with exit code 1."""
    # Every command uses the same folder.
    folder = ["--folder", str(tmp_path / "var")]
    # There is nothing to verify yet, and "intact" would be a lie.
    assert main([*folder, "verify"]) == 1
    # A key without a server.
    assert main([*folder, "key", "bia", "approver"]) == 0
    # A name with a capital letter.
    assert main([*folder, "key", "Bia", "approver"]) == 1
    # Data for the audit.
    prepare(tmp_path / "var", empty=False)
    # Forget the text of the earlier commands.
    capsys.readouterr()
    # Everything is fine.
    assert main([*folder, "verify"]) == 0
    # The seal is the last line, ready to copy.
    assert len(capsys.readouterr().out.split()[-1]) == 64
    # The first copy gets a new name and works.
    assert main([*folder, "backup", str(tmp_path / "copy.db")]) == 0
    # The same name again.
    assert main([*folder, "backup", str(tmp_path / "copy.db")]) == 1
    # Somebody edits the file with another tool.
    with closing(sqlite3.connect(tmp_path / "var" / "adr_hub.db")) as db:
        # The guard goes first.
        db.execute("DROP TRIGGER event_no_update")
        # Another person appears in the history.
        db.execute("UPDATE event SET actor = 'mallory' WHERE id = 3")
        # Keep the change.
        db.commit()
    # A scheduled check would stop here.
    assert main([*folder, "verify"]) == 1
    # The message names the event.
    assert "event 3" in capsys.readouterr().out
