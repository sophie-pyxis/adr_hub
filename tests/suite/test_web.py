"""The screens show and never change."""

import json
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from architecture_hub.db import Actor, transaction
from architecture_hub.keys import create
from architecture_hub.views import neighbourhood, numbers, pick, render
from architecture_hub.visuals.examples import EXAMPLES
from architecture_hub.web import make_app
from architecture_hub.welcome import ArchitectureHub

from .conftest import Work, adr

A, B = "docs/adr/0001-a.md", "docs/adr/0002-b.md"
EVIL = "<script>alert(1)</script>"


@pytest.fixture
def hub(dsn: str, work: Callable[[str], Work]) -> ArchitectureHub:
    one = work("shop")
    one.commit(
        {
            A: adr("0001", "Old way", "superseded by [0002](0002-b.md)"),
            B: adr("0002", f"New {EVIL}", "accepted, supersedes [0001](0001-a.md)"),
        }
    )
    hub = ArchitectureHub(dsn)
    hub.connect(one.path, Actor("ana"))
    return hub


@pytest.fixture
def screen(hub: ArchitectureHub) -> TestClient:
    client = TestClient(make_app(hub))
    assert client.post("/login", data={"key": create(hub.dsn, "ana screen", "ana", "person")}).status_code == 200
    return client


def first(hub: ArchitectureHub, number: str) -> str:
    with transaction(hub.dsn) as db:
        return str(hub.decision(db, f"shop:{number}")["id"])


def test_every_page_opens_and_runs_no_text_from_files(hub: ArchitectureHub, screen: TestClient) -> None:
    for path in (
        "/",
        "/pulse",
        "/decisions",
        "/decisions?q=new",
        f"/decisions/{first(hub, '1')}",
        f"/decisions/{first(hub, '2')}",
        "/sources",
        "/activity",
    ):
        answer = screen.get(path)
        assert answer.status_code == 200, path
        assert EVIL not in answer.text, path
        assert "default-src 'none'" in answer.headers["content-security-policy"]
    assert "is replaced by" in screen.get(f"/decisions/{first(hub, '1')}").text


def test_an_agent_key_does_not_open_the_screens(hub: ArchitectureHub) -> None:
    client = TestClient(make_app(hub))
    assert client.post("/login", data={"key": create(hub.dsn, "reader", "ana", "agent", "data")}).status_code == 403
    assert client.get("/pulse", follow_redirects=False).headers["location"] == "/login"


def test_there_is_no_way_to_write(hub: ArchitectureHub) -> None:
    methods = {(getattr(route, "path", ""), m) for route in make_app(hub).routes for m in getattr(route, "methods", ())}
    assert {path for path, m in methods if m not in ("GET", "HEAD")} == {"/login"}


def test_another_host_name_is_refused(screen: TestClient) -> None:
    assert screen.get("/", headers={"host": "evil.example"}).status_code == 421


def test_an_unknown_decision_is_a_clear_page(screen: TestClient) -> None:
    answer = screen.get("/decisions/D-ffffffffffff")
    assert answer.status_code == 404 and "no decision matches" in answer.text


def test_the_code_belongs_to_the_question(hub: ArchitectureHub, screen: TestClient) -> None:
    with transaction(hub.dsn) as db:
        row = db.execute("SELECT id FROM question WHERE state = 'open'").fetchone()
    assert row and screen.get(f"/code/{row['id']}").status_code == 404


def test_a_figure_comes_from_the_graph(hub: ArchitectureHub) -> None:
    with transaction(hub.dsn) as db:
        spec = neighbourhood(db, first(hub, "2"))
    assert spec["title"] == "1 known link" and len(spec["nodes"]) == 2
    assert EVIL not in render(spec)


@pytest.mark.parametrize("name", EXAMPLES)
@pytest.mark.parametrize("width", [None, 260])
def test_every_kind_of_figure_renders(name: str, width: int | None) -> None:
    spec: dict[str, Any] = json.loads(json.dumps(EXAMPLES[name])) | ({"width": width} if width else {})
    assert "<svg" in render(spec)


def test_the_chooser_speaks_two_languages() -> None:
    assert pick("compare options with weights")[0]["id"] == "decision"
    assert pick("quem é dono de quê")[0]["id"] == "matrix"


def test_no_rule_means_nobody_knows(hub: ArchitectureHub) -> None:
    hub.scan(Actor("ana"), "shop", full=True)
    with transaction(hub.dsn) as db:
        tile = numbers(db)["items"][-1]
    assert (tile["value"], tile["note"]) == ("?", "no rule is in force yet")
