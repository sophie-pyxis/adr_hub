"""Find decisions among all files of a repository, whatever their folder or format."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import PurePosixPath

from .adrfile import AdrFile, parse

FOLDERS = {"adr", "adrs", "decisions", "decision", "decision-records", "decision_records", "decisoes", "rfc", "rfcs"}
LANGUAGE = re.compile(r"^(?:en|pt|es|fr|de|it|nl|ja|ko|zh|ru|pl)(?:[-_][A-Za-z]{2,4})?$")
NUMBERED = re.compile(r"^(?:adr[-_]?)?\d{1,5}[-_.]", re.I)


@dataclass(frozen=True)
class Edition:
    """One language of a decision. `base` is the edition without a language folder."""

    path: str
    language: str
    text: str
    adr: AdrFile


@dataclass(frozen=True)
class Found:
    key: str
    editions: tuple[Edition, ...]

    @property
    def main(self) -> Edition:
        return self.editions[0]


@dataclass(frozen=True)
class Discovery:
    decisions: list[Found]
    doubtful: list[str]


def _language(path: str) -> tuple[str, str]:
    """`docs/pt-BR/adr/0001-x.md` -> (`docs/adr/0001-x.md`, `pt-BR`)."""
    parts = PurePosixPath(path).parts
    for n, part in enumerate(parts[:-1]):
        if LANGUAGE.match(part):
            return str(PurePosixPath(*parts[:n], *parts[n + 1 :])), part
    return path, "base"


def _verdict(path: str, adr: AdrFile) -> str:
    place = PurePosixPath(path)
    if place.name.lower() in ("readme.md", "index.md", "template.md") or "template" in place.stem.lower():
        return "no"
    if adr.marker:
        return "yes"
    core = {"context", "decision"} <= adr.sections.keys()
    placed = bool({part.lower() for part in place.parts[:-1]} & FOLDERS)
    named = bool(NUMBERED.match(place.name)) or adr.number is not None
    if core and adr.status and (placed or named):
        return "yes"
    # Half of the signs: a person decides, but only when the shape of a decision is there.
    if core and (adr.status or placed or named) or (placed and named and adr.status):
        return "maybe"
    return "no"


def discover(texts: dict[str, str]) -> Discovery:
    groups: dict[str, list[Edition]] = defaultdict(list)
    maybe = []
    for path in sorted(texts):
        adr = parse(texts[path])
        verdict = _verdict(path, adr)
        key, language = _language(path)
        if verdict == "maybe":
            maybe.append((key, Edition(path, language, texts[path], adr)))
        if verdict == "yes":
            groups[key].append(Edition(path, language, texts[path], adr))
    doubtful = []
    for key, edition in maybe:
        # A translation of a clear decision is not doubtful, whatever words it uses.
        if key in groups:
            groups[key].append(edition)
        else:
            doubtful.append(edition.path)
    found = [
        Found(key, tuple(sorted(e, key=lambda x: (x.language != "base", x.language)))) for key, e in groups.items()
    ]
    return Discovery(sorted(found, key=lambda x: x.key), doubtful)
