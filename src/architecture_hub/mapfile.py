"""`.adr-hub/map`: the confirmed facts of one repository, one per line, made for Git and for LLMs."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

PATH = ".adr-hub/map"


@dataclass(frozen=True)
class Mapped:
    """One decision as the map shows it. `governs` holds `path` or `path#symbol`."""

    id: str
    number: str
    path: str
    revision: str
    status: str
    editions: tuple[str, ...] = ()
    governs: tuple[str, ...] = ()
    partly: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class RepoMap:
    repo: str
    commit: str
    area: str | None = None
    project: str | None = None
    disciplines: tuple[str, ...] = ()
    decisions: tuple[Mapped, ...] = ()
    paths: tuple[tuple[str, tuple[str, ...]], ...] = field(default=())


def _q(text: str) -> str:
    """Spaces would split a word, so they travel as %20."""
    return re.sub(r"[%\s\"]", lambda m: f"%{ord(m.group()):02X}", text)


def _u(text: str) -> str:
    return re.sub(r"%([0-9A-F]{2})", lambda m: chr(int(m.group(1), 16)), text)


def render(m: RepoMap) -> str:
    head = [f"#map/1 repo={m.repo} commit={m.commit}"]
    head += [f"{name}={_q(value)}" for name, value in (("area", m.area), ("project", m.project)) if value]
    if m.disciplines:
        head.append("disciplines=" + ",".join(sorted(m.disciplines)))
    lines = [" ".join(head)]
    for d in sorted(m.decisions, key=lambda d: (d.path, d.id)):
        lines.append(
            " ".join(
                [d.id, d.number or "-", _q(d.path), d.revision, d.status, *(f"ed={_q(e)}" for e in sorted(d.editions))]
            )
        )
        lines += [f"  governs {_q(g)}" for g in sorted(d.governs)]
        lines += [f"  replaces-part {other} {_q(part)}" for other, part in sorted(d.partly)]
    lines += [f"path {_q(p)} disciplines={','.join(sorted(ds))}" for p, ds in sorted(m.paths)]
    return "\n".join(lines) + "\n"


def parse(text: str) -> RepoMap:
    lines = [line for line in text.replace("\r\n", "\n").split("\n") if line.strip()]
    if not lines or not lines[0].startswith("#map/1 "):
        raise ValueError("this is not a map of version 1")
    if any(line.startswith(("<<<<<<<", "=======", ">>>>>>>")) for line in lines):
        raise ValueError("the map has an open merge conflict")
    head = dict(word.split("=", 1) for word in lines[0].split()[1:])
    decisions: list[Mapped] = []
    paths = []
    for line in lines[1:]:
        words = line.split()
        if words[0] == "governs" and decisions:
            last = decisions[-1]
            decisions[-1] = Mapped(**{**last.__dict__, "governs": (*last.governs, _u(words[1]))})
        elif words[0] == "replaces-part" and decisions:
            last = decisions[-1]
            decisions[-1] = Mapped(**{**last.__dict__, "partly": (*last.partly, (words[1], _u(words[2])))})
        elif words[0] == "path":
            paths.append((_u(words[1]), tuple(words[2].removeprefix("disciplines=").split(","))))
        else:
            identity, number, path, revision, status, *rest = words
            editions = tuple(_u(w.removeprefix("ed=")) for w in rest)
            decisions.append(Mapped(identity, "" if number == "-" else number, _u(path), revision, status, editions))
    chosen = tuple(d for d in head.get("disciplines", "").split(",") if d)
    area, project = (_u(head[k]) if k in head else None for k in ("area", "project"))
    return RepoMap(head["repo"], head["commit"], area, project, chosen, tuple(decisions), tuple(paths))
