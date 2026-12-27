"""The guarantees that the database gives, whatever the program does."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import psycopg
import pytest

from architecture_hub.db import Actor, broken_event, record, transaction

ANA = Actor("ana")


def link(dsn: str, a: str, relation: str, b: str) -> None:
    with transaction(dsn) as db:
        db.execute(
            "INSERT INTO link (origin_node, relation, target_node, origin, made_by) VALUES (%s, %s, %s, 'stated', 'ana')",
            (a, relation, b),
        )


@pytest.mark.parametrize("relation", ["child_of", "supersedes"])
def test_a_cycle_is_refused(dsn: str, relation: str) -> None:
    link(dsn, "a", relation, "b")
    link(dsn, "b", relation, "c")
    with pytest.raises(psycopg.errors.CheckViolation, match="cycle"):
        link(dsn, "c", relation, "a")


def test_opposite_links_at_the_same_moment(dsn: str) -> None:
    for n in range(8):
        gate = Barrier(2)

        def add(pair: tuple[str, str], gate: Barrier = gate) -> str:
            gate.wait()
            try:
                link(dsn, pair[0], "child_of", pair[1])
            except psycopg.errors.CheckViolation:
                return "refused"
            return "added"

        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(add, [(f"a{n}", f"b{n}"), (f"b{n}", f"a{n}")])) == ["added", "refused"]


def test_one_parent_and_many_successors(dsn: str) -> None:
    link(dsn, "child", "child_of", "one")
    with pytest.raises(psycopg.errors.UniqueViolation):
        link(dsn, "child", "child_of", "two")
    link(dsn, "new-1", "supersedes", "old")
    link(dsn, "new-2", "supersedes", "old")


def test_history_only_grows_and_tampering_shows(dsn: str) -> None:
    for n in range(3):
        with transaction(dsn) as db:
            record(db, ANA, "did", f"thing {n}", text="ação")
    with transaction(dsn) as db:
        assert broken_event(db) is None
    for statement in ("UPDATE event SET person = 'eve'", "DELETE FROM event", "TRUNCATE event"):
        with pytest.raises(psycopg.errors.RaiseException, match="append-only"), transaction(dsn) as db:
            db.execute(statement)
    with transaction(dsn) as db:
        db.execute("ALTER TABLE event DISABLE TRIGGER USER")
        db.execute("UPDATE event SET person = 'eve' WHERE id = 2")
    with transaction(dsn) as db:
        assert broken_event(db) == 2


def test_parallel_events_keep_one_chain(dsn: str) -> None:
    def write(n: int) -> None:
        with transaction(dsn) as db:
            record(db, ANA, "did", str(n))

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(write, range(40)))
    with transaction(dsn) as db:
        assert broken_event(db) is None
        assert db.execute("SELECT count(*) AS n FROM event").fetchone() == {"n": 40}
