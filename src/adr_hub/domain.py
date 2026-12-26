"""The governance rules, as plain data and small checks.

What it does: says what a decision must contain and which change of status is allowed.
Who calls it: service.py, before anything is written.
What it returns: nothing when the rule holds; `RuleBroken` with a clear sentence when it does not.

    proposed --second person--> accepted --replacement accepted--> superseded
        |
        +--> rejected                  (closed records never open again)
"""

# Lets a class name another one that is defined later.
from __future__ import annotations

# Dataclasses give typed records without extra code.
from dataclasses import dataclass

# Text enums travel through JSON and SQL as plain words.
from enum import StrEnum


# The three things that the hub keeps.
class Kind(StrEnum):
    """What a record is."""

    # An architecture decision record: a choice with its reasons.
    ADR = "adr"
    # A request for comments: a question that is still open.
    RFC = "rfc"
    # A test, a measure or an audit that supports a decision.
    EVIDENCE = "evidence"


# The status is never stored; it is read from the last closing event.
class Status(StrEnum):
    """Where a record is in its life."""

    # Written, and waiting for a second person.
    PROPOSED = "proposed"
    # Approved; it may still wait for its start date.
    ACCEPTED = "accepted"
    # Refused; kept because the reason is useful later.
    REJECTED = "rejected"
    # Replaced by another accepted record.
    SUPERSEDED = "superseded"


# Order matters: each role may do everything that the one before it may do.
class Role(StrEnum):
    """What a person may do."""

    # Can read and search.
    READER = "reader"
    # Can also propose and link.
    AUTHOR = "author"
    # Can also accept, reject and supersede.
    APPROVER = "approver"


# Names of the events that are not a change of status.
PROPOSED, EVIDENCE_LINKED, RELATED = "proposed", "evidence linked", "related"

# Level 1 is a choice inside one team. Level 5 is a principle for the whole organisation.
LEVELS = range(1, 6)
# Every decision answers these three questions.
BASE_SECTIONS = ("context", "decision", "consequences")
# A wider reach asks for more proof: options from level 3, cost and privacy from level 4.
SECTIONS_FROM_LEVEL = {3: ("options",), 4: ("cost", "privacy")}
# From this level a decision needs linked evidence before it is accepted.
EVIDENCE_FROM_LEVEL = 4

# The whole life of a record in one table; an empty set means closed for ever.
TRANSITIONS: dict[Status, set[Status]] = {
    # A proposal can go two ways.
    Status.PROPOSED: {Status.ACCEPTED, Status.REJECTED},
    # An accepted record can only be replaced, never withdrawn in silence.
    Status.ACCEPTED: {Status.SUPERSEDED},
    # A refused idea comes back as a new record.
    Status.REJECTED: set(),
    # This empty set is also what makes a cycle of replacements impossible.
    Status.SUPERSEDED: set(),
}


# A named error lets the API answer 409 and not 500.
class RuleBroken(ValueError):
    """The request is well formed, but a governance rule refuses it."""


# One line of the history. Frozen, because history does not change.
@dataclass(frozen=True)
class Event:
    """Something that happened to a record."""

    # Position in the history of the whole hub.
    id: int
    # When the hub recorded it, in UTC.
    at: str
    # Who did it, taken from the access key.
    actor: str
    # What happened: a status or a link.
    action: str
    # Why, in the words of the person.
    reason: str
    # The other record, when the event joins two.
    target: str | None
    # When the change starts to count, which can be later than `at`.
    effective_from: str | None
    # Fingerprint of this event and of everything before it.
    hash: str


# A link is one line of the decision graph.
@dataclass(frozen=True)
class Link:
    """A relation between two records."""

    # The record that supports, replaces or relates.
    source: str
    # One of: supports, supersedes, relates to.
    relation: str
    # The record on the other end.
    target: str


# The shape that the API returns.
@dataclass(frozen=True)
class Record:
    """A record with the state that follows from its history."""

    # For example ADR-L3-0002: kind, level and a number that is never used twice.
    number: str
    # Decision, question or evidence.
    kind: Kind
    # Reach of a decision, or nothing for the other kinds.
    level: int | None
    # One line that names the choice.
    title: str
    # Name and text of each section.
    sections: dict[str, str]
    # The person who proposed it.
    author: str
    # When it was proposed.
    created_at: str
    # Read from the events, not stored.
    status: Status
    # Start of the period in which it counts, included.
    effective_from: str | None
    # End of that period, not included.
    effective_until: str | None
    # Every relation that touches this record.
    links: tuple[Link, ...]
    # The full history, oldest first.
    events: tuple[Event, ...]


# The rule is data above and one short function here.
def required_sections(kind: Kind, level: int | None) -> tuple[str, ...]:
    """Return the names of the sections that this record must fill."""
    # Questions and evidence only need to say what they are about.
    if kind is not Kind.ADR or level is None:
        # One section keeps the cost of writing evidence low.
        return ("context",)
    # Collect the extra sections of this level and of the ones below.
    extra = [name for start, names in SECTIONS_FROM_LEVEL.items() if level >= start for name in names]
    # Base sections come first, in the order in which people read them.
    return (*BASE_SECTIONS, *extra)


# Called before a number is taken, so a refused proposal leaves no gap.
def check_content(kind: Kind, level: int | None, sections: dict[str, str]) -> None:
    """Refuse a record with a wrong level or with empty sections."""
    # Only decisions have a level, and they always have one.
    if (kind is Kind.ADR) != (level is not None):
        # The sentence reaches the person through the API.
        raise RuleBroken("an ADR needs a level from 1 to 5, and other records have none")
    # A level outside the scale has no rules, so it cannot be judged.
    if level is not None and level not in LEVELS:
        # Say the scale, so the next attempt works.
        raise RuleBroken("the level must be between 1 and 5")
    # Spaces do not count as an answer.
    empty = [name for name in required_sections(kind, level) if not sections.get(name, "").strip()]
    # All missing names together save the person several attempts.
    if empty:
        # The names are the same as the keys of the request.
        raise RuleBroken(f"missing sections: {', '.join(empty)}")


# Approval is a rule about people, so it receives the people.
def check_transition(record: Record, target: Status, actor: str, evidence: int) -> None:
    """Refuse a change of status that the life of a record does not allow."""
    # The table above is the only source of allowed changes.
    if target not in TRANSITIONS[record.status]:
        # Both words help the person to see what happened in between.
        raise RuleBroken(f"'{record.status}' cannot become '{target}'")
    # The two extra rules are about approval only.
    if target is Status.ACCEPTED:
        # The second person is the heart of the governance.
        if record.author == actor:
            # Even an approver needs somebody else.
            raise RuleBroken("the author cannot accept their own record")
        # A wide decision without proof is an opinion.
        if (record.level or 0) >= EVIDENCE_FROM_LEVEL and not evidence:
            # Rejected evidence was already left out of the count.
            raise RuleBroken(f"level {record.level} needs linked evidence before acceptance")


# Replacing a decision has its own rules, because two records take part.
def check_replacement(old: Record, new: Record, actor: str) -> None:
    """Refuse a replacement that would weaken or confuse the old decision."""
    # A record that ends itself would leave nothing in force.
    if old.number == new.number:
        # This is also the shortest possible cycle.
        raise RuleBroken("a record cannot replace itself")
    # Only an approved record of the same kind can take the place.
    if new.status is not Status.ACCEPTED or new.kind is not old.kind:
        # Otherwise a draft could switch off a rule.
        raise RuleBroken("the replacement must be an accepted record of the same kind")
    # A team choice must not overrule a principle of the organisation.
    if (new.level or 0) < (old.level or 0):
        # The higher number means the wider reach.
        raise RuleBroken("a lower level cannot replace a higher one")
    # The author of the new record has an interest in retiring the old one.
    if new.author == actor:
        # The second person rule must hold for both halves of the change.
        raise RuleBroken("the author of the replacement cannot retire the old record")
