"""Prove what the web border accepts, what it refuses and who may do what.

What it does: sends requests that are too large, broken, repeated or without the right key.
Who calls it: pytest, on every push.
What it returns: nothing; a failed assertion stops the CI.

    request -> 401 / 403 / 411 / 413 / 422 before any rule runs
"""

# Lets annotations use modern forms on every supported version.
from __future__ import annotations

# A broken letter cannot be sent through the json parameter of the client.
import json

# The test framework.
import pytest

# The type of the client.
from fastapi.testclient import TestClient

# The limit of the body.
from adr_hub.api import MAX_BODY

# Helpers shared by the tests.
from conftest import BASIC, accept, adr, get, post


# Every route that shows data, so a new one without a key would be noticed.
def test_no_data_without_a_key(client: TestClient) -> None:
    """Only the health check and the empty page are open."""
    # All paths of the description of the API.
    for path, methods in client.get("/openapi.json").json()["paths"].items():
        # All methods of each path.
        for method in methods:
            # A valid number, so the key is the only problem.
            answer = client.request(method, path.replace("{number}", "ADR-L1-0001"), json={})
            # The monitor needs no key.
            assert answer.status_code == (200 if path == "/health" else 401), (method, path)
    # The page is open, and it holds no data.
    assert "ADR-L" not in client.get("/").text


# Three roles, each with the rights of the one before.
def test_each_role_has_its_limits(client: TestClient) -> None:
    """A reader cannot write, and an author cannot decide."""
    # A key that nobody has.
    assert get(client, "/records", "nobody").status_code == 401
    # The reader tries to propose.
    assert adr(client, who="caio").status_code == 403
    # The author tries to accept.
    assert accept(client, adr(client).json()["number"], "ana").status_code == 403
    # The body cannot name another author.
    assert adr(client, author="bia").status_code == 422


# Failed on version 2: five megabytes were stored without a question.
def test_large_requests_are_refused_before_they_are_read(client: TestClient) -> None:
    """The size is checked first, and each text has its own limit."""
    # One byte over the limit of the body.
    huge = client.post("/records", content=b"x" * (MAX_BODY + 1), headers={"x-api-key": "key-ana"})
    # Refused without looking for the person or the text.
    assert huge.status_code == 413
    # Within the body limit, but too long for a section.
    assert adr(client, sections=BASIC | {"context": "x" * 20_001}).status_code == 422
    # Too many sections.
    assert adr(client, sections=BASIC | {f"s{n}": "x" for n in range(18)}).status_code == 422
    # A search text that no person would type.
    assert get(client, "/records?text=" + "x" * 201).status_code == 422


# A body that arrives in pieces hides its size.
def test_a_body_without_a_size_is_refused(client: TestClient) -> None:
    """Without content-length the limit could not be checked."""
    # A generator makes the client send pieces.
    answer = client.post("/records", content=iter([b"{}"]), headers={"x-api-key": "key-ana"})
    # The code has exactly this meaning.
    assert answer.status_code == 411


# Failed on version 2: spaces counted as a title, and a broken letter gave an error 500.
@pytest.mark.parametrize(
    "title", ["      ", "abc", "Two\nlines here", "Two\u2028lines here", "Bell \x07 rings", "x" * 201]
)
# Each case broke the export or the database of version 2, or says nothing.
def test_a_title_is_one_readable_line(client: TestClient, title: str) -> None:
    """Empty, short, long and multi-line titles are refused."""
    # The answer is a sentence and not a crash.
    assert adr(client, title=title).status_code == 422


# JSON can carry half of a letter, which no database can store.
@pytest.mark.parametrize("place", ["title", "section", "name"])
def test_broken_letters_are_a_422(client: TestClient, place: str) -> None:
    """A lone surrogate is refused everywhere, and the answer itself can be sent."""
    # The first half of a pair, without the second.
    broken = "Broken \ud800 text"
    # Put it in one place at a time.
    body = {
        "level": 1,  # a valid level
        # The title is broken in one of the three cases.
        "title": broken if place == "title" else "Good title",
        # The sections are broken in the other two.
        "sections": BASIC
        # The name of a section and its text are different places.
        | ({broken: "x"} if place == "name" else {"context": broken if place == "section" else "x"}),
    }
    # json.dumps writes it as an escape, which is legal JSON.
    raw = json.dumps(body)
    # Sent by hand, because the client would refuse it.
    answer = client.post("/records", content=raw, headers={"x-api-key": "key-ana", "content-type": "application/json"})
    # Version 2 answered 500 here.
    assert answer.status_code == 422 and answer.json()["detail"]


# A level is a number, and true is not a number.
@pytest.mark.parametrize("level", [0, 6, True, "2", 2.5, None])
def test_a_level_is_a_number_from_one_to_five(client: TestClient, level: object) -> None:
    """Values that only look like a level are refused."""
    # Either the type or the rule says no.
    assert adr(client, level=2, title="Good title").status_code == 201
    # The same request with a strange level.
    answer = post(client, "/records", {"level": level, "title": "Good title", "sections": BASIC})
    # 422 for the type, 409 for the rule.
    assert answer.status_code in (409, 422)


# Failed on version 2: a client that repeated a lost request created two decisions.
def test_a_retry_creates_one_record(client: TestClient) -> None:
    """The same idempotency key gives the same record, and only to the same person."""
    # The headers of the first attempt and of the retry.
    headers = {"x-api-key": "key-ana", "idempotency-key": "a1b2c3d4"}
    # The same body goes out in both attempts.
    body = {"level": 1, "title": "Use Delta tables", "sections": BASIC}
    # The second attempt stands for a client that lost the answer.
    first, again = (client.post("/records", json=body, headers=headers).json() for _ in range(2))
    # One record, letter by letter the same.
    assert first == again
    # The same key for another text is a mistake of the client.
    assert client.post("/records", json=body | {"title": "Another title"}, headers=headers).status_code == 409
    # Another person may use the same word by chance.
    other = client.post("/records", json=body, headers=headers | {"x-api-key": "key-bia"}).json()
    # They get a record of their own.
    assert other["number"] == "ADR-L1-0002"


# Version 2 showed a page that loaded code from another site.
def test_the_page_loads_nothing_from_outside(client: TestClient) -> None:
    """The live page works without the internet, and the browser enforces it."""
    # Page, styles and scripts.
    for path in ("/", "/app.css", "/app.js", "/sky.js", "/icon.svg"):
        # Each file is in the package.
        answer = client.get(path)
        # A missing file would only be seen in a browser.
        assert answer.status_code == 200
        # The name of the SVG format is an address, but nothing is loaded from it.
        assert "http" not in answer.text.replace("http://www.w3.org/2000/svg", "")
        # The browser refuses any other source.
        assert answer.headers["content-security-policy"].startswith("default-src 'self'")
    # The page of the framework that used another site is off.
    assert client.get("/docs").status_code == 404


# The drawing is calculated in Python and only painted in the browser.
def test_the_graph_keeps_a_chain_in_one_lane(client: TestClient) -> None:
    """A decision and its replacement share a lane, and an unrelated one at the same time does not."""
    # Before the first record there is an empty sky.
    assert get(client, "/graph").json()["lanes"] == 0
    # Three decisions from the same moment.
    old, new, other = (adr(client).json()["number"] for _ in range(3))
    # Two of them are approved.
    assert accept(client, old).status_code == accept(client, new).status_code == 200
    # One replaces the other.
    body = {"status": "superseded", "reason": "better", "replaced_by": new}
    # The second person records it.
    post(client, f"/records/{old}/decision", body, "bia")
    # Number and lane of each star.
    lanes = {star["number"]: star["lane"] for star in get(client, "/graph").json()["stars"]}
    # One chain, one lane; the third record needs its own.
    assert lanes[old] == lanes[new] != lanes[other]


# The test guard itself needs a proof.
def test_tests_cannot_reach_the_internet() -> None:
    """A connection to another computer stops the test."""
    # The guard sits below every library.
    import socket

    # An address that is reserved for examples.
    with socket.socket() as outside, pytest.raises(RuntimeError, match="no internet"):
        # Nothing is sent.
        outside.connect(("192.0.2.1", 80))
