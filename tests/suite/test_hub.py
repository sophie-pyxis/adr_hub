"""Twins, questions, confirmations and writing, on real Git and real Postgres."""

import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from architecture_hub import mapfile
from architecture_hub.adrfile import parse
from architecture_hub.db import Actor, broken_event, transaction
from architecture_hub.hub import Hub, Refused, twin_state

from .conftest import Work, adr

Make = Callable[[str], Work]
ANA = Actor("ana")
BOT = Actor("ana", "reader", "model-a")
OTHER = Actor("ana", "checker", "model-b")
A, B = "docs/adr/0001-a.md", "docs/adr/0002-b.md"


@pytest.fixture
def hub(dsn: str) -> Hub:
    return Hub(dsn)


@pytest.fixture
def repo(work: Make) -> Work:
    one = work("shop")
    one.commit(
        {
            A: adr("0001", "One copy", "superseded by [0002](0002-b.md)"),
            B: adr("0002", "Two copies", "accepted, supersedes [0001](0001-a.md)"),
            "docs/pt-BR/adr/0002-b.md": adr("0002", "Duas"),
            "src/load.py": "def load(): ...\n",
        }
    )
    return one


def state(hub: Hub, path: str) -> str:
    with transaction(hub.dsn) as db:
        row = db.execute("SELECT * FROM edition WHERE path = %s", (path,)).fetchone()
        assert row
        return twin_state(row)


def ask(hub: Hub, kind: str) -> str:
    """The key of the open question of one kind."""
    with transaction(hub.dsn) as db:
        rows = db.execute("SELECT id FROM question WHERE kind = %s AND state = 'open'", (kind,)).fetchall()
    assert len(rows) == 1, (kind, rows)
    return str(rows[0]["id"])


def yes(hub: Hub, kind: str, answer: str = "yes") -> str:
    return hub.confirm(ANA, ask(hub, kind), answer, channel="test")


def ids(hub: Hub) -> dict[str, str]:
    with transaction(hub.dsn) as db:
        return {r["path"]: r["decision"] for r in db.execute("SELECT path, decision FROM edition")}


def test_connecting_twice_writes_nothing(hub: Hub, repo: Work) -> None:
    first = hub.connect(repo.path, ANA)
    assert len(first.new) == 2
    assert hub.sync("shop", ANA, full=True).quiet
    assert hub.sync("shop", ANA).files_read == 0
    with transaction(hub.dsn) as db:
        assert db.execute("SELECT count(*) AS n FROM revision").fetchone() == {"n": 3}
        links = db.execute(
            "SELECT origin_node, relation, target_node, part FROM link WHERE valid_to IS NULL"
        ).fetchall()
        assert broken_event(db) is None
    known = ids(hub)
    assert links == [{"origin_node": known[B], "relation": "supersedes", "target_node": known[A], "part": None}]
    assert known["docs/pt-BR/adr/0002-b.md"] == known[B]


def test_a_second_clone_gives_the_same_identities(hub: Hub, repo: Work, tmp_path: Path, server: str) -> None:
    hub.connect(repo.path, ANA)
    before = ids(hub)
    subprocess.run(["git", "clone", "-q", str(repo.path), str(tmp_path / "again")], check=True)
    assert hub.connect(tmp_path / "again", ANA, name="again").quiet
    assert ids(hub) == before


def test_a_file_change_moves_the_twin(hub: Hub, repo: Work) -> None:
    hub.connect(repo.path, ANA)
    before = ids(hub)
    repo.commit({A: adr("0001", "One copy", "superseded by [0002](0002-b.md)") + "\nMore.\n"})
    report = hub.sync("shop", ANA)
    assert report.file_ahead == [before[A]]
    assert report.files_read == 1
    assert state(hub, A) == "in step"
    assert ids(hub) == before
    assert hub.broken_revision() is None


def test_moving_keeps_the_identity(hub: Hub, repo: Work) -> None:
    hub.connect(repo.path, ANA)
    before = ids(hub)
    yes(hub, "adopt")
    yes(hub, "write")
    repo.git("merge", "-q", "adr-hub/sync")
    hub.sync("shop", ANA)
    # Moved and edited in one commit: only the written identifier can tell.
    text = (repo.path / A).read_text(encoding="utf-8")
    repo.commit(
        {A: None, "decisions/0001-new-name.md": text.replace("Why", "A longer reason why") + "\nMuch more text.\n" * 9}
    )
    hub.sync("shop", ANA)
    assert ids(hub)["decisions/0001-new-name.md"] == before[A]
    assert A not in ids(hub)


def test_a_copied_identifier_gets_its_own(hub: Hub, repo: Work) -> None:
    hub.connect(repo.path, ANA)
    yes(hub, "adopt")
    yes(hub, "write")
    repo.git("merge", "-q", "adr-hub/sync")
    hub.sync("shop", ANA)
    before = ids(hub)
    text = (repo.path / B).read_text(encoding="utf-8")
    repo.commit({"docs/adr/0000-first-in-order.md": text})
    report = hub.sync("shop", ANA)
    after = ids(hub)
    assert after[B] == before[B]
    assert after["docs/adr/0000-first-in-order.md"] not in before.values()
    assert report.copies == [after["docs/adr/0000-first-in-order.md"]]


def test_both_sides_changed_and_nothing_is_lost(hub: Hub, work: Make) -> None:
    one = work("draft")
    one.commit({A: adr("0001", "Idea", "proposed")})
    hub.connect(one.path, ANA)
    hub.edit(BOT, "draft:1", adr("0001", "Idea", "proposed").replace("Why", "Hub why"))
    assert state(hub, A) == "twin ahead"
    one.commit({A: adr("0001", "Idea", "proposed").replace("Why", "File why")})
    report = hub.sync("draft", ANA)
    assert len(report.both_changed) == 1
    assert state(hub, A) == "both changed"
    assert A not in hub.plan("draft")
    yes(hub, "conflict", "hub")
    assert state(hub, A) == "twin ahead"
    new = hub.plan("draft")[A][1]
    assert "Hub why" in new and "File why" not in new
    with transaction(hub.dsn) as db:
        kept = " ".join(r["content"] for r in db.execute("SELECT content FROM revision"))
    assert "Hub why" in kept and "File why" in kept


def test_a_change_of_the_hub_reaches_the_file_and_settles(hub: Hub, work: Make) -> None:
    one = work("draft")
    one.commit({A: adr("0001", "Idea", "proposed").replace("\n", "\r\n")})
    hub.connect(one.path, ANA)
    hub.edit(BOT, "draft:1", adr("0001", "Idea", "proposed").replace("Why", "Hub why"))
    yes(hub, "write")
    text = one.git("show", f"adr-hub/sync:{A}")
    assert "Hub why" in text
    raw = subprocess.run(
        ["git", "-C", str(one.path), "show", f"adr-hub/sync:{A}"], check=True, capture_output=True
    ).stdout
    assert raw.count(b"\r\n") == raw.count(b"\n")
    one.git("merge", "-q", "adr-hub/sync")
    assert hub.sync("draft", ANA).quiet
    assert state(hub, A) == "in step"


def test_a_missing_file_becomes_a_question(hub: Hub, repo: Work) -> None:
    hub.connect(repo.path, ANA)
    repo.commit({A: None})
    assert hub.sync("shop", ANA).missing == [A]
    assert state(hub, A) == "file missing"
    yes(hub, "missing", "restore")
    assert A in hub.plan("shop")


def test_an_accepted_decision_is_not_edited(hub: Hub, repo: Work) -> None:
    hub.connect(repo.path, ANA)
    with pytest.raises(Refused, match="propose a new one"):
        hub.edit(BOT, "shop:2", "# other")


def test_writing_waits_for_a_yes_and_touches_no_open_file(hub: Hub, repo: Work) -> None:
    hub.connect(repo.path, ANA)
    assert hub.plan("shop") == {}
    yes(hub, "adopt")
    before = {p: p.read_bytes() for p in repo.path.rglob("*") if p.is_file() and ".git" not in p.parts}
    done = yes(hub, "write")
    assert "4 files committed on adr-hub/sync" in done and "nothing was pushed" in done
    assert {p: p.read_bytes() for p in repo.path.rglob("*") if p.is_file() and ".git" not in p.parts} == before
    written = parse(repo.git("show", f"adr-hub/sync:{B}"))
    known = ids(hub)
    assert written.marker is not None
    assert (written.marker.id, written.marker.supersedes) == (known[B], (known[A],))
    found = mapfile.parse(repo.git("show", "adr-hub/sync:.adr-hub/map"))
    assert [d.id for d in found.decisions] == [known[A], known[B]]
    # Written once: the open branch counts, so there is nothing more to ask.
    hub.sync("shop", ANA, full=True)
    assert hub.plan("shop") == {}
    assert "write" not in [q["kind"] for q in hub.pulse(ANA)["questions"]]


def test_a_new_hub_learns_from_the_files(hub: Hub, repo: Work, fresh: Callable[[], str]) -> None:
    hub.connect(repo.path, ANA, area="retail", disciplines=["data"])
    hub.infer(BOT, [{"decision": "shop:2", "kind": "scope", "where": "path", "at": "src/**", "disciplines": ["data"]}])
    yes(hub, "scope")
    yes(hub, "adopt")
    yes(hub, "write")
    repo.git("merge", "-q", "adr-hub/sync")
    hub.sync("shop", ANA)
    other = Hub(fresh())
    other.connect(repo.path, ANA)
    assert ids(other) == ids(hub)
    with transaction(other.dsn) as db:
        row = other.decision(db, "shop:2")
        source = other.source(db, "shop")
    assert (row["scope_where"], row["scope_at"], row["disciplines"], row["scope_origin"]) == (
        "path",
        f"{source['id']}:src/**",
        ["data"],
        "stated",
    )
    assert source["area"] == "retail"


def test_an_answer_is_kept_with_who_when_and_why_and_is_not_asked_again(hub: Hub, repo: Work) -> None:
    hub.connect(repo.path, ANA)
    key = ask(hub, "adopt")
    hub.confirm(BOT, key, "yes", channel="dialogue", note="checked on the call")
    with transaction(hub.dsn) as db:
        row = db.execute("SELECT * FROM confirmation").fetchone()
    assert row
    assert (row["person"], row["agent"], row["model"], row["channel"], row["note"]) == (
        "ana",
        "reader",
        "model-a",
        "dialogue",
        "checked on the call",
    )
    assert row["seen"] and row["at"]
    hub.sync("shop", ANA, full=True)
    assert "adopt" not in [q["kind"] for q in hub.pulse(ANA)["questions"]]
    with pytest.raises(Refused, match="answered"):
        hub.confirm(ANA, key, "no", channel="test")
    # The world changed, so the question may come back.
    repo.commit({A: adr("0001", "One copy", "accepted"), B: adr("0002", "Two copies", "proposed")})
    hub.sync("shop", ANA)
    assert ask(hub, "adopt") != key


def test_no_more_than_five_questions(hub: Hub, work: Make) -> None:
    for n in range(8):
        one = work(f"r{n}")
        one.commit({A: adr("0001", f"T{n}")})
        hub.connect(one.path, ANA)
    pulse = hub.pulse(ANA, limit=99)
    assert (len(pulse["questions"]), pulse["open"], pulse["decisions"]) == (5, 8, 8)


def test_the_part_of_a_replacement_is_asked(hub: Hub, work: Make) -> None:
    one = work("price")
    one.commit({A: adr("0001", "Old"), B: adr("0002", "New", "accepted, supersedes a part of [0001](0001-a.md)")})
    hub.connect(one.path, ANA)
    yes(hub, "part", "the look-back period")
    hub.sync("price", ANA, full=True)
    with transaction(hub.dsn) as db:
        rows = db.execute("SELECT part, origin FROM link WHERE valid_to IS NULL").fetchall()
    assert rows == [{"part": "the look-back period", "origin": "confirmed"}]
    assert "part" not in [q["kind"] for q in hub.pulse(ANA)["questions"]]


def test_memory_settles_scope_but_never_a_decision(hub: Hub, repo: Work) -> None:
    hub.connect(repo.path, ANA)
    hub.infer(BOT, [{"decision": "shop:2", "kind": "scope", "where": "repository", "disciplines": ["data"]}])
    assert hub.remember(BOT, ask(hub, "scope"), "agrees", "the notes say data", "note 7") == "settled"
    assert hub.remember(BOT, ask(hub, "adopt"), "agrees", "SECRET-NOTE", "note 8") == "still needs the person"
    yes(hub, "adopt")
    # What only the memory says is not written, and its words never leave the hub.
    written = "".join(new for _, new in hub.plan("shop").values())
    assert "scope=" not in written and "SECRET-NOTE" not in written and "ana" not in written
    with pytest.raises(Refused, match="one short sentence"):
        hub.remember(BOT, ask(hub, "write"), "agrees", "x" * 300)


def test_a_disagreement_comes_first(hub: Hub, repo: Work) -> None:
    hub.connect(repo.path, ANA)
    hub.infer(BOT, [{"decision": "shop:2", "kind": "scope", "where": "repository", "disciplines": ["data"]}])
    hub.remember(BOT, ask(hub, "scope"), "disagrees", "the notes say security")
    first = hub.pulse(ANA)["questions"][0]
    assert (first["kind"], first["memory_note"]) == ("scope", "the notes say security")


def test_an_inference_needs_evidence_and_another_agent(hub: Hub, repo: Work) -> None:
    hub.connect(repo.path, ANA)
    link = {
        "decision": "shop:2",
        "kind": "link",
        "relation": "governs",
        "target": "src/load.py#load",
        "evidence": "Do Two copies.",
    }
    answers = hub.infer(
        BOT,
        [
            link,
            link | {"evidence": "not there"},
            link | {"target": "src/none.py"},
            link | {"relation": "supersedes"},
            link,
        ],
    )
    assert [a.split(":")[0] for a in answers] == ["inferred", "refused", "refused", "refused", "known"]
    with transaction(hub.dsn) as db:
        row = db.execute("SELECT id FROM link WHERE relation = 'governs'").fetchone()
    assert row
    with pytest.raises(Refused, match="you made it"):
        hub.review(BOT, row["id"], True, "it fits")
    assert hub.review(OTHER, row["id"], False, "it does not say so") == "rejected"
    assert "rejected before" in hub.infer(BOT, [link])[0]


def test_only_a_person_registers_a_repository(hub: Hub, repo: Work) -> None:
    with pytest.raises(Refused, match="only a person"):
        hub.connect(repo.path, BOT)


def test_the_decisions_of_a_file(hub: Hub, repo: Work, work: Make) -> None:
    hub.connect(repo.path, ANA)
    base = work("base")
    base.commit({A: adr("0001", "Everywhere")})
    hub.connect(base.path, ANA, central=True)
    hub.infer(BOT, [{"decision": "base:1", "kind": "scope", "where": "everything", "disciplines": ["data"]}])
    assert [d["title"] for d in hub.applying("shop", "src/load.py", ["data"])] == ["Everywhere", "Two copies"]
    assert [d["title"] for d in hub.applying("shop", "src/load.py", ["mobile"])] == ["Two copies"]


def test_a_repository_that_grew_out_of_another_is_its_own(hub: Hub, repo: Work, tmp_path: Path) -> None:
    hub.connect(repo.path, ANA)
    before = ids(hub)
    grown = tmp_path / "grown"
    subprocess.run(["git", "clone", "-q", str(repo.path), str(grown)], check=True)
    for words in (
        ["remote", "set-url", "origin", "git@example.invalid:x/grown.git"],
        ["config", "user.name", "T"],
        ["config", "user.email", "t@example.invalid"],
    ):
        subprocess.run(["git", "-C", str(grown), *words], check=True)
    repo.git("remote", "add", "origin", "https://example.invalid/x/shop")
    report = hub.connect(grown, ANA)
    assert len(report.new) == 2 and not set(report.new) & set(before.values())
    assert hub.sync("shop", ANA, full=True).quiet and hub.sync("grown", ANA, full=True).quiet
    # Another folder of the same shared copy is the same repository.
    again = tmp_path / "again"
    subprocess.run(["git", "clone", "-q", str(grown), str(again)], check=True)
    subprocess.run(
        ["git", "-C", str(again), "remote", "set-url", "origin", "https://example.invalid/x/grown"], check=True
    )
    assert hub.connect(again, ANA, name="again").quiet
