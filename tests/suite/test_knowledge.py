"""Common knowledge: sourced, dated, never a decision."""

import asyncio
import json
import re
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from importlib.resources import files
from typing import Any

import pytest
from mcp.client.client import Client

from architecture_hub.db import Actor, transaction
from architecture_hub.hub import Refused
from architecture_hub.keys import create
from architecture_hub.knowledge import due
from architecture_hub.notation import LEGEND, tokens
from architecture_hub.personas import PERSONAS
from architecture_hub.server import make_server
from architecture_hub.sources import check, host_of, kind_of
from architecture_hub.welcome import ArchitectureHub

from .conftest import Work, adr
from .test_mcp import call

ANA = Actor("ana")
BOT = Actor("ana", "reader", "model-a", persona="data")
OTHER = Actor("ana", "checker", "model-b", persona="security")
PACK = json.loads(files("architecture_hub").joinpath("packs/common.json").read_text(encoding="utf-8"))
SAID = {
    "url": "https://doi.org/10.1109/ms.2005.27",
    "title": "Tyree and Akerman (2005)",
    "kind": "paper",
    "supports": "Decisions need their reasons.",
}


@pytest.fixture
def hub(dsn: str) -> ArchitectureHub:
    hub = ArchitectureHub(dsn)
    hub.load_pack(ANA)
    return hub


@pytest.mark.parametrize(
    "url",
    [
        "https://pt.wikipedia.org/wiki/X",
        "https://medium.com/@a/b",
        "https://a.medium.com/b",
        "https://stackoverflow.com/q/1",
        "https://dev.to/x/y",
    ],
)
def test_weak_sources_are_refused(url: str) -> None:
    with pytest.raises(ValueError, match="is not a source here"):
        check(url, "Some title", "paper", "x")


@pytest.mark.parametrize(
    ("url", "kind"),
    [
        ("https://www.planalto.gov.br/ccivil_03/x.htm", "law"),
        ("https://www.iso.org/standard/1", "standard"),
        ("https://docs.aws.amazon.com/x", "official"),
        ("https://aws.amazon.com/blogs/architecture/x", "big-tech"),
        ("https://doi.org/10.1/x", "paper"),
        ("https://teses.usp.br/x", "thesis"),
        ("https://notwikipedia.example/x", None),
    ],
)
def test_the_address_shows_the_kind(url: str, kind: str | None) -> None:
    assert kind_of(url) == kind


@pytest.mark.parametrize(
    "url", ["javascript:alert(1)", "file:///etc/passwd", "https://iso.org@evil.example/x", "iso.org"]
)
def test_a_trick_address_is_refused(url: str) -> None:
    with pytest.raises(ValueError, match="full web address"):
        host_of(url)


def test_an_unknown_site_needs_a_kind_and_stays_marked() -> None:
    with pytest.raises(ValueError, match="say which kind"):
        check("https://example.edu/thesis.pdf", "A thesis")
    assert not check("https://example.edu/thesis.pdf", "A thesis", "thesis").known
    # Nobody turns a law into a paper by saying so.
    assert check("https://www.planalto.gov.br/x", "Lei 13.709", "paper").kind == "law"


def test_every_item_of_the_pack_has_sources_a_date_and_both_languages() -> None:
    items = [i for i in PACK["items"] if i["kind"] != "topic"]
    assert len(items) > 1000
    for i in items:
        assert i["says"] and i["says_pt"] and i["sources"] and i["checked_on"] < i["review_by"], i["key"]
        for s in i["sources"]:
            check(s["url"], s["title"], s["kind"])
        if i["kind"] == "rule of law":
            assert date.fromisoformat(i["review_by"]) - date.fromisoformat(i["checked_on"]) <= timedelta(days=180)


def test_the_pack_links_only_what_it_holds_and_has_no_cycle() -> None:
    known = {i["id"] for i in PACK["items"]}
    after: dict[str, list[str]] = {}
    for a, relation, b in PACK["links"]:
        assert a in known and b in known
        after.setdefault((a, relation)[0] + relation, []).append(b)
    for relation in ("broader", "requires"):
        done: set[str] = set()
        for start in known:
            stack, path = [(start, iter(after.get(start + relation, [])))], {start}
            while stack:
                node, rest = stack[-1]
                step = next(rest, None)
                if step is None:
                    stack.pop()
                    path.discard(node)
                    done.add(node)
                elif step in path:
                    pytest.fail(f"cycle through {step}")
                elif step not in done:
                    path.add(step)
                    stack.append((step, iter(after.get(step + relation, []))))


def test_loading_twice_changes_nothing(hub: ArchitectureHub) -> None:
    assert hub.load_pack(ANA).startswith("0 new and 0 changed")


QUESTIONS = [
    ("when should data stay in Brazil", ("residency", "residência")),
    ("como registrar uma decisão de arquitetura", ("adr", "decision")),
    ("strangler fig migration of a legacy system", ("strangler", "legacy", "old")),
    ("o que um contrato de nuvem precisa ter", ("contract", "contrato")),
    ("idempotent payment retry", ("idempot", "retry", "twice")),
    ("event sourcing", ("event sourcing",)),
    ("retrieval augmented generation evaluation", ("rag", "retriev")),
    ("error budget", ("budget", "slo")),
]


@pytest.mark.parametrize(("question", "expected"), QUESTIONS)
def test_search_finds_the_subject(hub: ArchitectureHub, question: str, expected: tuple[str, ...]) -> None:
    with transaction(hub.dsn) as db:
        found = hub.learn(db, question, 5)
    text = " ".join(f"{r['title']} {r['title_pt']} {r['key']}" for r in found).lower()
    assert any(word in text for word in expected), text


def test_law_says_when_it_was_read_and_that_it_is_not_advice(hub: ArchitectureHub) -> None:
    with transaction(hub.dsn) as db:
        row = next(r for r in hub.learn(db, "Region and residency in Brazil", 9) if r["kind"] == "rule of law")
        text = "\n".join(hub.knowledge_lines([row]))
        assert re.search(r"^K-\w+ law BR @\d{4}-\d\d-\d\d rev<\d{4}-\d\d-\d\d\|", text)
        assert "not legal advice" in LEGEND
        late = row | {"review_by": date(2020, 1, 1)}
        assert due(late) and "!recheck online before use" in "\n".join(hub.knowledge_lines([late]))


def test_research_counts_only_after_another_agent(hub: ArchitectureHub) -> None:
    says = "A record of the reasons makes later changes safer for the people who come after."
    with pytest.raises(Refused, match="at least one source"):
        hub.research(BOT, says, "Reasons in records", [])
    with pytest.raises(ValueError, match="is not a source here"):
        hub.research(BOT, says, "Reasons in records", [SAID | {"url": "https://en.wikipedia.org/wiki/ADR"}])
    with pytest.raises(Refused, match="law or the regulator itself"):
        hub.research(BOT, says, "Reasons in records", [SAID], law=True)
    key = hub.research(BOT, says, "Reasons in records", [SAID]).split()[1].rstrip(";")
    with transaction(hub.dsn) as db:
        assert key not in [r["id"] for r in hub.learn(db, "Reasons in records", 9)]
    with pytest.raises(Refused, match="you wrote it"):
        hub.review_knowledge(BOT, key, True, "yes")
    assert hub.review_knowledge(OTHER, key, True, "I opened the paper; it says so") == "current"
    with transaction(hub.dsn) as db:
        assert key in [r["id"] for r in hub.learn(db, "Reasons in records", 9)]


def test_a_refreshed_item_keeps_its_past_and_survives_a_reload(hub: ArchitectureHub) -> None:
    with transaction(hub.dsn) as db:
        old = hub.learn(db, "data residency", 1)[0]
    hub.research(
        BOT,
        "The rule changed in the new year, and the text now asks for more proof.",
        "Data residency",
        [SAID],
        refreshes=old["id"],
    )
    hub.review_knowledge(OTHER, old["id"], True, "read")
    hub.load_pack(ANA)
    with transaction(hub.dsn) as db:
        states = [
            (r["version"], r["state"])
            for r in db.execute("SELECT version, state FROM knowledge WHERE id = %s ORDER BY version", (old["id"],))
        ]
        now = hub.knowledge(db, old["id"])
    assert states == [(1, "replaced"), (2, "current")]
    assert now["checked_on"] == datetime.now(UTC).date() and "new year" in now["says"]


def test_knowledge_is_never_shown_as_a_decision(hub: ArchitectureHub, work: Callable[[str], Work]) -> None:
    one = work("shop")
    one.commit({"docs/adr/0001-a.md": adr("0001", "Residency of data")})
    hub.connect(one.path, ANA)
    out = call(hub, "arch_ask", {"question": "data residency", "budget": 900}, actor=BOT)
    assert "decisions=1 knowledge=2" in out and tokens(out) <= 900
    assert [line[:2] for line in out.splitlines() if "|" in line][0] == "D1"
    listed = call(hub, "arch_check", {"repository": "shop", "files": ["a.py"]}, actor=BOT)
    assert "K-" not in listed


def test_a_decision_may_follow_knowledge(hub: ArchitectureHub, work: Callable[[str], Work]) -> None:
    one = work("shop")
    one.commit({"docs/adr/0001-a.md": adr("0001", "Residency of data")})
    hub.connect(one.path, ANA)
    with transaction(hub.dsn) as db:
        item = hub.learn(db, "data residency", 1)[0]
    link = {
        "decision": "shop:1",
        "kind": "link",
        "relation": "follows",
        "target": item["id"],
        "evidence": "Do Residency of data.",
    }
    assert hub.infer(BOT, [link])[0].startswith("inferred")


def test_every_agent_is_a_principal_architect(hub: ArchitectureHub) -> None:
    with pytest.raises(ValueError, match="principal architect"):
        create(hub.dsn, "helper", "ana", "agent")
    assert all(p.title.startswith("Principal ") for p in PERSONAS.values())

    async def told(actor: Actor) -> str:
        async with Client(make_server(hub, actor)) as client:
            return str(client.instructions)

    text = asyncio.run(told(BOT))
    for words in (
        "ROLE Principal Data Architect",
        "Never Wikipedia",
        "theses, dissertations",
        "`not checked online`",
    ):
        assert words in text


def test_a_draft_needs_research_or_a_reason(hub: ArchitectureHub, work: Callable[[str], Work]) -> None:
    one = work("shop")
    one.commit({"docs/adr/0001-a.md": adr("0001", "Start")})
    hub.connect(one.path, ANA)
    draft: dict[str, Any] = {
        "repository": "shop",
        "title": "Keep reasons",
        "context": "c",
        "decision": "d",
        "consequences": "e",
    }
    assert "add at least one source" in call(hub, "arch_propose", draft, actor=BOT)
    assert "is not a source here" in call(
        hub, "arch_propose", draft | {"sources": [SAID | {"url": "https://en.wikipedia.org/wiki/ADR"}]}, actor=BOT
    )
    assert call(hub, "arch_propose", draft | {"sources": [SAID]}, actor=BOT).startswith("drafted")
    text = next(new for path, (_, new) in hub.plan("shop").items() if "0002-" in path)
    assert "## Sources" in text and "10.1109/ms.2005.27" in text
