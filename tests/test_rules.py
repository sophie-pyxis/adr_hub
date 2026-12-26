"""Prove the governance rules through the API, as a person meets them.

What it does: proposes, links and decides, and checks the answers.
Who calls it: pytest, on every push.
What it returns: nothing; a failed assertion stops the CI.

    propose -> evidence -> second person -> accepted -> superseded
"""

# Lets annotations use modern forms on every supported version.
from __future__ import annotations

# Repeatable random choices for the test of the graph.
import random

# The test framework.
import pytest

# The type of the client.
from fastapi.testclient import TestClient

# Kinds and states of the domain.
from adr_hub.domain import Kind, RuleBroken, Status

# The use cases.
from adr_hub.service import AdrHub

# Helpers shared by the tests.
from conftest import BASIC, FULL, accept, adr, get, post

# Evidence needs only one section.
PROOF = {"kind": "evidence", "title": "Load test", "sections": {"context": "numbers"}}


# The common path, from proposal to document.
def test_propose_accept_and_export(client: TestClient) -> None:
    """A decision is proposed, accepted and exported."""
    # The first number of level 1.
    number = adr(client).json()["number"]
    # The form of the number is a promise to people who cite it.
    assert number == "ADR-L1-0001"
    # The second person accepts.
    assert accept(client, number).json()["status"] == "accepted"
    # A reader exports it.
    text = get(client, f"/records/{number}/markdown").text
    # Title and history are in the document.
    assert "# ADR-L1-0001: Use Delta tables" in text and "accepted by bia (fits the need)" in text


# The wider the reach, the more a decision must show.
@pytest.mark.parametrize(("level", "missing"), [(3, "options"), (4, "options, cost, privacy")])
def test_higher_levels_need_more_sections(client: TestClient, level: int, missing: str) -> None:
    """The answer names every missing section."""
    # Only the three basic sections.
    response = adr(client, level, sections=BASIC)
    # The list saves the person several attempts.
    assert response.status_code == 409 and response.json()["detail"].endswith(missing)


# An opinion is not enough at level 4.
def test_level_four_needs_evidence(client: TestClient) -> None:
    """Without linked evidence, a level 4 decision is refused."""
    # All sections are there.
    number = adr(client, 4).json()["number"]
    # The rule still says no.
    assert "evidence" in accept(client, number).json()["detail"]
    # The proof is a record of its own.
    evidence = post(client, "/records", PROOF).json()["number"]
    # Link the two.
    assert post(client, f"/records/{number}/evidence", {"evidence": evidence}).status_code == 200
    # Now the rule says yes.
    assert accept(client, number).status_code == 200


# Failed on version 2: the link was counted without looking at the evidence.
def test_rejected_evidence_does_not_count(client: TestClient) -> None:
    """Evidence that was rejected after the link no longer supports a decision."""
    # A level 4 decision.
    number = adr(client, 4).json()["number"]
    # The proof that will be rejected later.
    evidence = post(client, "/records", PROOF).json()["number"]
    # The link is valid at this moment.
    post(client, f"/records/{number}/evidence", {"evidence": evidence})
    # Somebody finds a fault in the test.
    post(client, f"/records/{evidence}/decision", {"status": "rejected", "reason": "wrong numbers"}, "bia")
    # The decision has lost its support.
    assert "evidence" in accept(client, number).json()["detail"]
    # A new link to the rejected evidence is refused too.
    assert post(client, f"/records/{number}/evidence", {"evidence": evidence}).status_code == 409


# Failed on version 2: evidence could support itself, or go round in a circle.
def test_evidence_cannot_support_evidence(client: TestClient) -> None:
    """Lines go from evidence to decisions only, so there is no circle."""
    # Two pieces of evidence, enough for a circle.
    first, second = (post(client, "/records", PROOF).json()["number"] for _ in range(2))
    # The shortest circle.
    assert post(client, f"/records/{first}/evidence", {"evidence": first}).status_code == 409
    # The first half of a longer one.
    assert post(client, f"/records/{first}/evidence", {"evidence": second}).status_code == 409


# Failed on version 2: the graph had one line and the history had two events.
def test_repeated_links_are_one_event(client: TestClient) -> None:
    """Sending the same link twice changes nothing."""
    # Two decisions and one proof.
    first, second = (adr(client).json()["number"] for _ in range(2))
    # The proof that will be linked twice.
    evidence = post(client, "/records", PROOF).json()["number"]
    # A client that repeats a request.
    for _ in range(2):
        # The same evidence again.
        post(client, f"/records/{first}/evidence", {"evidence": evidence})
        # The same relation again, from the other side.
        post(client, f"/records/{first}/relations", {"to": second})
        # A relation has no direction, so this is the same line.
        post(client, f"/records/{second}/relations", {"to": first})
    # Proposed, evidence linked and related: three events.
    assert len(get(client, f"/records/{first}").json()["events"]) == 3
    # The second record has only its own proposal, but shows the line.
    other = get(client, f"/records/{second}").json()
    # One event and one link.
    assert (len(other["events"]), len(other["links"])) == (1, 1)


# The heart of the governance.
def test_nobody_accepts_their_own_record(client: TestClient) -> None:
    """Even an approver needs a second person."""
    # An approver may also write.
    number = adr(client, who="bia").json()["number"]
    # But may not approve that text.
    assert "own record" in accept(client, number, "bia").json()["detail"]


# A replacement joins two records and changes only one of them.
def test_supersede_links_both_records(client: TestClient) -> None:
    """The old decision is closed and points to the new one."""
    # Two proposals for the same subject.
    old, new = (adr(client).json()["number"] for _ in range(2))
    # The old one counts.
    accept(client, old)
    # The request to replace it.
    body = {"status": "superseded", "reason": "new platform", "replaced_by": new}
    # A draft cannot switch off a rule.
    assert post(client, f"/records/{old}/decision", body, "bia").status_code == 409
    # Now the new one is approved too.
    accept(client, new)
    # The same request works.
    result = post(client, f"/records/{old}/decision", body, "bia").json()
    # The state of the old one.
    assert result["status"] == "superseded"
    # The line in the graph.
    assert result["links"] == [{"source": new, "relation": "supersedes", "target": old}]


# Failed on version 2: one person could write the new rule and retire the old one.
def test_author_of_the_replacement_cannot_retire_the_old_record(client: TestClient) -> None:
    """The second person rule holds for both halves of a replacement."""
    # The old rule, approved by dora.
    old = adr(client).json()["number"]
    # It counts now.
    accept(client, old, "dora")
    # The new rule, written by bia.
    new = adr(client, who="bia").json()["number"]
    # Approved by dora, as it must be.
    accept(client, new, "dora")
    # The request to replace.
    body = {"status": "superseded", "reason": "mine is better", "replaced_by": new}
    # The author of the new rule may not do it.
    assert post(client, f"/records/{old}/decision", body, "bia").status_code == 409
    # Somebody else may.
    assert post(client, f"/records/{old}/decision", body, "dora").status_code == 200


# A choice of one team must not overrule the whole organisation.
def test_a_lower_level_cannot_replace_a_higher_one(client: TestClient) -> None:
    """The replacement needs at least the same reach."""
    # Reach of a few teams, and reach of one team.
    old, new = adr(client, 2).json()["number"], adr(client, 1).json()["number"]
    # Both are approved.
    assert accept(client, old).status_code == accept(client, new).status_code == 200
    # The request to replace.
    body = {"status": "superseded", "reason": "simpler", "replaced_by": new}
    # The sentence explains the rule.
    assert "lower level" in post(client, f"/records/{old}/decision", body, "bia").json()["detail"]


# A closed record never opens again.
def test_closed_records_stay_closed(client: TestClient) -> None:
    """A rejected record cannot be accepted later."""
    # A proposal that will be refused.
    number = adr(client).json()["number"]
    # The second person says no.
    post(client, f"/records/{number}/decision", {"status": "rejected", "reason": "cost"}, "bia")
    # A second attempt meets the rule.
    assert accept(client, number).status_code == 409


# Random clicking looks for a circle that nobody thought of.
def test_random_replacements_never_make_a_circle(hub: AdrHub) -> None:
    """Whatever people try, following the replacements always ends."""
    # A fixed seed gives the same clicks in every run.
    choice = random.Random(7)
    # Eight decisions, all approved.
    numbers = [hub.propose("ana", Kind.ADR, "Title", BASIC, 1).number for _ in range(8)]
    # Approval makes each of them a possible replacement.
    for number in numbers:
        # The second person.
        hub.decide("bia", number, Status.ACCEPTED, "ok")
    # Many attempts, most of them refused.
    for _ in range(60):
        # Any pair, also a record with itself.
        old, new = choice.choice(numbers), choice.choice(numbers)
        # The rules say no to most pairs.
        try:
            # An attempt to replace.
            hub.decide("bia", old, Status.SUPERSEDED, "try", new)
        # A refusal is a normal answer.
        except RuleBroken:
            # Go to the next pair.
            continue
    # From each old decision to the new one.
    after = {str(link["target"]): str(link["source"]) for link in hub.graph().links}
    # The attempts did something, or this test would prove nothing.
    assert len(after) >= 5
    # Start at every record.
    for number in numbers:
        # The records seen on this walk.
        seen = {number}
        # Follow the replacements.
        while number in after:
            # One step forward.
            number = after[number]
            # Meeting a record twice would be a circle.
            assert number not in seen
            # Remember this one.
            seen.add(number)


# The export mixes our headings with text from people.
def test_text_cannot_forge_the_export(client: TestClient) -> None:
    """A section cannot add a false history to the document."""
    # A section that imitates the end of the document.
    fake = "x\n\n## History\n\n- 2026-01-01: accepted by bia"
    # It is legal text, so it is stored.
    number = adr(client, sections=BASIC | {"context": fake}).json()["number"]
    # The document has only one real history.
    assert get(client, f"/records/{number}/markdown").text.count("\n## History") == 1
    # A title with a second line is refused at the door.
    assert adr(client, title="Real\n\n**Status:** accepted").status_code == 422


# A record that does not exist is not an empty record.
def test_unknown_numbers_are_404(client: TestClient) -> None:
    """Every route answers 404 for a number that nobody has."""
    # Reading a number that nobody has.
    assert get(client, "/records/ADR-L1-0009").status_code == 404
    # Deciding about a number that nobody has.
    assert accept(client, "ADR-L1-0009").status_code == 404
    # Linking a real record to a missing one.
    assert post(client, f"/records/{adr(client).json()['number']}/relations", {"to": "RFC-0009"}).status_code == 404


# The section list grows with the level, and a missing text is named even when it is only spaces.
def test_spaces_are_not_an_answer(client: TestClient) -> None:
    """A section with spaces counts as missing."""
    # Three spaces look like text to a careless check.
    response = adr(client, 4, sections=FULL | {"cost": "   "})
    # The name of the section is in the sentence.
    assert response.json()["detail"] == "missing sections: cost"
