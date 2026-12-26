"""Shared pieces of the tests: a hub in a temporary folder, three people, and no internet.

What it does: gives each test its own data and stops any connection that leaves this computer.
Who calls it: pytest, before each test.
What it returns: the fixtures `hub` and `client`, and helpers to send requests.

    test -> client -> application in memory -> hub -> file in a temporary folder
      +---- socket to another computer? -> OfflineError
"""

# Lets annotations use modern forms on every supported version.
from __future__ import annotations

# The guard sits under every network library.
import socket

# The type of a function that yields once.
from collections.abc import Iterator

# Paths work the same on all systems.
from pathlib import Path

# Any is the honest type of a value that came from JSON.
from typing import Any

# The test framework.
import pytest

# Calls the application without a network port.
from fastapi.testclient import TestClient

# The people of the tests.
from adr_hub.access import Person

# The application under test.
from adr_hub.api import create_app

# The three roles.
from adr_hub.domain import Role

# The use cases.
from adr_hub.service import AdrHub

# The database file of each test.
from adr_hub.store import Store

# The smallest valid decision.
BASIC = {"context": "c", "decision": "d", "consequences": "e"}
# Everything that a decision of level 4 must have.
FULL = BASIC | {"options": "o", "cost": "t", "privacy": "p"}
# One person per role, plus a second approver.
PEOPLE = {
    # The author of most records.
    "key-ana": Person("ana", Role.AUTHOR),
    # The usual second person.
    "key-bia": Person("bia", Role.APPROVER),
    "key-dora": Person("dora", Role.APPROVER),  # decides about the work of bia
    # A person who may only read.
    "key-caio": Person("caio", Role.READER),
}


# The name of the error says what the test did wrong.
class OfflineError(RuntimeError):
    """A test tried to reach another computer."""


# autouse protects every test without a word in it.
@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Allow connections to this computer only."""
    # The real function is still needed for local servers.
    real = socket.socket.connect

    # Takes the place of the real function.
    def connect(self: socket.socket, address: Any) -> None:
        """Refuse every address outside this computer."""
        # Text addresses are local files; pairs start with the host.
        if not isinstance(address, str) and address[0] not in ("127.0.0.1", "::1", "localhost"):
            # The address shows who called.
            raise OfflineError(f"no internet in tests: {address}")
        # Local connections go on.
        real(self, address)

    # pytest puts the real function back after the test.
    monkeypatch.setattr(socket.socket, "connect", connect)


# A new file for each test, so no test sees the data of another.
@pytest.fixture
def hub(tmp_path: Path) -> AdrHub:
    """Return an empty hub."""
    # pytest deletes old folders by itself.
    return AdrHub(Store(tmp_path / "hub.db"))


# The complete application, with keys that are easy to read.
@pytest.fixture
def client(hub: AdrHub) -> Iterator[TestClient]:
    """Return a client of the application."""
    # False gives the real answer 500 instead of raising inside the test.
    with TestClient(create_app(hub, PEOPLE.get), raise_server_exceptions=False) as opened:
        # The test runs here.
        yield opened


# Most tests send JSON as a person.
def post(client: TestClient, path: str, body: Any, who: str = "ana") -> Any:
    """Send a body with the key of a person and return the response."""
    # The key names the person, never the body.
    return client.post(path, json=body, headers={"x-api-key": f"key-{who}"})


# Most tests read as the person with the fewest rights.
def get(client: TestClient, path: str, who: str = "caio") -> Any:
    """Read a path with the key of a person and return the response."""
    # A reader is enough for every read.
    return client.get(path, headers={"x-api-key": f"key-{who}"})


# The shortest way to a decision.
def adr(client: TestClient, level: int = 1, who: str = "ana", **changes: Any) -> Any:
    """Propose a decision and return the response."""
    # Levels from 3 need more sections.
    body = {"level": level, "title": "Use Delta tables", "sections": BASIC if level < 3 else FULL}
    # A test changes only what it is about.
    return post(client, "/records", body | changes, who)


# The step of the second person.
def accept(client: TestClient, number: str, who: str = "bia", **changes: Any) -> Any:
    """Accept a record and return the response."""
    # A reason is always required.
    return post(client, f"/records/{number}/decision", {"status": "accepted", "reason": "fits the need"} | changes, who)
