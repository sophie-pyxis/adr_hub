"""One invented year of an invented bank, written through the real use cases.

What it does: reads sample.json and plays its steps with a clock that jumps from date to date.
Who calls it: __main__.py on the first run, demo.py for the static page, and the tests.
What it returns: nothing; the store is filled with 12 records and 5 releases.

    sample.json -> set the clock -> AdrHub.propose / add_evidence / relate / decide / add_release

The texts hold words with accents, such as façade and São Paulo, because version 2 could not find them.
The trap of the story: a rule approved on 23 March counts only from 13 April, and a release goes out in between.
"""

# Lets annotations use modern forms on every supported version.
from __future__ import annotations

# The story is a data file, so a person can change it without touching code.
import json

# The dates of the story.
from datetime import UTC, datetime

# Paths work the same on all systems.
from pathlib import Path

# Each step has other fields, so the values are checked by the use cases and not here.
from typing import Any

# Kinds and states of the domain.
from .domain import Kind, Status

# The same use cases that the API calls, so the sample obeys every rule.
from .service import AdrHub

# The file to fill.
from .store import Store

# It travels inside the package.
STORY = Path(__file__).with_name("sample.json")


# Reads better than a long datetime call.
def day(text: str) -> datetime:
    """Turn 2026-04-13 into midnight of that day in UTC."""
    # UTC everywhere, as in the database.
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


# The clock of the story: it says what it is told to say.
class StoryClock:
    """A clock that a script can move."""

    # Any start works, because every step sets the time.
    now = day("2026-01-01")

    # AdrHub calls the clock as a function.
    def __call__(self) -> datetime:
        """Return the moment of the current step."""
        # The step has set it.
        return self.now


# The steps are in the order of the dates, because the history accepts no step back.
def seed(store: Store) -> None:
    """Fill an empty store with the story."""
    # The hub lives in the story while it runs.
    clock = StoryClock()
    # The real use cases with the clock of the story.
    hub = AdrHub(store, clock)
    # Accents need UTF-8 on Windows too.
    for step in json.loads(STORY.read_text(encoding="utf-8")):
        # Jump to the day.
        clock.now = day(step["on"])
        # One step is one transaction, exactly as in real use.
        play(hub, step, clock.now)


# Each word in the field "do" leads to one use case.
def play(hub: AdrHub, step: dict[str, Any], now: datetime) -> None:
    """Do one step of the story."""
    # The person of the step, who must obey the rules like everybody.
    who = step["who"]
    # The field decides which other fields exist.
    match step["do"]:
        # A new decision, question or evidence.
        case "propose":
            # Only decisions have a level, so get() may return nothing.
            hub.propose(who, Kind(step["kind"]), step["title"], step["sections"], step.get("level"))
        # A proof for a decision.
        case "evidence":
            # Level 4 cannot be accepted without this line.
            hub.add_evidence(who, step["number"], step["to"])
        # A line without effect on the rules.
        case "relate":
            # It joins a decision to its question or to a neighbour.
            hub.relate(who, step["number"], step["to"])
        # The second person speaks.
        case "decide":
            # Without a start date an acceptance counts at once.
            start = day(step["effective_from"]) if "effective_from" in step else None
            # Accepted, rejected or superseded.
            hub.decide(who, step["number"], Status(step["status"]), step["reason"], step.get("replaced_by"), start)
        # Something reached production on this day.
        case "release":
            # In real life the deployment pipeline would send this.
            hub.add_release(who, step["name"], now)
        # A typing mistake in the file would be lost in silence.
        case other:
            # Stop with the word that nobody understands.
            raise ValueError(f"unknown step in the story: {other}")
