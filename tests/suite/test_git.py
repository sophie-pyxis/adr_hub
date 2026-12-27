"""Git and discovery, on repositories made for each test."""

import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from architecture_hub.discover import discover
from architecture_hub.gitrepo import GitError, GitRepo

from .conftest import Work, adr

Make = Callable[[str], Work]


def test_a_second_clone_has_the_same_first_commit(work: Make, tmp_path: Path) -> None:
    one = work("one")
    one.commit({"docs/adr/0001-a.md": adr("0001", "A")})
    one.commit({"x.txt": "x"})
    subprocess.run(["git", "clone", "-q", str(one.path), str(tmp_path / "two")], check=True)
    assert GitRepo(one.path).root_commit() == GitRepo(tmp_path / "two").root_commit()


def test_a_shallow_clone_is_refused(work: Make, tmp_path: Path) -> None:
    one = work("one")
    one.commit({"a": "1"})
    one.commit({"a": "2"})
    subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{one.path}", str(tmp_path / "two")], check=True)
    with pytest.raises(GitError, match="unshallow"):
        GitRepo(tmp_path / "two").root_commit()


def test_a_moved_file_keeps_its_first_path(work: Make) -> None:
    one = work("one")
    one.commit({"adr/0001-a.md": adr("0001", "A")})
    one.git("mv", "adr", "decisions")
    one.git("commit", "-q", "-m", "move")
    repo = GitRepo(one.path)
    assert repo.first_path("decisions/0001-a.md") == "adr/0001-a.md"
    assert [v.path for v in repo.history("decisions/0001-a.md")] == ["adr/0001-a.md", "decisions/0001-a.md"]


def test_a_copy_is_not_the_original(work: Make) -> None:
    one = work("one")
    one.commit({"adr/0001-a.md": adr("0001", "A")})
    one.commit({"adr/0002-b.md": adr("0001", "A")})
    assert GitRepo(one.path).first_path("adr/0002-b.md") == "adr/0002-b.md"


def test_reading_uses_the_commit_and_not_the_open_file(work: Make) -> None:
    one = work("one")
    one.commit({"a.md": "saved"})
    (one.path / "a.md").write_text("open", encoding="utf-8")
    assert GitRepo(one.path).read(["a.md", "missing.md"]) == {"a.md": "saved"}


def test_branch_mode_leaves_the_folder_byte_for_byte(work: Make) -> None:
    one = work("one")
    one.commit({"a.md": "saved\r\n", "b.md": "b"})
    (one.path / "a.md").write_text("half written", encoding="utf-8")
    (one.path / "new.txt").write_text("not tracked", encoding="utf-8")
    before = {p.name: p.read_bytes() for p in one.path.iterdir() if p.is_file()}
    branch, commit = GitRepo(one.path).commit_on_branch("Identifiers", {"a.md": "stamped\r\n"}, "stamp")
    assert branch == "adr-hub/identifiers"
    assert {p.name: p.read_bytes() for p in one.path.iterdir() if p.is_file()} == before
    assert one.git("rev-parse", "--abbrev-ref", "HEAD").strip() == "main"
    assert GitRepo(one.path).read(["a.md"], commit) == {"a.md": "stamped\r\n"}
    assert one.git("worktree", "list").count("\n") == 1


def test_direct_mode_refuses_open_work(work: Make) -> None:
    one = work("one")
    one.commit({"a.md": "saved"})
    (one.path / "a.md").write_text("half written", encoding="utf-8")
    with pytest.raises(GitError, match="working folder"):
        GitRepo(one.path).commit_direct({"a.md": "x"}, "stamp")
    assert (one.path / "a.md").read_text(encoding="utf-8") == "half written"


@pytest.mark.parametrize("name", ["../out.md", ".git/config", "/tmp/out.md"])
def test_writing_outside_is_refused(work: Make, name: str) -> None:
    one = work("one")
    one.commit({"a.md": "a"})
    with pytest.raises(GitError, match="outside"):
        GitRepo(one.path).commit_on_branch("x", {name: "x"}, "x")


def test_discovery_by_shape_and_not_by_one_folder() -> None:
    found = discover(
        {
            "docs/adr/0001-a.md": adr("0001", "A"),
            "docs/pt-BR/adr/0001-a.md": adr("0001", "Á"),
            "notes/ADR-7-odd.md": adr("7", "Odd"),
            "docs/adr/README.md": "# Decisions\n",
            "docs/adr/template.md": adr("0000", "Template"),
            "lesson.md": "# What an ADR is\n\nWrite a context and a decision.\n\n```\n"
            + adr("0001", "Example")
            + "```\n",
            "essay.md": "# Prices\n\n## Context\n\nx\n\n## Decision\n\ny\n",
            "docs/adr/0002-half.md": "# 0002: Half\n\n## Context\n\nx\n\n## Decision\n\ny\n",
        }
    )
    assert [(d.key, [e.language for e in d.editions]) for d in found.decisions] == [
        ("docs/adr/0001-a.md", ["base", "pt-BR"]),
        ("notes/ADR-7-odd.md", ["base"]),
    ]
    assert found.doubtful == ["docs/adr/0002-half.md"]
