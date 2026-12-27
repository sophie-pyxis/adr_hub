"""Two hashes: which decision it is, and which version of its text."""

from __future__ import annotations

import hashlib
import re

SHOWN = 12
_COMMENT = re.compile(r"^<!-- adr-hub [^\n]*-->\n?", re.M)
_FRONT = re.compile(r"\A---\n.*?\n---(?:\n|\Z)", re.S)
_FRONT_KEY = re.compile(r"^adr_hub:[^\n]*\n(?:[ \t]+[^\n]*\n)*", re.M)


def _sha(*parts: str) -> str:
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


def decision_identity(root_commit: str, first_path: str) -> str:
    """Stable for the life of the decision: it uses only where the decision was born."""
    return _sha("adr-hub decision 1", root_commit, first_path)


def without_marker(text: str) -> str:
    """Remove the identifier, wherever it is kept. Expects `\\n` line ends."""
    front = _FRONT.match(text)
    if front:
        text = _FRONT_KEY.sub("", front.group()) + text[front.end() :]
    return _COMMENT.sub("", text)


def normalise(text: str) -> str:
    """The text that counts: no identifier, one kind of line end, no trailing space."""
    text = without_marker(text.removeprefix("\ufeff").replace("\r\n", "\n"))
    return "\n".join(line.rstrip() for line in text.split("\n")).strip("\n") + "\n"


def revision_hash(text: str, previous: str | None) -> str:
    """Seals the text and everything before it."""
    return _sha("adr-hub revision 1", previous or "", normalise(text))


def short(identity: str) -> str:
    return f"D-{identity[:SHOWN]}"


def short_revision(revision: str) -> str:
    return f"r-{revision[:SHOWN]}"
