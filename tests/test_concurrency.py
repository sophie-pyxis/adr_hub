"""Prove the numbering when requests overlap, by forcing the overlap and not by luck.

What it does: stops one request in the middle, starts another, and watches what the second one sees.
Who calls it: pytest, on every push.
What it returns: nothing; a failed assertion stops the CI.

    first :  BEGIN IMMEDIATE -> number 1 -> (stopped) ------------> COMMIT
    second:                                 BEGIN IMMEDIATE (waits) ------> number 2
"""

# Lets annotations use modern forms on every supported version.
from __future__ import annotations

# The statements that a connection runs can be watched.
import sqlite3

# A test with several processes starts real programs.
import subprocess

# The same Python runs the other processes.
import sys

# Events stop and start threads at exact points.
import threading

# Threads send requests at the same time.
from concurrent.futures import ThreadPoolExecutor

# closing() ends a connection even after an error.
from contextlib import closing

# Paths work the same on all systems.
from pathlib import Path

# The test framework.
import pytest

# The type of the client.
from fastapi.testclient import TestClient

# The old way to count.
from adr_hub.before import counted_numbers

# Kinds and states of the domain.
from adr_hub.domain import Kind, RuleBroken, Status

# The use cases.
from adr_hub.service import AdrHub

# The file, its error and the function that gives numbers.
from adr_hub.store import Busy, Store, broken_event, next_number

# Helpers shared by the tests.
from conftest import BASIC, adr, get


# A store that tells the test when a request tries to start writing.
class WatchedStore(Store):
    """Raises a flag when BEGIN IMMEDIATE is about to run in a watched thread."""

    # Set by the test before the second request starts.
    watched = ""
    # The flag that the test waits for.
    arrived = threading.Event()

    # Every connection of the store comes from here.
    def connect(self) -> sqlite3.Connection:
        """Open a connection that reports its statements."""
        # The normal connection.
        db = super().connect()
        # Only the second request is interesting.
        if threading.current_thread().name == self.watched:
            # SQLite calls this function before each statement.
            db.set_trace_callback(lambda sql: self.arrived.set() if sql == "BEGIN IMMEDIATE" else None)
        # The store goes on as usual.
        return db


# The proof does not depend on speed: the overlap is certain.
def test_a_second_request_waits_for_the_first_number(tmp_path: Path) -> None:
    """The second request arrives while the first holds number one, and gets number two."""
    # The watched file.
    store = WatchedStore(tmp_path / "watched.db")
    # A fresh flag for this test.
    store.arrived = threading.Event()
    # The name of the thread of the second request.
    store.watched = "second"
    # The number that the second request receives.
    result: list[str] = []

    # The complete use case, in another thread.
    def propose() -> None:
        """Send the second proposal."""
        # The normal path, with nothing special for the test.
        result.append(AdrHub(store).propose("ana", Kind.ADR, "Second", BASIC, 1).number)

    # The thread carries the watched name.
    second = threading.Thread(target=propose, name="second")
    # The first request is written by hand, so it can stop in the middle.
    with store.transaction() as db:
        # It has its number and has not committed.
        assert next_number(db, "ADR-L1") == "ADR-L1-0001"
        # Now the second request starts.
        second.start()
        # Wait until it asks for the lock.
        assert store.arrived.wait(5)
        # Give it time to pass the lock, if the lock were broken.
        second.join(0.2)
        # It is still waiting, so it has seen nothing.
        assert second.is_alive() and result == []
    # The first request has committed, so the second one can finish.
    second.join(5)
    # The next number, with no repetition.
    assert result == ["ADR-L1-0002"]


# A test that cannot fail proves nothing, so the same overlap runs against the old way.
def test_counting_rows_repeats_a_number() -> None:
    """With the same order of steps, counting gives two decisions one name."""
    # Both requests counted zero rows.
    assert counted_numbers() == ["ADR-0001", "ADR-0001"]


# Two approvers press different buttons at the same moment.
def test_two_approvers_cannot_both_win(hub: AdrHub) -> None:
    """One decision is recorded, and the other person learns that it is too late."""
    # Many rounds, because each one is a different race.
    for _ in range(20):
        # A new proposal.
        number = hub.propose("ana", Kind.ADR, "Same moment", BASIC, 1).number
        # Both threads leave the gate together.
        gate = threading.Barrier(2)

        # One click of one approver.
        def click(who: str, status: Status, number: str = number, gate: threading.Barrier = gate) -> bool:
            """Decide, and say whether it worked."""
            # Wait for the other person.
            gate.wait()
            # One of the two must fail.
            try:
                # The normal use case.
                hub.decide(who, number, status, "now")
            # The other person was first.
            except RuleBroken:
                # This click changed nothing.
                return False
            # This click counts.
            return True

        # Two people at the same time.
        with ThreadPoolExecutor(2) as pool:
            # One accepts and the other rejects.
            clicks = [pool.submit(click, "bia", Status.ACCEPTED), pool.submit(click, "dora", Status.REJECTED)]
        # Exactly one of them worked.
        assert sorted(done.result() for done in clicks) == [False, True]
        # The history has the proposal and one decision.
        assert len(hub.read(number).events) == 2


# Threads share one Python; processes share only the file.
def test_several_processes_share_one_sequence(tmp_path: Path) -> None:
    """Four programs that write at once get forty different numbers, and the seals stay valid."""
    # Each program writes ten proposals and prints their numbers.
    program = (
        # The database creates its tables in this race too.
        "import sys; from adr_hub.domain import Kind; from adr_hub.service import AdrHub; "
        # The file arrives as the first word of the command line.
        "from adr_hub.store import Store; "
        # The normal use case.
        "hub = AdrHub(Store(sys.argv[1])); text = dict(context='c', decision='d', consequences='e'); "
        # One number per line.
        "[print(hub.propose('ana', Kind.ADR, 'Same moment', text, 1).number) for _ in range(10)]"
    )
    # One file for all of them.
    path = tmp_path / "shared.db"
    # The command of each program.
    command = [sys.executable, "-c", program, str(path)]
    # All start before anyone is awaited.
    running = [subprocess.Popen(command, stdout=subprocess.PIPE, text=True) for _ in range(4)]
    # communicate() waits for the end and closes the pipes.
    numbers = [number for process in running for number in process.communicate(timeout=30)[0].split()]
    # Forty numbers from one to forty.
    assert sorted(numbers) == [f"ADR-L1-{n:04d}" for n in range(1, 41)]
    # The chain of seals is also a sequence that a race could break.
    with Store(path).transaction(write=False) as db:
        # Every event builds on the one before.
        assert broken_event(db) is None


# Found by the test above, which failed twice in 480 starts; here the bad moment is certain.
def test_opening_a_new_file_waits_for_another_process(tmp_path: Path) -> None:
    """SQLite does not wait by itself when the journal mode changes, so the store must do it."""
    # A complete file.
    store = Store(tmp_path / "new.db")
    # Another process that works on the file before it has the new mode.
    other = sqlite3.connect(store.path, isolation_level=None, check_same_thread=False)
    # The mode of a file that was created a moment ago.
    other.execute("PRAGMA journal_mode = DELETE")
    # The other process is writing.
    other.execute("BEGIN IMMEDIATE")
    # It finishes a little later.
    finish = threading.Timer(0.2, other.execute, ["COMMIT"])
    # The clock starts now.
    finish.start()
    # Without patience this line raises "database is locked".
    store.use_wal()
    # The timer thread has ended.
    finish.join()
    # Python warns about connections that stay open.
    other.close()
    # An old connection remembers the old mode, so a new one is asked.
    with closing(store.connect()) as fresh:
        # The file itself carries the mode.
        assert fresh.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


# Failed on version 2: a read took the write lock and waited ten seconds.
def test_readers_do_not_wait_for_a_writer(client: TestClient, hub: AdrHub) -> None:
    """While somebody writes, everybody else can read the last complete state."""
    # Something to read during the write.
    number = adr(client).json()["number"]
    # A writer that has not finished.
    with hub.store.transaction() as db:
        # An unfinished change.
        next_number(db, "ADR-L1")
        # A read of one record.
        assert get(client, f"/records/{number}").status_code == 200
        # The monitor is not blocked either.
        assert client.get("/health").status_code == 200


# A writer that never ends must not turn into an error 500.
def test_a_busy_database_is_a_503(client: TestClient, hub: AdrHub, monkeypatch: pytest.MonkeyPatch) -> None:
    """The client learns that the change was not made and that a retry is safe."""
    # Do not wait five seconds in a test.
    monkeypatch.setattr("adr_hub.store.WAIT", 0.05)
    # Another writer holds the lock.
    with hub.store.transaction():
        # A proposal at this moment.
        response = adr(client)
    # The right code and the right hint.
    assert (response.status_code, response.headers["retry-after"]) == (503, "1")
    # The number was not used.
    assert adr(client).json()["number"] == "ADR-L1-0001"


# A half finished change must leave nothing behind.
def test_a_failure_half_way_leaves_nothing(hub: AdrHub, monkeypatch: pytest.MonkeyPatch) -> None:
    """When the event cannot be written, the record, the number and the search text disappear too."""

    # Takes the place of the last step.
    def fail(*_: object) -> None:
        """Fail as a full disk would."""
        # The words of SQLite for a full disk.
        raise sqlite3.OperationalError("database or disk is full")

    # Only during this block.
    with monkeypatch.context() as patch:
        # The history cannot be written.
        patch.setattr("adr_hub.service.db_.add_event", fail)
        # The use case fails.
        with pytest.raises(sqlite3.OperationalError):
            # Record and number were already written at this point.
            hub.propose("ana", Kind.ADR, "Half way", BASIC, 1)
    # The search finds nothing.
    assert hub.search("half") == []
    # The number is given again.
    assert hub.propose("ana", Kind.ADR, "Complete", BASIC, 1).number == "ADR-L1-0001"


# Named here because the API test above only sees the code.
def test_busy_is_an_error_of_its_own(hub: AdrHub, monkeypatch: pytest.MonkeyPatch) -> None:
    """The store turns the lock error of SQLite into a named error."""
    # Do not wait five seconds in a test.
    monkeypatch.setattr("adr_hub.store.WAIT", 0.05)
    # One writer inside, another at the door.
    with hub.store.transaction(), pytest.raises(Busy), hub.store.transaction():
        # Reaching this line would mean two writers at once.
        pytest.fail("two writers at the same time")
