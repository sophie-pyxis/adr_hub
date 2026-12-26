import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from adr_hub.api import User, create_app
from adr_hub.domain import Kind, Role
from adr_hub.service import AdrHub
from adr_hub.store import Store

BASIC = {"context": "c", "decision": "d", "consequences": "e"}
FULL = BASIC | {"options": "o", "cost": "t", "privacy": "p"}


@pytest.fixture
def hub(tmp_path):
    return AdrHub(Store(tmp_path / "hub.db"))


@pytest.fixture
def client(hub):
    users = {
        "key-ana": User("ana", Role.AUTHOR),
        "key-bia": User("bia", Role.APPROVER),
        "key-caio": User("caio", Role.READER),
    }
    return TestClient(create_app(hub, users))


def post(client, path, body, who="ana"):
    return client.post(path, json=body, headers={"x-api-key": f"key-{who}"})


def adr(client, level=1, sections=BASIC, who="ana"):
    body = {"level": level, "title": "Use Delta tables", "sections": sections}
    return post(client, "/records", body, who)


def accept(client, number, who="bia"):
    body = {"status": "accepted", "reason": "fits the need"}
    return post(client, f"/records/{number}/decision", body, who)


def test_propose_accept_and_export(client):
    number = adr(client).json()["number"]
    assert number == "ADR-L1-0001"
    assert accept(client, number).json()["status"] == "accepted"
    text = client.get(f"/records/{number}/markdown", headers={"x-api-key": "key-caio"}).text
    assert "# ADR-L1-0001: Use Delta tables" in text and "accepted by bia (fits the need)" in text


@pytest.mark.parametrize(("level", "missing"), [(3, "options"), (4, "options, cost, privacy")])
def test_higher_levels_need_more_sections(client, level, missing):
    response = adr(client, level)
    assert response.status_code == 409 and response.json()["detail"].endswith(missing)


def test_level_four_needs_evidence(client):
    number = adr(client, 4, FULL).json()["number"]
    assert "evidence" in accept(client, number).json()["detail"]
    proof = {"kind": "evidence", "title": "Load test", "sections": {"context": "numbers"}}
    evidence = post(client, "/records", proof).json()["number"]
    assert post(client, f"/records/{number}/evidence", {"evidence": evidence}).status_code == 200
    assert accept(client, number).status_code == 200


def test_nobody_accepts_their_own_record(client):
    number = adr(client, who="bia").json()["number"]
    assert "own record" in accept(client, number, "bia").json()["detail"]


def test_supersede_links_both_records(client):
    old, new = (adr(client).json()["number"] for _ in range(2))
    accept(client, old)
    body = {"status": "superseded", "reason": "new platform", "replaced_by": new}
    assert post(client, f"/records/{old}/decision", body, "bia").status_code == 409
    accept(client, new)
    result = post(client, f"/records/{old}/decision", body, "bia").json()
    assert result["status"] == "superseded"
    assert result["links"] == [{"source": new, "relation": "supersedes", "target": old}]


def test_closed_records_stay_closed(client):
    number = adr(client).json()["number"]
    post(client, f"/records/{number}/decision", {"status": "rejected", "reason": "cost"}, "bia")
    assert accept(client, number).status_code == 409


def test_keys_and_roles(client):
    assert client.get("/records").status_code == 401
    assert adr(client, who="caio").status_code == 403
    assert accept(client, adr(client).json()["number"], "ana").status_code == 403
    assert client.get("/health").status_code == 200


def test_search(client):
    adr(client)
    headers = {"x-api-key": "key-caio"}
    assert len(client.get("/records?text=delta&status=proposed", headers=headers).json()) == 1
    assert client.get("/records?text=100%25", headers=headers).json() == []


def test_parallel_requests_get_different_numbers(hub):
    def propose(_):
        return hub.propose("ana", Kind.ADR, "Same moment", BASIC, 2)["number"]

    with ThreadPoolExecutor(8) as pool:
        numbers = list(pool.map(propose, range(40)))
    assert sorted(numbers) == [f"ADR-L2-{i:04d}" for i in range(1, 41)]


def test_the_audit_trail_cannot_be_changed(hub):
    hub.propose("ana", Kind.ADR, "Keep history", BASIC, 1)
    for command in ("UPDATE event SET actor = 'x'", "DELETE FROM event"):
        with (
            pytest.raises(sqlite3.IntegrityError, match="append-only"),
            hub.store.transaction() as db,
        ):
            db.execute(command)
