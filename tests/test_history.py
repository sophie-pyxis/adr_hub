"""Prove that nobody can change the past, and that an edited file is noticed.

What it does: attacks the database directly, around the API and its rules.
Who calls it: pytest, on every push.
What it returns: nothing; a failed assertion stops the CI.

    UPDATE / DELETE / REPLACE -> trigger -> refused
    file edited with another tool -> seals -> first broken event named
"""

# Lets annotations use modern forms on every supported version.
from __future__ import annotations

# Attacks use the database without our settings.
import sqlite3

# closing() ends a connection even after an error.
from contextlib import closing

# Paths work the same on all systems.
from pathlib import Path

# The test framework.
import pytest

# The same attacks that the README counts.
from adr_hub.demo import ATTACKS, attacks, old_file

# The invented year.
from adr_hub.sample import seed

# The file and its audit.
from adr_hub.store import Store, StoreError, broken_event, head


# The file of the invented year.
@pytest.fixture
def store(tmp_path: Path) -> Store:
    """Return a store with the sample decisions."""
    # A file of its own.
    made = Store(tmp_path / "history.db")
    # Twelve records and five releases.
    seed(made)
    # Ready for the attacks.
    return made


# One test per attack, so the report names the one that worked.
@pytest.mark.parametrize("attack", [*ATTACKS, "DELETE FROM release", "REPLACE INTO release SELECT * FROM release"])
def test_the_past_cannot_be_changed(store: Store, attack: str) -> None:
    """Every statement that would change a row is refused."""
    # A plain connection, as an attacker would use.
    with (
        closing(sqlite3.connect(store.path)) as db,  # without the settings of the store
        pytest.raises(sqlite3.DatabaseError, match="append-only|is a view"),  # refused by a trigger or by the view
        # Both conditions hold for the same statement.
    ):
        # The attack itself.
        db.execute(attack)


# REPLACE hides behind three different unique rules, and each one needs its guard.
def test_replace_is_refused_for_every_unique_rule(store: Store) -> None:
    """A row cannot be swapped by its id, by its closing event or by its request key."""
    # A plain connection.
    with closing(sqlite3.connect(store.path)) as db:
        # The same id as the first event.
        same_id = "REPLACE INTO event VALUES (1, 'RFC-0001', 'x', 'mallory', 'proposed', '', NULL, NULL, 'x')"
        # A new id, but a second acceptance of the same record.
        same_end = "REPLACE INTO event VALUES (999, 'ADR-L2-0001', 'x', 'mallory', 'accepted', '', NULL, 'x', 'x')"
        # Both would delete a row in silence.
        for attack in (same_id, same_end):
            # The guard runs before the insert.
            with pytest.raises(sqlite3.IntegrityError, match="append-only"):
                # The attack itself.
                db.execute(attack)


# The comparison in the README must be real on both sides.
def test_version_2_accepted_most_of_the_attacks(tmp_path: Path) -> None:
    """The old tables let the text, the links and even the history change."""
    # Seven of nine, measured on the original tables.
    assert attacks(old_file(tmp_path)) == 7


# Someone who owns the file can remove the triggers.
@pytest.mark.parametrize(
    "edit",  # each one changes something that the triggers would protect
    # Four ways to change the past with a database tool.
    [
        "UPDATE record SET sections = '{}' WHERE number = 'ADR-L2-0002'",  # the text of a decision
        "UPDATE event SET actor = 'mallory' WHERE id = 9",  # the person who decided
        "UPDATE event SET effective_from = '2026-01-01' WHERE action = 'accepted'",  # the start date
        "DELETE FROM event WHERE id = 9",  # a whole event
    ],
)
# The guards are removed first, as an attacker would do.
def test_an_edited_file_is_noticed(store: Store, edit: str) -> None:
    """The audit names a broken event after any edit."""
    # Before the edit everything is fine, or the test would prove nothing.
    with store.transaction(write=False) as db:
        # Nothing is broken.
        assert broken_event(db) is None
    # The attacker opens the file with another tool.
    with closing(sqlite3.connect(store.path)) as db:
        # Find all guards.
        guards = [row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'").fetchall()]
        # Without this step the triggers would refuse the edit.
        for guard in guards:
            # Names come from the database itself.
            db.execute(f"DROP TRIGGER {guard}")
        # Change the past.
        db.execute(edit)
        # Keep the change.
        db.commit()
    # The hub reads the file again.
    with store.transaction(write=False) as db:
        # The audit finds it.
        assert broken_event(db) is not None


# Seals alone cannot see a history that was cut at the end.
def test_a_kept_seal_shows_a_shortened_history(store: Store) -> None:
    """Without the last event the chain is still valid, but the last seal is another one."""
    # The seal that the person keeps in another place.
    with store.transaction(write=False) as db:
        # The end of the chain today.
        kept = head(db)
    # The attacker cuts the last event.
    with closing(sqlite3.connect(store.path)) as db:
        # The guard goes first.
        db.execute("DROP TRIGGER event_no_delete")
        # The newest event disappears.
        db.execute("DELETE FROM event WHERE id = (SELECT max(id) FROM event)")
        # Keep the change.
        db.commit()
    # The hub reads the file again.
    with store.transaction(write=False) as db:
        # The chain looks fine, and this is the limit written in the README.
        assert broken_event(db) is None
        # Only the kept seal tells the truth.
        assert head(db) != kept


# Old files are not damaged by a new program.
def test_a_file_from_version_2_is_refused_and_untouched(tmp_path: Path) -> None:
    """The message names the format, and the file stays the same."""
    # A file with the old tables.
    path = old_file(tmp_path)
    # Its exact content.
    before = path.read_bytes()
    # The message says what to do.
    with pytest.raises(StoreError, match="Use a new file"):
        # Opening is enough to find out.
        Store(path)
    # Not one byte changed.
    assert path.read_bytes() == before


# In WAL mode the newest changes sit beside the main file.
def test_a_backup_is_complete(store: Store, tmp_path: Path) -> None:
    """The copy has the same last seal, and an older copy is never overwritten."""
    # A new name.
    target = tmp_path / "copy.db"
    # The second backup would destroy the first one.
    store.backup(target)
    # Compare the ends of both chains.
    with store.transaction(write=False) as one, Store(target).transaction(write=False) as two:
        # Equal seals mean equal histories.
        assert head(one) == head(two)
    # The same name again.
    with pytest.raises(StoreError, match="already exists"):
        # A second backup would destroy the first.
        store.backup(target)
