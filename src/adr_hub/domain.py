"""Governance rules as plain data. Nothing here knows about HTTP or storage."""

from __future__ import annotations

from enum import StrEnum


class Kind(StrEnum):
    ADR = "adr"
    RFC = "rfc"
    EVIDENCE = "evidence"


class Status(StrEnum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


class Role(StrEnum):
    READER = "reader"
    AUTHOR = "author"
    APPROVER = "approver"


# Level 1 is a choice inside one team. Level 5 is a principle for the whole organisation.
LEVELS = range(1, 6)
BASE_SECTIONS = ("context", "decision", "consequences")
SECTIONS_FROM_LEVEL = {3: ("options",), 4: ("cost", "privacy")}
EVIDENCE_FROM_LEVEL = 4

TRANSITIONS = {
    Status.PROPOSED: {Status.ACCEPTED, Status.REJECTED},
    Status.ACCEPTED: {Status.SUPERSEDED},
    Status.REJECTED: set(),
    Status.SUPERSEDED: set(),
}


class RuleBroken(ValueError):
    """The request is well formed but the governance rules refuse it."""


def required_sections(kind: Kind, level: int | None) -> tuple[str, ...]:
    if kind is not Kind.ADR:
        return ("context",)
    extra = [s for start, names in SECTIONS_FROM_LEVEL.items() if level >= start for s in names]
    return (*BASE_SECTIONS, *extra)


def check_content(kind: Kind, level: int | None, sections: dict[str, str]) -> None:
    if (kind is Kind.ADR) != (level is not None):
        raise RuleBroken("an ADR needs a level from 1 to 5, and other records have none")
    if level is not None and level not in LEVELS:
        raise RuleBroken("the level must be between 1 and 5")
    empty = [s for s in required_sections(kind, level) if not sections.get(s, "").strip()]
    if empty:
        raise RuleBroken(f"missing sections: {', '.join(empty)}")


def check_transition(record: dict, target: Status, author: str, evidence: int) -> None:
    current = Status(record["status"])
    if target not in TRANSITIONS[current]:
        raise RuleBroken(f"'{current}' cannot become '{target}'")
    if target is Status.ACCEPTED:
        if record["author"] == author:
            raise RuleBroken("the author cannot accept their own record")
        if (record["level"] or 0) >= EVIDENCE_FROM_LEVEL and not evidence:
            raise RuleBroken(f"level {record['level']} needs linked evidence before acceptance")
