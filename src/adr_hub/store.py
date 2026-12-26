"""The SQLite file: facts that only grow, and views that read them.

What it does: keeps records, events and releases, gives numbers and searches the text.
Who calls it: service.py, always inside one `transaction()` per use case.
What it returns: the dataclasses of domain.py; `Busy` or `StoreError` when the file cannot serve.

    record + event + release (append-only)
         |        |
         |        +--> view state (status, period) and view link (graph)
         +--> search_index (FTS5, without accents)
"""

# Lets a class name another one that is defined later.
from __future__ import annotations

# SHA-256 makes the fingerprint of each event.
import hashlib

# Sections are stored as JSON text.
import json

# os creates the file with private permissions.
import os

# The database ships with Python, so there is nothing to install.
import sqlite3

# A clock for the patience, and a pause between two attempts.
import time

# The type of a function that yields once.
from collections.abc import Iterator

# closing() ends a connection even after an error.
from contextlib import closing, contextmanager

# Paths work the same on all systems.
from pathlib import Path

# The record shapes; storage knows the domain, never the reverse.
from .domain import EVIDENCE_LINKED, RELATED, Event, Kind, Link, Record, Status

# The safe query builder.
from .text import query

# Written into the file, so another shape of tables is noticed at once.
VERSION = 3
# Five seconds of waiting for another writer; a normal write takes milliseconds.
WAIT = 5.0

# Tables that only grow, with the test that finds a row about to be replaced.
APPEND_ONLY = {
    # A repeated request key would also replace a row, so it is tested too.
    "record": "number = NEW.number OR (author = NEW.author AND request_key = NEW.request_key)",
    # A second acceptance would replace the first one through the unique index.
    "event": f"id = NEW.id OR (NEW.action IN ('{Status.ACCEPTED}', '{Status.REJECTED}', '{Status.SUPERSEDED}') "
    # One closing event of each type per record.
    "AND number = NEW.number AND action = NEW.action)",
    # A release goes to production once under one name.
    "release": "name = NEW.name",
}

# The comments inside the SQL explain each column.
SCHEMA = f"""
-- The last number given for each prefix; the only table that changes.
CREATE TABLE sequence (prefix TEXT PRIMARY KEY, last INTEGER NOT NULL);
-- What was proposed, word by word. There is no status here on purpose.
CREATE TABLE record (
    number      TEXT PRIMARY KEY,                -- ADR-L3-0002
    kind        TEXT NOT NULL,                   -- adr, rfc or evidence
    level       INTEGER,                         -- 1 to 5, only for an adr
    title       TEXT NOT NULL,                   -- one line
    sections    TEXT NOT NULL,                   -- JSON object, letters kept as they are
    author      TEXT NOT NULL,                   -- the person behind the key
    created_at  TEXT NOT NULL,                   -- UTC, fixed width, so text order is time order
    request_key TEXT,                            -- the same key means the same request
    UNIQUE (author, request_key)                 -- a retry cannot create a second record
);
-- Everything that happened. Status, period and graph are read from here.
CREATE TABLE event (
    id             INTEGER PRIMARY KEY,          -- order in the whole hub
    number         TEXT NOT NULL REFERENCES record(number),
    at             TEXT NOT NULL,                -- when the hub learned it
    actor          TEXT NOT NULL,                -- who did it
    action         TEXT NOT NULL,                -- a status or a kind of link
    reason         TEXT NOT NULL,                -- why
    target         TEXT REFERENCES record(number), -- the other end of a link
    effective_from TEXT,                         -- when it starts to count
    hash           TEXT NOT NULL                 -- covers this row and all rows before it
);
-- Reading one record must not scan the whole history.
CREATE INDEX event_number ON event (number, id);
-- The same for links that arrive from other records.
CREATE INDEX event_target ON event (target) WHERE target IS NOT NULL;
-- A record is accepted, rejected or superseded once, even if the code has a fault.
CREATE UNIQUE INDEX event_closing ON event (number, action)
    WHERE action IN ('{Status.ACCEPTED}', '{Status.REJECTED}', '{Status.SUPERSEDED}');
-- What was put in production, and when.
CREATE TABLE release (
    name        TEXT PRIMARY KEY,                -- for example app 1.5.0
    deployed_at TEXT NOT NULL,                   -- UTC
    recorded_by TEXT NOT NULL,                   -- the person behind the key
    recorded_at TEXT NOT NULL                    -- UTC
);
-- Words without accents: remove_diacritics 2 covers all Latin letters with marks.
CREATE VIRTUAL TABLE search_index USING fts5(number, title, body, tokenize = 'unicode61 remove_diacritics 2');
-- Status and period follow from the events, so they cannot disagree with the history.
CREATE VIEW state AS
SELECT record.*,
       CASE WHEN ended.id    IS NOT NULL THEN '{Status.SUPERSEDED}'
            WHEN refused.id  IS NOT NULL THEN '{Status.REJECTED}'
            WHEN approved.id IS NOT NULL THEN '{Status.ACCEPTED}'
            ELSE '{Status.PROPOSED}' END AS status,
       approved.effective_from AS effective_from,
       ended.effective_from    AS effective_until
FROM record
LEFT JOIN event AS approved ON approved.number = record.number AND approved.action = '{Status.ACCEPTED}'
LEFT JOIN event AS refused  ON refused.number  = record.number AND refused.action  = '{Status.REJECTED}'
LEFT JOIN event AS ended    ON ended.number    = record.number AND ended.action    = '{Status.SUPERSEDED}';
-- The graph is also a reading of the events: nobody can cut a line without cutting the history.
CREATE VIEW link AS
SELECT target AS source, 'supports' AS relation, number AS target FROM event WHERE action = '{EVIDENCE_LINKED}'
UNION ALL
SELECT target, 'supersedes', number FROM event WHERE action = '{Status.SUPERSEDED}'
UNION ALL
SELECT number, 'relates to', target FROM event WHERE action = '{RELATED}';
-- The number that tells which shape this file has.
PRAGMA user_version = {VERSION};
"""

# One trigger refuses each way to change a row; REPLACE deletes rows without a delete trigger, so it has its own.
GUARDS = "".join(
    # The WHEN test finds the row that REPLACE would remove in silence.
    f"""
CREATE TRIGGER {table}_no_replace BEFORE INSERT ON {table} WHEN EXISTS (SELECT 1 FROM {table} WHERE {same})
    BEGIN SELECT RAISE(ABORT, 'history is append-only'); END;
CREATE TRIGGER {table}_no_update BEFORE UPDATE ON {table}
    BEGIN SELECT RAISE(ABORT, 'history is append-only'); END;
CREATE TRIGGER {table}_no_delete BEFORE DELETE ON {table}
    BEGIN SELECT RAISE(ABORT, 'history is append-only'); END;
"""
    # The same three guards for each table of facts.
    for table, same in APPEND_ONLY.items()
)

# Two time axes: `at` is the moment of the question, `known` is what the hub had recorded by then.
IN_FORCE = f"""
SELECT record.number, record.title, record.level,
       approved.effective_from,
       ended.effective_from AS effective_until   -- empty while nothing has replaced it
FROM event AS approved
JOIN record ON record.number = approved.number AND record.kind = '{Kind.ADR}'
LEFT JOIN event AS ended
       ON ended.number = approved.number AND ended.action = '{Status.SUPERSEDED}' AND ended.at <= :known
WHERE approved.action = '{Status.ACCEPTED}'
  AND approved.at <= :known                      -- the approval was already recorded
  AND approved.effective_from <= :at             -- the start is included
  AND (ended.effective_from IS NULL OR :at < ended.effective_from)  -- the end is not included
ORDER BY record.number
"""


# The file cannot be used at all; the message says what to do.
class StoreError(RuntimeError):
    """This database file or this SQLite build cannot serve the hub."""


# Another writer held the lock for too long; trying again is safe.
class Busy(RuntimeError):
    """The database is busy; the change was not made."""


# FTS5 is optional in SQLite, so it is tested and not assumed.
def check_fts5(db: sqlite3.Connection) -> None:
    """Stop with a clear message when this Python has no full-text search."""
    # Creating a temporary table is the only test that covers the tokenizer too.
    try:
        # The table lives in memory and disappears with the connection.
        db.execute("CREATE VIRTUAL TABLE temp.probe USING fts5(x, tokenize = 'unicode61 remove_diacritics 2')")
    # "no such module" or "error in tokenizer constructor".
    except sqlite3.OperationalError as error:
        # The version helps the person to find a better build.
        raise StoreError(
            # Say what is missing and how to solve it.
            f"SQLite {sqlite3.sqlite_version} in this Python has no FTS5 search with accents ({error}). "
            # These builds were checked in the CPython source.
            "Use Python from python.org or from uv, or a system SQLite 3.27 or newer built with FTS5."
            # The original error stays visible for a developer.
        ) from error


# One object per file; it holds no connection, so threads never share one.
class Store:
    """Opens the file and gives one transaction at a time."""

    # Prepares the file on first use.
    def __init__(self, path: Path | str) -> None:
        """Create the file when it is missing, and refuse a file of another version."""
        # sqlite3 accepts text on every system.
        self.path = str(path)
        # The file is born private; SQLite gives the same mode to its helper files.
        os.close(os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600))
        # This connection only prepares the file.
        with closing(self.connect()) as db:
            # A build without FTS5 stops here and not at the first search.
            check_fts5(db)
        # The write lock stops two processes from creating the tables at the same time.
        with self.transaction() as db:
            # Zero means that nobody has written a version.
            version = db.execute("PRAGMA user_version").fetchone()[0]
            # An empty file has no tables at all.
            empty = db.execute("SELECT count(*) FROM sqlite_master").fetchone()[0] == 0
            # Only an empty file receives the tables.
            if empty:
                # One statement at a time keeps them inside this transaction.
                for statement in statements(SCHEMA + GUARDS):
                    # A failure here undoes the whole creation.
                    db.execute(statement)
            # A file from version 2 has other tables, and guessing would damage it.
            elif version != VERSION:
                # The file is left exactly as it was.
                raise StoreError(f"{self.path} has format {version}, and this program needs {VERSION}. Use a new file.")
        # From here on, readers and the writer do not block each other.
        self.use_wal()

    # Apart from __init__, so a test can call it at the worst moment.
    def use_wal(self) -> None:
        """Switch the file to the write-ahead log; the setting stays in the file."""
        # Outside a transaction, because SQLite refuses to change the mode inside one.
        with closing(self.connect()) as db:
            # The same patience as for a normal write.
            deadline = time.monotonic() + WAIT
            # The mode can only change while nobody else uses the file, and SQLite does not wait here by itself.
            while True:
                # Another process may be creating the same file right now.
                try:
                    # When the file has this mode already, nothing is written.
                    db.execute("PRAGMA journal_mode = WAL")
                    # The file is ready.
                    return
                # The file is in use.
                except sqlite3.OperationalError:
                    # After the last chance the error is real.
                    if time.monotonic() > deadline:
                        # The original message says what happened.
                        raise
                    # A short pause lets the other process finish.
                    time.sleep(0.02)

    # A method of its own, so a test can watch and pause the connection.
    def connect(self) -> sqlite3.Connection:
        """Open a connection with the settings that every use needs."""
        # isolation_level=None leaves BEGIN and COMMIT to this class.
        db = sqlite3.connect(self.path, timeout=WAIT, isolation_level=None)
        # Columns by name keep the queries readable.
        db.row_factory = sqlite3.Row
        # SQLite checks references only when asked, and only per connection.
        db.execute("PRAGMA foreign_keys = ON")
        # The caller closes it.
        return db

    # A write takes the lock first; a read takes a snapshot and no lock.
    @contextmanager
    def transaction(self, write: bool = True) -> Iterator[sqlite3.Connection]:
        """Give a connection whose changes are all kept or all undone."""
        # Closed at the end, whatever happens.
        with closing(self.connect()) as db:
            # Only the errors of SQLite are translated.
            try:
                # IMMEDIATE takes the write lock before the first read, so two requests never see the same last number.
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                # The use case runs here.
                yield db
                # From this point the change is on the disk.
                db.execute("COMMIT")
            # The lock did not become free in time.
            except sqlite3.OperationalError as error:
                # The low byte is the family of the error; zero stands for an error without a code.
                if getattr(error, "sqlite_errorcode", 0) & 0xFF != sqlite3.SQLITE_BUSY:
                    # Never hide a real fault behind "busy".
                    raise
                # The API answers 503, and the client may repeat.
                raise Busy("another change is being written; try again") from error
            # Runs after success too, and then there is nothing to undo.
            finally:
                # After a failure the transaction is still open.
                if db.in_transaction:
                    # Nothing of a failed use case remains.
                    db.execute("ROLLBACK")

    # Copying the file by hand would miss the changes that still sit in the -wal file.
    def backup(self, target: Path) -> None:
        """Write a complete copy while the hub is running."""
        # Never overwrite an older backup by accident.
        if target.exists():
            # The person chooses another name.
            raise StoreError(f"{target} already exists")
        # The copy is as private as the original.
        os.close(os.open(target, os.O_RDWR | os.O_CREAT, 0o600))
        # SQLite copies page by page and includes recent changes.
        with closing(self.connect()) as source, closing(sqlite3.connect(target)) as copy:
            # The copy is consistent even when somebody writes meanwhile.
            source.backup(copy)


# executescript() would commit on its own, so the text is cut here.
def statements(script: str) -> Iterator[str]:
    """Split a script into complete statements; triggers contain semicolons."""
    # Lines wait here until they form a statement.
    buffer = ""
    # Go line by line, because no statement of ours shares a line with another.
    for line in script.splitlines(keepends=True):
        # Add the line first, then ask.
        buffer += line
        # SQLite itself knows where a trigger ends.
        if sqlite3.complete_statement(buffer):
            # Hand over one statement.
            yield buffer
            # Start the next one.
            buffer = ""


# One atomic step: read, add one and write.
def next_number(db: sqlite3.Connection, prefix: str) -> str:
    """Take the next number of a prefix; an undone transaction gives it back."""
    # The row is created at one, or moved up by one.
    row = db.execute(
        # RETURNING gives the new value without a second query.
        "INSERT INTO sequence VALUES (?, 1) ON CONFLICT (prefix) DO UPDATE SET last = last + 1 RETURNING last",
        # The prefix is a value, never part of the SQL text.
        (prefix,),
        # The statement returns exactly one row.
    ).fetchone()
    # Four digits keep the text order equal to the number order up to 9999.
    return f"{prefix}-{row['last']:04d}"


# The search text goes in with the record, so the two can never differ.
def insert(db: sqlite3.Connection, record: dict[str, object], sections: dict[str, str]) -> None:
    """Write a record and its search text."""
    # ensure_ascii=False keeps "ç" as "ç"; the default wrote \\u00e7 and search missed the word.
    values = record | {"sections": json.dumps(sections, ensure_ascii=False)}
    # Named values make a wrong order impossible.
    db.execute(
        # One name per column of the table.
        "INSERT INTO record VALUES (:number, :kind, :level, :title, :sections, :author, :created_at, :request_key)",
        # The dictionary has exactly these keys.
        values,
    )
    # Only the texts are indexed, never the section names or JSON signs.
    body = "\n".join(sections.values())
    # The number is searchable, because people paste it.
    db.execute("INSERT INTO search_index VALUES (?, ?, ?)", (record["number"], record["title"], body))


# The heart of the audit: history only grows, and each step seals the ones before.
def add_event(
    # The open transaction.
    db: sqlite3.Connection,
    # The record that it happened to.
    number: str,
    # The present moment, in UTC.
    at: str,
    # The person behind the key.
    actor: str,
    # A status or a kind of link.
    action: str,
    # The words of the person.
    reason: str = "",
    # The other record of a link.
    target: str | None = None,
    # When the change starts to count.
    effective_from: str | None = None,
) -> None:
    """Append one event and seal it with the hash of the one before."""
    # The write lock guarantees that nobody appends in between.
    last = db.execute("SELECT id, at, hash FROM event ORDER BY id DESC LIMIT 1").fetchone()
    # A computer clock can jump back; history may not.
    at = max(at, last["at"]) if last else at
    # Ids are given here, because the hash needs them before the insert.
    row = (last["id"] + 1 if last else 1, number, at, actor, action, reason, target, effective_from)
    # The seal joins the previous seal, this event and the text of the record.
    digest = seal(last["hash"] if last else "", row, content(db, number))
    # Nine values for the nine columns.
    db.execute("INSERT INTO event VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (*row, digest))


# Changing one letter of a record must break the chain, so the record is part of it.
def content(db: sqlite3.Connection, number: str) -> tuple[object, ...]:
    """Return the stored columns of a record, for the seal."""
    # All columns, in the order of the table.
    row = db.execute("SELECT * FROM record WHERE number = ?", (number,)).fetchone()
    # A missing record gives an empty value, which also breaks the chain.
    return tuple(row) if row else ()


# JSON gives one exact text for one set of values, with no doubt about separators.
def seal(previous: str, row: tuple[object, ...], record: tuple[object, ...]) -> str:
    """Return the SHA-256 of the previous seal, the event and its record."""
    # The previous seal makes each event depend on all the earlier ones.
    return hashlib.sha256(json.dumps([previous, row, record]).encode()).hexdigest()


# Triggers stop programs; this check finds a person who edited the file itself.
def broken_event(db: sqlite3.Connection) -> int | None:
    """Return the id of the first event whose seal is wrong, or nothing."""
    # The first event has no seal before it.
    previous = ""
    # Recalculate every seal in order.
    for row in db.execute("SELECT * FROM event ORDER BY id").fetchall():
        # Split the stored seal from the values that it covers.
        *values, stored = tuple(row)
        # The same calculation as in add_event().
        if seal(previous, tuple(values), content(db, row["number"])) != stored:
            # Everything before this id is still good.
            return int(row["id"])
        # The next event builds on this seal.
        previous = stored
    # Nothing was changed.
    return None


# Keep this value somewhere else, and a rewritten file cannot pass for the original.
def head(db: sqlite3.Connection) -> str:
    """Return the last seal, which stands for the whole history."""
    # The newest event has the highest id.
    row = db.execute("SELECT hash FROM event ORDER BY id DESC LIMIT 1").fetchone()
    # A new hub has no history.
    return str(row["hash"]) if row else ""


# One record needs three small queries, all inside one snapshot.
def fetch(db: sqlite3.Connection, number: str) -> Record | None:
    """Return a record with its links and history, or nothing."""
    # The view adds status and period to the columns.
    row = db.execute("SELECT * FROM state WHERE number = ?", (number,)).fetchone()
    # The service decides what a missing record means.
    if row is None:
        # Nothing is not an error at this level.
        return None
    # Links from both directions, in a stable order.
    links = db.execute(
        # A link belongs to both of its ends.
        "SELECT * FROM link WHERE source = ? OR target = ? ORDER BY source, relation, target",
        # The same number for both ends.
        (number, number),
    )
    # The oldest event comes first, as in a story.
    events = db.execute(
        # The number is left out, because the record already says it.
        "SELECT id, at, actor, action, reason, target, effective_from, hash FROM event WHERE number = ? ORDER BY id",
        # One value, as a tuple.
        (number,),
    )
    # Text from the database becomes typed values here.
    return Record(
        # The identity of the record.
        number=row["number"],
        # The enum refuses a word that the domain does not know.
        kind=Kind(row["kind"]),
        # Empty for questions and evidence.
        level=row["level"],
        # The name of the choice.
        title=row["title"],
        # The texts, by section.
        sections=json.loads(row["sections"]),
        # Needed by the rule of the second person.
        author=row["author"],
        # The day of the proposal.
        created_at=row["created_at"],
        # Calculated by the view.
        status=Status(row["status"]),
        # Start of the period.
        effective_from=row["effective_from"],
        # End of the period.
        effective_until=row["effective_until"],
        # Fixed tuples, because a record is a snapshot.
        links=tuple(Link(**link) for link in map(dict, links)),
        # The same for the history.
        events=tuple(Event(**event) for event in map(dict, events)),
    )


# Lists carry less than a full record, so they stay fast.
def search(db: sqlite3.Connection, text: str, status: str | None, limit: int) -> list[dict[str, object]]:
    """Find records by words, best match first; without words, newest first."""
    # What a list shows about each record.
    columns = "state.number, kind, level, state.title, status, author, created_at, effective_from, effective_until"
    # The same optional filter serves both queries.
    chosen = "(:status IS NULL OR status = :status)"
    # Values travel apart from the SQL text.
    values = {"words": query(text), "status": status, "limit": limit}
    # Text with signs only asks for something that cannot exist.
    if text.strip() and not values["words"]:
        # An empty answer is honest; the full list would look like a match.
        return []
    # With words, the index does the work.
    if values["words"]:
        # rank is the relevance that FTS5 calculates (BM25); the number breaks ties.
        sql = (
            # The join adds the state to each hit.
            f"SELECT {columns} FROM search_index JOIN state ON state.number = search_index.number "
            # MATCH receives the safe query as a value.
            f"WHERE search_index MATCH :words AND {chosen} ORDER BY rank, state.number LIMIT :limit"
        )
    # Without words, people want to see what is new.
    else:
        # The number breaks ties between records of the same moment.
        sql = f"SELECT {columns} FROM state WHERE {chosen} ORDER BY created_at DESC, number DESC LIMIT :limit"
    # Plain dictionaries go straight to JSON.
    return [dict(row) for row in db.execute(sql, values)]


# The question of the whole project.
def in_force(db: sqlite3.Connection, at: str, known: str) -> list[dict[str, object]]:
    """Return the decisions that counted at a moment, as far as was known at another."""
    # The query is a constant above, with its reasons.
    return [dict(row) for row in db.execute(IN_FORCE, {"at": at, "known": known})]


# The drawing needs all lines, not only those of one record.
def links(db: sqlite3.Connection) -> list[dict[str, object]]:
    """Return every line of the graph in a stable order."""
    # The view reads the events.
    return [dict(row) for row in db.execute("SELECT * FROM link ORDER BY source, relation, target")]


# A release is a fact about production, apart from any decision.
def releases(db: sqlite3.Connection) -> list[dict[str, object]]:
    """Return the releases in the order in which they reached production."""
    # The name breaks ties between releases of the same moment.
    return [dict(row) for row in db.execute("SELECT * FROM release ORDER BY deployed_at, name")]
