"""Small Git repositories for the tests of version 4."""

import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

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

    def git(self, *words: str) -> str:
        return subprocess.run(["git", "-C", str(self.path), *words], check=True, capture_output=True, text=True).stdout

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
