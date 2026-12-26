"""Measure what the README claims, and write the numbers and the sample to docs/results.json.

What it does: runs the old and the new code on the same data and counts the difference.
Who calls it: `python tasks.py demo`; tools/build_docs.py and the tests read the result.
What it returns: a JSON file with no time and no random value, so every run gives the same bytes.

    sample -> old search / new search -+
    sample -> newest / in force        +-> results() -> docs/results.json -> README, page, figures
    attacks -> old tables / new tables +
"""

# Lets annotations use modern forms on every supported version.
from __future__ import annotations

# The result is a JSON file.
import json

# Attacks go straight to the database, around the API.
import sqlite3

# The middle value of several measures.
import statistics

# The word after the command chooses the measure.
import sys

# The measures use files that disappear afterwards.
import tempfile

# Clocks for the measure of volume.
import time

# Repeats one call and gives the times.
import timeit

# The type of the questions in the measure of volume.
from collections.abc import Callable

# Threads send proposals at the same time.
from concurrent.futures import ThreadPoolExecutor

# closing() ends a connection even after an error.
from contextlib import closing

# Dataclasses become dictionaries for JSON.
from dataclasses import asdict

# The calendar of the year.
from datetime import timedelta

# Paths work the same on all systems.
from pathlib import Path

# The behaviour of the old versions.
from .before import TABLES, counted_numbers, old_search

# A record is needed to create work.
from .domain import Kind, Status

# The invented year.
from .sample import day, seed

# The use cases under measure.
from .service import AdrHub

# The new storage and its audit.
from .store import Store, broken_event

# Written beside the page that shows it.
RESULTS = Path(__file__).resolve().parents[2] / "docs" / "results.json"
# Words with accents, typed with and without them; all of them are in the sample.
ACCENTED = ["façade", "facade", "São Paulo", "SAO PAULO", "ZÜRICH", "Kraków", "Málaga", "naïve", "Córdoba", "malmo"]
# Other habits, and two traps.
OTHERS = [
    "nightly",  # a title without accents, which worked before
    "consequences",  # the name of a field, not a word of any text
    "file every",  # two words that stand apart in one record
    '"account created"',  # an exact phrase in quotes
    'account" OR title:*',  # an attempt to speak the query language
]
# Statements that would change the past; they are valid for the old and for the new tables.
ATTACKS = [
    # The same text runs against the old and the new tables.
    f"{verb} {table}{rest}"
    # Three tables hold the facts or show them.
    for table in ("record", "event", "link")
    # Three ways to change a row; REPLACE is the one that people forget.
    for verb, rest in (
        ("UPDATE", " SET rowid = rowid"),  # any change of a row
        # The plain way to lose the past.
        ("DELETE FROM", ""),
        ("REPLACE INTO", f" SELECT * FROM {table}"),  # delete and insert in one step
    )
]


# The question of the reader: is the newest paper the right one?
def newest(hub: AdrHub) -> dict[str, object]:
    """Compare the newest approved decision with the ones in force, day by day and release by release."""
    # Approval day and number of each accepted decision.
    approved = sorted(
        (event.at, record.number)  # the pair sorts by time
        # Every record is read in full, because the approval is in its history.
        for record in (hub.read(str(row["number"])) for row in hub.search(limit=200))
        # One record has at most one approval.
        for event in record.events
        if event.action == "accepted" and record.kind is Kind.ADR  # approvals of decisions
    )

    # One question for one moment.
    def wrong(moment: str) -> bool:
        """Say whether the newest approved decision was not in force."""
        # Approvals up to that moment, oldest first.
        before = [number for at, number in approved if at <= moment]
        # What really counted.
        force = {row["number"] for row in rows(hub, moment)}
        # Before the first approval there is no newest paper, so nobody can be wrong.
        return bool(before) and before[-1] not in force

    # Noon of each day of the year, far from the changes at midnight.
    days = [(day("2026-01-01") + timedelta(days=n, hours=12)).isoformat(timespec="microseconds") for n in range(365)]
    # The moments in which something went to production.
    deployed = [str(row["deployed_at"]) for row in hub.releases()]
    # Counts, not percentages, because the sample is small and invented.
    return {
        "days": len(days),  # the whole year
        "wrong_days": sum(map(wrong, days)),  # days in which the newest paper misleads
        # The total, without which the next count means nothing.
        "releases": len(deployed),
        "wrong_releases": sum(map(wrong, deployed)),  # deployments in which it misleads
    }


# Small helper with the types that the caller needs.
def rows(hub: AdrHub, moment: str) -> list[dict[str, object]]:
    """Return the decisions in force at a stored moment."""
    # The text form of the database becomes a date again.
    decisions = hub.in_force(day(moment[:10]) + timedelta(hours=int(moment[11:13])))["decisions"]
    # in_force() always returns a list here.
    assert isinstance(decisions, list)
    # Ready to compare.
    return decisions


# The same words go to the old and to the new search.
def searches(hub: AdrHub) -> list[dict[str, object]]:
    """Return what each word finds, before and now."""
    # Title and sections of every record, as the old code saw them.
    records = {str(row["number"]): hub.read(str(row["number"])) for row in hub.search(limit=200)}
    # The old function needs only the text.
    texts = {number: (record.title, record.sections) for number, record in records.items()}
    # One result per word.
    return [
        # One row of the comparison table.
        {
            "query": word,  # what the person typed
            # The answer of version 2.
            "before": old_search(texts, word),
            # The answer of version 3, in the order of the numbers.
            "now": sorted(str(row["number"]) for row in hub.search(word)),
        }
        # In the order of the list above.
        for word in ACCENTED + OTHERS
    ]


# Two requests, with the worst order of steps forced by hand.
def forced_overlap(folder: Path) -> list[str]:
    """Let a second request arrive while the first holds its number, and return both numbers."""
    # The first request uses the normal store.
    store = Store(folder / "overlap.db")
    # The numbers, in the order in which they were given.
    given: list[str] = []
    # Nothing is committed until the block ends.
    with store.transaction() as first:
        # The first request reads and writes its number, and then stops for a moment.
        given.append(number(first))
        # The second request arrives now; zero seconds of patience shows the lock at once.
        with closing(sqlite3.connect(store.path, timeout=0, isolation_level=None)) as second:
            # It cannot even start, so it cannot see the old number.
            try:
                # The same first statement as in Store.transaction().
                second.execute("BEGIN IMMEDIATE")
                # Reaching this line would mean that the lock does not work.
                given.append(number(second))
            # This is the expected way.
            except sqlite3.OperationalError:
                # The real store waits up to five seconds here, instead of giving up.
                pass
    # The first request has finished, so the second one gets its turn.
    with store.transaction() as second:
        # It sees the number of the first.
        given.append(number(second))
    # Two requests and two names.
    return given


# Shared by the two requests above.
def number(db: sqlite3.Connection) -> str:
    """Take a number through the function of the store."""
    # Imported names stay few, so the call shows where it comes from.
    from .store import next_number

    # The prefix does not matter here.
    return next_number(db, "ADR-L1")


# Many threads look for an order that the forced case did not think of.
def parallel(folder: Path, proposals: int = 200, threads: int = 8) -> dict[str, object]:
    """Send many proposals at once and count the different numbers."""
    # A hub of its own, so the numbers start at one.
    hub = AdrHub(Store(folder / "parallel.db"))
    # The smallest valid decision.
    text = {"context": "c", "decision": "d", "consequences": "e"}
    # Threads share the hub, as they do inside the web server.
    with ThreadPoolExecutor(threads) as pool:
        # Each call is one complete use case.
        futures = [pool.submit(hub.propose, "ana", Kind.ADR, "Same moment", text, 1) for _ in range(proposals)]
        # result() raises when a proposal failed.
        numbers = {future.result().number for future in futures}
    # The highest number shows that there is no gap.
    return {"proposals": proposals, "threads": threads, "numbers": len(numbers), "last": max(numbers)}


# An attacker with access to the database, but not to the rules.
def attacks(path: Path) -> int:
    """Try to change the past and return how many statements were accepted."""
    # Accepted attacks are counted, refused ones are not.
    count = 0
    # A plain connection has none of the settings of the store.
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        # Each attack starts from the same data.
        for attack in ATTACKS:
            # The change is undone afterwards.
            db.execute("BEGIN")
            # A refused statement raises an error.
            try:
                # The attack itself.
                db.execute(attack)
                # Reaching this line means that the past was changed.
                count += 1
            # The trigger, or the view, said no.
            except sqlite3.DatabaseError:
                # Exactly what we want.
                pass
            # Back to the start.
            db.execute("ROLLBACK")
    # Zero is the goal.
    return count


# The old tables need a few rows, or there is nothing to attack.
def old_file(folder: Path) -> Path:
    """Create a small file with the tables of version 2."""
    # Beside the other temporary files.
    path = folder / "old.db"
    # Closed at the end, so the attack can open it.
    with closing(sqlite3.connect(path)) as db:
        # The original tables and triggers.
        db.executescript(TABLES)
        # Two decisions, so one can replace the other.
        db.executemany("INSERT INTO record VALUES (?, 'Title', '{}', 'ana')", [("A-1",), ("A-2",)])
        # One replacement, which the attack will try to remove.
        db.execute("INSERT INTO link VALUES ('A-2', 'supersedes', 'A-1')")
        # One line of history.
        db.execute("INSERT INTO event VALUES (1, 'A-1', '2026-01-01', 'ana', 'proposed', '')")
        # Keep the rows.
        db.commit()
    # Ready for the attacks.
    return path


# Someone with the file and a database tool can remove the triggers; the seals still tell.
def edited_file(folder: Path) -> int | None:
    """Edit the file behind the back of the hub and return the event that the audit names."""
    # A file of its own, because this one will be damaged.
    store = Store(folder / "edited.db")
    # The invented year.
    seed(store)
    # The attacker opens the file directly.
    with closing(sqlite3.connect(store.path, isolation_level=None)) as db:
        # Without this trigger the text is free.
        db.execute("DROP TRIGGER record_no_update")
        # One date in one decision.
        db.execute("UPDATE record SET title = 'Another choice' WHERE number = 'ADR-L2-0002'")
    # The audit reads the file again.
    with store.transaction(write=False) as db:
        # The id of the first event with a wrong seal.
        return broken_event(db)


# Everything in one dictionary, in the order of the README.
def results() -> dict[str, object]:
    """Run every measure in a temporary folder."""
    # ignore_cleanup_errors helps Windows, which locks files a little longer.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        # All files of this run.
        folder = Path(name)
        # The invented year in a new file.
        store = Store(folder / "sample.db")
        # Twelve records and five releases.
        seed(store)
        # The hub over that file.
        hub = AdrHub(store)
        # Old and new answers for each word.
        cases = searches(hub)
        # The first cases are the words with accents.
        accented = cases[: len(ACCENTED)]
        # The dictionary becomes the file.
        return {
            # The search with accents.
            "accents": {
                "words": len(accented),  # words that are in the sample
                # Words with at least one result in version 2.
                "found_before": sum(bool(case["before"]) for case in accented),
                # Words with at least one result in version 3.
                "found_now": sum(bool(case["now"]) for case in accented),
                "cases": cases,  # every word, for the page and for the test of the simulator
            },
            # Two requests in the worst order.
            "overlap": {"counting": counted_numbers(), "sequence": forced_overlap(folder)},
            # Many requests in any order.
            "parallel": parallel(folder),
            # Attempts to change the past.
            "attacks": {
                "tried": len(ATTACKS),  # three tables, three ways
                # The old tables let most of them pass.
                "accepted_before": attacks(old_file(folder)),
                # The new tables must refuse all of them.
                "accepted_now": attacks(folder / "sample.db"),
                "edited_event": edited_file(folder),  # the first event that the audit names
            },
            # The newest paper against the paper in force.
            "newest": newest(hub),
            # The data of the page.
            "sample": sample(hub),
        }


# The static page works without a server, so it receives the data ready.
def sample(hub: AdrHub) -> dict[str, object]:
    """Return the sky, the texts, the histories and the releases."""
    # Positions and lines, as the live page gets them.
    sky = asdict(hub.graph())
    # Every record in full.
    records = [hub.read(star["number"]) for star in sky["stars"]]
    # Only the fields that the page shows.
    texts = {
        # The number of the record is the key, as in the page.
        record.number: {
            "sections": record.sections,  # for the search in the page
            "level": record.level,  # shown beside the title
            # Date, person, action, reason and target of each event.
            "events": [[e.at[:10], e.actor, e.action, e.reason, e.target] for e in record.events],
        }
        # In the order of the stars.
        for record in records
    }
    # Name and day of each release.
    releases = [[row["name"], str(row["deployed_at"])[:10]] for row in hub.releases()]
    # Ready for JSON.
    return {"sky": sky, "texts": texts, "releases": releases}


# The task calls this function.
def main(path: Path = RESULTS) -> None:
    """Write the results and print a short summary."""
    # All measures run before anything is written.
    found = results()
    # Readable letters and a fixed order make small and honest diffs.
    path.write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    # The sample is long and already on the page.
    summary = {name: value for name, value in found.items() if name != "sample"}
    # ASCII output works in every terminal, also on Windows.
    print(json.dumps(summary, indent=1))


# Times depend on the computer, so they are printed and never written to the results file.
def volume(records: int = 10_000) -> None:
    """Fill a hub with many accepted decisions and print how long the questions take."""
    # The same clean-up as in results().
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        # A hub of its own.
        hub = AdrHub(Store(Path(name) / "volume.db"))
        # Different words, so the index has real work.
        words = ["façade", "queue", "naïve", "branch", "Zürich", "ledger", "consent", "archive"]
        # Time zero of the writing.
        start = time.perf_counter()
        # Each record is two transactions: proposal and acceptance.
        for n in range(records):
            # Two words per record give many combinations.
            text = {"context": f"{words[n % 8]} {words[n // 8 % 8]}", "decision": f"choice {n}", "consequences": "e"}
            # The author proposes.
            number = hub.propose("ana", Kind.ADR, f"Decision about {words[n % 8]}", text, 1).number
            # The second person accepts.
            hub.decide("bia", number, Status.ACCEPTED, "ok")
        # Time per complete decision.
        print(f"{records} decisions written, {(time.perf_counter() - start) / records * 1000:.2f} ms each")
        # The questions that people ask.
        questions: dict[str, Callable[[], object]] = {
            "search for two words": lambda: hub.search("facade zurich"),  # the index answers
            "read one record": lambda: hub.read("ADR-L1-0042"),  # links and history included
            "list what is in force": hub.in_force,  # every decision is in the answer
        }
        # One line per question.
        for label, ask in questions.items():
            # The middle of 21 runs ignores a slow moment of the computer.
            print(f"{label}: {statistics.median(timeit.repeat(ask, number=1, repeat=21)) * 1000:.2f} ms")
        # The audit reads everything.
        with hub.store.transaction(write=False) as db:
            # Two events per decision.
            print(f"verify {2 * records} events: {timeit.timeit(lambda: broken_event(db), number=1):.2f} s")


# Runs only as a command, never on import.
if __name__ == "__main__":
    # python -m adr_hub.demo volume measures times; without a word the results file is written.
    volume() if sys.argv[1:] == ["volume"] else main()
