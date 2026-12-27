"""Where a decision counts: a place, from everything down to a path, and a set of disciplines."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from fnmatch import fnmatchcase

# From the widest to the narrowest. The level proposed for each is its reach.
WHERE = {"everything": 5, "area": 4, "project": 3, "repository": 2, "path": 1}
DISCIPLINES = (
    "code",
    "architecture",
    "data",
    "security",
    "devops",
    "mobile",
    "frontend",
    "backend",
    "ai",
    "integration",
    "business",
)


@dataclass(frozen=True)
class Place:
    """Where a file is. An empty set of disciplines means that nobody said."""

    source: str
    area: str | None = None
    project: str | None = None
    path: str = ""
    disciplines: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Scope:
    """`at` names the area, the project, the repository id, or `<repository id>:<pattern>`. No discipline means all."""

    where: str
    at: str = ""
    disciplines: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        if self.where not in WHERE:
            raise ValueError(f"scope must be one of: {', '.join(WHERE)}")
        if self.where != "everything" and not self.at:
            raise ValueError(f"a scope of one {self.where} must name it")

    @property
    def level(self) -> int:
        return WHERE[self.where]


def _matches(pattern: str, path: str) -> bool:
    """`src/data/**` covers everything below; `*.sql` covers the name anywhere."""
    if pattern.endswith("/**"):
        return path.startswith(pattern[:-2]) or path == pattern[:-3]
    return fnmatchcase(path, pattern) or ("/" not in pattern and fnmatchcase(path.rsplit("/", 1)[-1], pattern))


def covers(scope: Scope, place: Place) -> bool:
    """The place part only."""
    if scope.where == "everything":
        return True
    if scope.where == "path":
        source, _, pattern = scope.at.partition(":")
        return source == place.source and _matches(pattern, place.path)
    return scope.at == {"area": place.area, "project": place.project, "repository": place.source}[scope.where]


def applies(scope: Scope, place: Place) -> bool:
    """Unknown disciplines count as a match: showing one decision too many is safer than hiding one."""
    known = scope.disciplines and place.disciplines
    return covers(scope, place) and (not known or bool(scope.disciplines & place.disciplines))


def inside(child: Scope, parent: Scope, home: Place) -> bool:
    """A narrower decision must stay inside the wider one. `home` is where the child lives."""
    if child.level > parent.level:
        return False
    if parent.disciplines and not (child.disciplines and child.disciplines <= parent.disciplines):
        return False
    if child.level == parent.level:
        return child.at == parent.at
    return covers(parent, home)


def disciplines(names: Iterable[str], known: Iterable[str] = DISCIPLINES) -> frozenset[str]:
    chosen = frozenset(name.strip().lower() for name in names if name.strip())
    if unknown := chosen - set(known):
        raise ValueError(f"unknown discipline: {', '.join(sorted(unknown))}; use {', '.join(known)}")
    return chosen
