"""Prove the answer to the main question: which decision was in force?

What it does: moves the clock of the hub and asks about the past, the present and the future.
Who calls it: pytest, on every push.
What it returns: nothing; a failed assertion stops the CI.

    approved 23 March ----- in force 13 April ----- replaced 21 September
              ^ newest paper        ^ rule that counts
"""

# Lets annotations use modern forms on every supported version.
from __future__ import annotations

# Dates of the questions.
from datetime import UTC, datetime, timedelta

# Paths work the same on all systems.
from pathlib import Path

# The test framework.
import pytest

# The type of the client.
from fastapi.testclient import TestClient

# Kinds and states of the domain.
from adr_hub.domain import Kind, RuleBroken, Status

# The invented year and its clock.
from adr_hub.sample import StoryClock, day, seed

# The use cases.
from adr_hub.service import AdrHub

# The file behind the invented year.
from adr_hub.store import Store

# Helpers shared by the tests.
from conftest import BASIC, accept, adr, get, post


# The invented year in a new file.
@pytest.fixture
def year(tmp_path: Path) -> AdrHub:
    """Return a hub with the sample decisions."""
    # A file of its own.
    store = Store(tmp_path / "year.db")
    # Twelve records and five releases.
    seed(store)
    # The normal clock is fine, because the questions carry dates.
    return AdrHub(store)


# Only the numbers matter in these tests.
def numbers(answer: dict[str, object]) -> list[str]:
    """Return the numbers of an answer."""
    # The service always returns a list here.
    decisions = answer["decisions"]
    # The type checker needs to hear it too.
    assert isinstance(decisions, list)
    # In the order of the numbers.
    return [row["number"] for row in decisions]


# The trap of the case.
def test_the_newest_document_is_not_the_rule_in_force(year: AdrHub) -> None:
    """Release 1.5.0 went out after the approval and before the start of the new rule."""
    # What counted on the day of the release.
    found = numbers(year.in_force(release="app 1.5.0"))
    # The old rule is there, and the approved new one is not.
    assert "ADR-L2-0001" in found and "ADR-L2-0002" not in found


# The start is included and the end is not, so there is always exactly one rule.
def test_the_change_happens_in_one_instant(year: AdrHub) -> None:
    """One microsecond separates the old rule from the new one."""
    # The first instant of the new rule.
    start = day("2026-04-13")
    # Both sides of the border.
    before, after = (
        # The same question on both sides of the border.
        numbers(year.in_force(moment))
        for moment in (start - timedelta(microseconds=1), start)  # last old instant, first new instant
    )
    # The old rule ends exactly here.
    assert "ADR-L2-0001" in before and "ADR-L2-0002" not in before
    # And the new one starts, with no gap and no overlap.
    assert "ADR-L2-0002" in after and "ADR-L2-0001" not in after


# Only decisions are in force; a question or a refused idea never is.
def test_every_day_has_one_account_rule(year: AdrHub) -> None:
    """From the first rule to the end of the year, exactly one account rule counts."""
    # The three versions of the same rule.
    chain = {"ADR-L2-0001", "ADR-L2-0002", "ADR-L2-0004"}
    # Every day from 9 February to 31 December.
    for n in range(326):
        # What counted at midnight.
        found = numbers(year.in_force(day("2026-02-09") + timedelta(days=n)))
        # One version, never zero and never two.
        assert len(chain & set(found)) == 1
        # Other kinds and refused ideas stay out.
        assert not {"RFC-0001", "EVIDENCE-0001", "ADR-L2-0003", "ADR-L3-0003"} & set(found)


# The second time axis: what did the hub know then?
def test_the_past_can_be_asked_with_the_knowledge_of_the_past(year: AdrHub) -> None:
    """In early March nobody knew that the first rule would end in April."""
    # The same moment, asked with the knowledge of 10 March.
    old = year.in_force(day("2026-05-01"), known_at=day("2026-03-10"))
    # By then the plan was to keep the first rule for ever.
    assert "ADR-L2-0001" in numbers(old)
    # With all that is known today the answer is the second rule.
    assert "ADR-L2-0002" in numbers(year.in_force(day("2026-05-01")))


# The first promise of the project: replacing changes the graph, not the history.
def test_superseding_adds_and_never_edits(year: AdrHub) -> None:
    """After a new replacement, every old event is still the same, seal included."""
    # The history before.
    before = year.read("ADR-L2-0004").events
    # A new version of the rule.
    new = year.propose("ana", Kind.ADR, "Send a message when the account is ready", BASIC, 2).number
    # Approved, and in force at once.
    year.decide("bia", new, Status.ACCEPTED, "ok")
    # It replaces the current rule.
    after = year.decide("bia", "ADR-L2-0004", Status.SUPERSEDED, "better", new).events
    # The old events are the first part of the new history, letter by letter.
    assert after[: len(before)] == before and len(after) == len(before) + 1


# People cannot follow a rule that nobody had approved.
def test_a_decision_cannot_start_in_the_past(client: TestClient) -> None:
    """The start date may be today or later, never earlier."""
    # A proposal that nobody has approved yet.
    number = adr(client).json()["number"]
    # A date that has passed.
    late = accept(client, number, effective_from="2020-01-01T00:00:00Z")
    # The sentence names the rule.
    assert late.status_code == 409 and "before it is approved" in late.json()["detail"]
    # A date without a zone means different moments in different places.
    assert accept(client, number, effective_from="2030-01-01T00:00:00").status_code == 422
    # A rejection has no start.
    odd = accept(client, number, status="rejected", effective_from="2030-01-01T00:00:00Z")
    # Refused, because it would mean nothing.
    assert odd.status_code == 409
    # A future date is fine.
    assert accept(client, number, effective_from="2030-01-01T00:00:00Z").status_code == 200
    # Approved, and still not in force.
    assert get(client, "/in-force").json()["decisions"] == []


# A computer clock can be corrected backwards.
def test_history_never_goes_back_in_time(tmp_path: Path) -> None:
    """An event is never dated before the event that it follows."""
    # A clock that the test moves.
    clock = StoryClock()
    # A hub with that clock.
    hub = AdrHub(Store(tmp_path / "clock.db"), clock)
    # The proposal happens in May.
    clock.now = day("2026-05-02")
    # The first event.
    number = hub.propose("ana", Kind.ADR, "Title", BASIC, 1).number
    # The clock jumps back one day.
    clock.now = day("2026-05-01")
    # The second event.
    events = hub.decide("bia", number, Status.ACCEPTED, "ok").events
    # The order of the dates is the order of the events.
    assert events[1].at == events[0].at


# Releases are facts too.
def test_releases_are_facts(client: TestClient) -> None:
    """A release is recorded once, after it happened, and an unknown one is an error."""
    # A moment that has passed.
    body = {"name": "app 1.0", "deployed_at": "2026-01-01T10:00:00-03:00"}
    # An author may record it.
    assert post(client, "/releases", body).status_code == 201
    # The zone was turned into UTC.
    assert get(client, "/releases").json()[0]["deployed_at"].startswith("2026-01-01T13:00")
    # The same name again would change the answers of the past.
    assert post(client, "/releases", body).status_code == 409
    # A plan is not a fact.
    future = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    # Refused until it happens.
    assert post(client, "/releases", body | {"name": "app 2.0", "deployed_at": future}).status_code == 409
    # A wrong name must not look like "no decisions".
    assert get(client, "/in-force?release=app%209").status_code == 404
    # Two questions at once have no single answer.
    assert get(client, "/in-force?release=app%201.0&at=2026-01-01T00:00:00Z").status_code == 409


# The service can be called without the API, so it protects itself.
def test_a_moment_needs_a_zone(year: AdrHub) -> None:
    """A date without a zone is refused, not guessed."""
    # The message shows the right form.
    with pytest.raises(RuleBroken, match="time zone"):
        # Which midnight would this be?
        year.in_force(datetime(2026, 5, 1))
