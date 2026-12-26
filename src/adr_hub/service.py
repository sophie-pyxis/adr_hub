"""The use cases: propose, link, decide, release, and ask what was in force.

What it does: joins the rules of domain.py with one transaction of store.py.
Who calls it: api.py for people, sample.py for the example data, and the tests.
What it returns: records and lists; `RuleBroken`, `NotFound` or `Busy` when it cannot.

    api.py -> AdrHub.decide() -> transaction( read -> check rules -> append event ) -> Record
"""

# Lets a class name another one that is defined later.
from __future__ import annotations

# The clock is a function that a test can replace.
from collections.abc import Callable

# All moments are in UTC.
from datetime import UTC, datetime

# The type of an open connection.
from sqlite3 import Connection

# Storage functions keep the short name `db_`, because `db` is the open connection.
from . import store as db_

# The rules, the words of the history and the record shapes.
from .domain import (
    EVIDENCE_LINKED,  # name of an event
    PROPOSED,  # name of an event
    RELATED,  # name of an event
    Kind,  # decision, question or evidence
    Record,  # what most use cases return
    RuleBroken,  # the answer "no" with a reason
    Status,  # where a record is in its life
    check_content,  # rule about the text
    check_replacement,  # rule about two records
    check_transition,  # rule about the change of status
)

# The drawing is a pure calculation, apart from storage.
from .sky import Sky, sky

# The file with the data.
from .store import Store

# Protects the export against text that imitates our headings.
from .text import quote


# The API turns this into 404.
class NotFound(LookupError):
    """No record or release has this name."""


# Text order equals time order only when every moment is written in the same way.
def stamp(moment: datetime) -> str:
    """Write a moment in UTC with a fixed width."""
    # A moment without a zone means different things on different computers.
    if moment.tzinfo is None:
        # Guessing the zone would move a decision by hours.
        raise RuleBroken("give the time zone, for example 2026-04-13T00:00:00Z")
    # Always six digits after the second, or "10:00" would sort after "10:00.5".
    return moment.astimezone(UTC).isoformat(timespec="microseconds")


# One object serves all requests, because it holds no state of its own.
class AdrHub:
    """The hub as a set of use cases, each in one transaction."""

    # The clock is a parameter, so a test can live on any day.
    def __init__(self, store: Store, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        """Join a database file and a clock."""
        # Where the facts are kept.
        self.store = store
        # What "now" means.
        self.clock = clock

    # The first step in the life of a record.
    def propose(
        # The hub itself.
        self,
        # The person behind the key.
        actor: str,
        # Decision, question or evidence.
        kind: Kind,
        # One line that names the choice.
        title: str,
        # Name and text of each section.
        sections: dict[str, str],
        # Reach, only for decisions.
        level: int | None,
        # A word chosen by the client that makes a retry safe.
        request_key: str | None = None,
    ) -> Record:
        """Write a proposal and give it a number; the same request key gives the same record."""
        # A refused proposal must not take a number.
        check_content(kind, level, sections)
        # The prefix says kind and level at a glance.
        prefix = f"ADR-L{level}" if kind is Kind.ADR else kind.upper()
        # Number, record, search text and event are written together or not at all.
        with self.store.transaction() as db:
            # Look for the first attempt, if this is a retry.
            earlier = db.execute(
                # The author is part of the key, so nobody meets the key of somebody else.
                "SELECT number FROM record WHERE author = ? AND request_key = ?",
                # An empty key never matches, because SQL treats NULL as unknown.
                (actor, request_key),
                # The unique rule allows one row at most.
            ).fetchone()
            # The first attempt worked, and only its answer was lost.
            if earlier:
                # Give the same answer again.
                first = self._read(db, earlier["number"])
                # A key used twice for different texts is a mistake of the client.
                if (first.kind, first.level, first.title, first.sections) != (kind, level, title, sections):
                    # Silence would lose the second text.
                    raise RuleBroken("this idempotency key was already used for another proposal")
                # No second number, no second event.
                return first
            # One moment for the record and for its event.
            at = stamp(self.clock())
            # The lock is already ours, so this number is unique.
            number = db_.next_number(db, prefix)
            # The columns of the table; sections travel apart, because they are also indexed.
            row: dict[str, object] = {"number": number, "kind": kind, "level": level, "title": title}
            # The second half of the columns.
            row |= {"author": actor, "created_at": at, "request_key": request_key}
            # Record and search text.
            db_.insert(db, row, sections)
            # The history starts here.
            db_.add_event(db, number, at, actor, PROPOSED)
            # Read back, so the answer is what the file holds.
            return self._read(db, number)

    # Evidence points to a decision or to a question.
    def add_evidence(self, actor: str, number: str, evidence: str) -> Record:
        """Link an evidence record to the record that it supports."""
        # Check and write under the same lock.
        with self.store.transaction() as db:
            # Both must exist.
            record, proof = self._read(db, number), self._read(db, evidence)
            # Only evidence can support.
            if proof.kind is not Kind.EVIDENCE:
                # The number in the message shows which one is wrong.
                raise RuleBroken(f"{evidence} is not an evidence record")
            # Evidence that supports evidence could go round in a circle.
            if record.kind is Kind.EVIDENCE:
                # Lines go from evidence to decisions, never back.
                raise RuleBroken("evidence supports decisions and questions, not other evidence")
            # A test that was refused proves nothing.
            if proof.status in (Status.REJECTED, Status.SUPERSEDED):
                # The person must bring a better one.
                raise RuleBroken(f"{evidence} is {proof.status} and supports nothing")
            # The same link twice is one fact, so it is one event.
            if all(link.source != evidence for link in record.links):
                # The graph reads this event as a line.
                db_.add_event(db, number, stamp(self.clock()), actor, EVIDENCE_LINKED, target=evidence)
            # The record with its new link.
            return self._read(db, number)

    # A soft line in the graph: useful for reading, without effect on the rules.
    def relate(self, actor: str, number: str, other: str) -> Record:
        """Say that two records belong to the same conversation."""
        # A line from a record to itself says nothing.
        if number == other:
            # The drawing could not show it either.
            raise RuleBroken("a record cannot relate to itself")
        # Check and write under the same lock.
        with self.store.transaction() as db:
            # Both must exist.
            record = self._read(db, number)
            # Raises when the other one is missing.
            self._read(db, other)
            # The relation has no direction, so both orders count as the same line.
            known = any(link.relation == "relates to" and other in (link.source, link.target) for link in record.links)
            # A repeated request changes nothing.
            if not known:
                # The graph reads this event as a line.
                db_.add_event(db, number, stamp(self.clock()), actor, RELATED, target=other)
            # The record with its new link.
            return self._read(db, number)

    # The step where the second person speaks.
    def decide(
        # The hub itself.
        self,
        # The person behind the key.
        actor: str,
        # The record to change.
        number: str,
        # Accepted, rejected or superseded.
        status: Status,
        # Why, for the reader of next year.
        reason: str,
        # The new record, only when the old one is superseded.
        replaced_by: str | None = None,
        # When an acceptance starts to count; the default is now.
        effective_from: datetime | None = None,
    ) -> Record:
        """Accept, reject or supersede a record."""
        # A decision without a reason is the problem that this project solves.
        if not reason.strip():
            # The same rule for all three answers.
            raise RuleBroken("a decision needs a reason")
        # The two values only make sense together.
        if (status is Status.SUPERSEDED) != (replaced_by is not None):
            # Both mistakes get the same sentence.
            raise RuleBroken("'replaced_by' is required to supersede a record, and only then")
        # The end of a decision comes from its replacement, never from the request.
        if effective_from is not None and status is not Status.ACCEPTED:
            # A free date here could open a gap with no decision in force.
            raise RuleBroken("'effective_from' belongs to an acceptance only")
        # From here to the end nobody else can write.
        with self.store.transaction() as db:
            # The record as it is now, not as the client saw it.
            record = self._read(db, number)
            # One moment for all checks.
            at = stamp(self.clock())
            # Evidence may have been rejected after it was linked, so its status is read again.
            evidence = [self._read(db, link.source) for link in record.links if link.relation == "supports"]
            # Count only what still stands.
            valid = sum(proof.status not in (Status.REJECTED, Status.SUPERSEDED) for proof in evidence)
            # The rules about status and people.
            check_transition(record, status, actor, valid)
            # A rejection has no period.
            start: str | None = None
            # An acceptance opens the period.
            if status is Status.ACCEPTED:
                # Without a date it counts from now.
                start = stamp(effective_from) if effective_from else at
                # A past date would say that people followed a rule that nobody had approved.
                if start < at:
                    # Approval first, effect later.
                    raise RuleBroken("a decision cannot take effect before it is approved")
            # A replacement closes the period.
            if replaced_by is not None:
                # The new record, under the same lock.
                new = self._read(db, replaced_by)
                # The rules about the two records.
                check_replacement(record, new, actor)
                # The old one ends when the new one starts, or now when that day has passed.
                start = max(at, new.effective_from or at)
            # One event says it all; status, period and graph follow from it.
            db_.add_event(db, number, at, actor, status, reason, replaced_by, start)
            # The record in its new state.
            return self._read(db, number)

    # Reads take no lock, so they never wait for a writer.
    def read(self, number: str) -> Record:
        """Return one record with its links and history."""
        # A read transaction sees one consistent moment.
        with self.store.transaction(write=False) as db:
            # Raises NotFound when it is missing.
            return self._read(db, number)

    # The search box of the page.
    def search(self, text: str = "", status: Status | None = None, limit: int = 50) -> list[dict[str, object]]:
        """Find records by words, with or without accents."""
        # A snapshot is enough.
        with self.store.transaction(write=False) as db:
            # The query is made safe inside.
            return db_.search(db, text, status, limit)

    # A release is the bridge between the archive and production.
    def add_release(self, actor: str, name: str, deployed_at: datetime) -> list[dict[str, object]]:
        """Record what went to production and when."""
        # Check and write under the same lock.
        with self.store.transaction() as db:
            # The new facts.
            deployed, at = stamp(deployed_at), stamp(self.clock())
            # A plan is not a fact.
            if deployed > at:
                # The person comes back after the deployment.
                raise RuleBroken("a release is recorded after it reaches production")
            # The table refuses a second row, but a sentence is kinder than an error.
            if any(row["name"] == name for row in db_.releases(db)):
                # A changed date would change the answers of the past.
                raise RuleBroken(f"release '{name}' is already recorded")
            # Four values for the four columns.
            db.execute("INSERT INTO release VALUES (?, ?, ?, ?)", (name, deployed, actor, at))
            # The full list, ready for the page.
            return db_.releases(db)

    # The selector of the page.
    def releases(self) -> list[dict[str, object]]:
        """Return all releases, oldest first."""
        # A snapshot is enough.
        with self.store.transaction(write=False) as db:
            # In order of deployment.
            return db_.releases(db)

    # The question that gives the project its name.
    def in_force(
        # The hub itself.
        self,
        # The moment of the question; the default is now.
        at: datetime | None = None,
        # A release, instead of a moment.
        release: str | None = None,
        # What the hub knew by then; the default is everything.
        known_at: datetime | None = None,
    ) -> dict[str, object]:
        """Return the decisions that counted at a moment or when a release was deployed."""
        # Two questions at once have no single answer.
        if at is not None and release is not None:
            # The person chooses one.
            raise RuleBroken("give a moment or a release, not both")
        # One snapshot for the release and for the decisions.
        with self.store.transaction(write=False) as db:
            # Now is the most common question.
            now = stamp(self.clock())
            # The moment in the form of the database.
            moment = stamp(at) if at else now
            # A release stands for the moment of its deployment.
            if release is not None:
                # Look for the name.
                found = [str(row["deployed_at"]) for row in db_.releases(db) if row["name"] == release]
                # A wrong name must not look like "no decisions".
                if not found:
                    # The API answers 404.
                    raise NotFound(release)
                # The name is unique, so there is one.
                moment = found[0]
            # Without a second date, use all that is known today.
            known = stamp(known_at) if known_at else now
            # The moment goes back too, so nobody misreads the answer.
            return {"at": moment, "known_at": known, "decisions": db_.in_force(db, moment, known)}

    # The page draws what this returns.
    def graph(self) -> Sky:
        """Return every record as a star, and every link as a line."""
        # One snapshot, or a line could point to a star that is not there.
        with self.store.transaction(write=False) as db:
            # The columns that the drawing needs.
            rows = db.execute(
                # Oldest first, which fixes the order of the lanes.
                "SELECT number, kind, title, status, created_at, effective_from, effective_until "
                # The view calculates status and period.
                "FROM state ORDER BY created_at, number"
            )
            # The layout is a pure function.
            return sky([dict(row) for row in rows], db_.links(db))

    # A person can read this without the hub.
    def markdown(self, number: str) -> str:
        """Return a record as a Markdown document."""
        # One consistent snapshot.
        record = self.read(number)
        # Only decisions have a level.
        level = f" | **Level:** {record.level}" if record.level else ""
        # An accepted record says from when it counts.
        period = f" | **In force from:** {record.effective_from[:10]}" if record.effective_from else ""
        # A replaced one also says until when.
        period += f" until {record.effective_until[:10]}" if record.effective_until else ""
        # The title was checked to be one line when it came in.
        lines = [
            # Number and title, as people cite it.
            f"# {record.number}: {record.title}",
            # The state in one line.
            f"**Status:** {record.status}{level} | **Author:** {record.author}{period}",
        ]
        # The sections in the order in which they were written.
        for name, text in record.sections.items():
            # The heading is ours, and the text is quoted, so it cannot add a false heading.
            lines += [f"## {name.replace('_', ' ').capitalize()}", quote(text)]
        # The title of an empty list would only confuse.
        if record.links:
            # One line per relation.
            lines += ["## Links", "\n".join(f"- {x.source} {x.relation} {x.target}" for x in record.links)]
        # Collect the lines of the history.
        history: list[str] = []
        # The oldest event opens the story.
        for event in record.events:
            # A reason on several lines would break the list.
            why = " ".join(event.reason.split()) or event.target or ""
            # Date, action, person and reason.
            history.append(f"- {event.at[:10]}: {event.action} by {event.actor}" + (f" ({why})" if why else ""))
        # The history closes the document.
        lines += ["## History", "\n".join(history)]
        # Blank lines between the blocks, as Markdown expects.
        return "\n\n".join(lines) + "\n"

    # Every use case needs "read or say that it is missing".
    @staticmethod
    # The connection belongs to the transaction of the caller.
    def _read(db: Connection, number: str) -> Record:
        """Return a record, or raise when no record has this number."""
        # Nothing means missing.
        record = db_.fetch(db, number)
        # An empty answer would fail later, in a place that is hard to understand.
        if record is None:
            # The number goes into the message.
            raise NotFound(number)
        # The caller can trust that it exists.
        return record
