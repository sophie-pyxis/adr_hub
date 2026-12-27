"""Read the relations that people wrote in the status line, in free words."""

from __future__ import annotations

import re
from dataclasses import dataclass

_LINK = r"\[[^\]]+\]\((?P<path>[^)\s]+\.md)(?:#[^)]*)?\)"
_ACTIVE = {
    "supersedes": "supersedes",
    "replaces": "supersedes",
    "changes": "supersedes",
    "completes": "completes",
    "extends": "completes",
}
_PASSIVE = {
    "superseded": "supersedes",
    "replaced": "supersedes",
    "changed": "supersedes",
    "completed": "completes",
    "extended": "completes",
}
_ACTIVE_FORM = re.compile(rf"\b(?P<verb>{'|'.join(_ACTIVE)})\b(?P<part>[^\[;]*)$", re.I)
_PASSIVE_FORM = re.compile(rf"(?P<part>[^\[;,]*?)\b(?P<verb>{'|'.join(_PASSIVE)}) by\s*$", re.I)


@dataclass(frozen=True)
class Stated:
    """`reverse` means that the other decision is the one that acts."""

    relation: str
    path: str
    part: str | None = None
    partial: bool = False
    reverse: bool = False


def _part(words: str) -> str | None:
    """`the rule about backup in` -> `rule about backup`; `a part of` names nothing."""
    words = re.sub(r"\s+(?:in|of)\s*$", "", words.strip(), flags=re.I)
    words = re.sub(r"\s+(?:is|was|are|were)$", "", words, flags=re.I)
    words = re.sub(r"^(?:the|a|an)\s+", "", words, flags=re.I).strip()
    return None if words.lower() in ("", "part", "parts") else words


def stated_relations(status: str) -> list[Stated]:
    found: list[Stated] = []
    before = 0
    for link in re.finditer(_LINK, status):
        words = status[before : link.start()]
        before = link.end()
        # "by [0005] and [0006]": the second link shares the verb of the first.
        if found and re.fullmatch(r"\s*(?:,|and|e|,\s*and)\s*", words):
            last = found[-1]
            found.append(Stated(last.relation, link["path"], last.part, last.partial, last.reverse))
            continue
        passive, active = _PASSIVE_FORM.search(words), _ACTIVE_FORM.search(words)
        if passive:
            part = _part(passive["part"])
            found.append(Stated(_PASSIVE[passive["verb"].lower()], link["path"], part, part is not None, True))
        elif active:
            named = active["part"].strip()
            found.append(Stated(_ACTIVE[active["verb"].lower()], link["path"], _part(named), bool(named), False))
        else:
            found.append(Stated("relates_to", link["path"]))
    return found
