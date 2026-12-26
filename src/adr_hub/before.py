"""The parts of version 2 that failed, kept small so that anyone can compare.

What it does: repeats the old search, the old tables and the old way to count, exactly as they were.
Who calls it: demo.py and the tests; the hub itself never uses this file.
What it returns: the wrong answers, on purpose.

    json.dumps("façade") -> "fa\\u00e7ade" -> instr(..., "façade") -> 0 -> not found
"""

# The old code stored sections with the default settings of this module.
import json

# The same database as today.
import sqlite3

# The tables of version 2, without the columns that do not matter here.
TABLES = """
-- The text of a decision had no guard at all.
CREATE TABLE record (number TEXT PRIMARY KEY, title TEXT NOT NULL, sections TEXT NOT NULL, author TEXT NOT NULL);
-- Links could disappear without a trace.
CREATE TABLE link (source TEXT, relation TEXT, target TEXT, PRIMARY KEY (source, relation, target));
-- Only the history was guarded.
CREATE TABLE event (id INTEGER PRIMARY KEY, number TEXT, at TEXT, actor TEXT, action TEXT, reason TEXT);
-- This guard works.
CREATE TRIGGER event_no_update BEFORE UPDATE ON event
    BEGIN SELECT RAISE(ABORT, 'the audit trail is append-only'); END;
-- This one works for DELETE, but REPLACE removes the row without waking it.
CREATE TRIGGER event_no_delete BEFORE DELETE ON event
    BEGIN SELECT RAISE(ABORT, 'the audit trail is append-only'); END;
"""


# The defect that started this version.
def old_search(records: dict[str, tuple[str, dict[str, str]]], text: str) -> list[str]:
    """Search titles and sections as version 2 did; records are number -> (title, sections)."""
    # A database in memory is enough for one question.
    db = sqlite3.connect(":memory:")
    # Closed at the end of the function, also after an error.
    try:
        # The two columns that the search read.
        db.execute("CREATE TABLE record (number TEXT, title TEXT, sections TEXT)")
        # json.dumps writes every accented letter as an escape such as \\u00e7, and this is the defect.
        rows = [(number, title, json.dumps(sections)) for number, (title, sections) in records.items()]
        # Same data as in the new store.
        db.executemany("INSERT INTO record VALUES (?, ?, ?)", rows)
        # The original condition, word by word; lower() knows only the letters A to Z.
        sql = "SELECT number FROM record WHERE instr(lower(title), lower(?)) OR instr(lower(sections), lower(?))"
        # The same text for both columns, in a stable order.
        return [row[0] for row in db.execute(sql + " ORDER BY number", (text, text))]
    # The database disappears here.
    finally:
        # Python 3.13 and later warn about connections that stay open.
        db.close()


# The way of version 1, which ADR 0003 replaced; the order of the steps is forced, so luck plays no part.
def counted_numbers() -> list[str]:
    """Give numbers by counting rows while two requests overlap."""
    # One connection can play both requests, because counting takes no lock.
    db = sqlite3.connect(":memory:")
    # Closed at the end of the function, also after an error.
    try:
        # No unique rule, as in version 1.
        db.execute("CREATE TABLE record (number TEXT)")
        # Both requests count before either of them writes.
        counts = [db.execute("SELECT count(*) FROM record").fetchone()[0] for _ in range(2)]
        # Now both write "count plus one".
        db.executemany("INSERT INTO record VALUES (?)", [(f"ADR-{count + 1:04d}",) for count in counts])
        # Two decisions with one name.
        return [row[0] for row in db.execute("SELECT number FROM record")]
    # The database disappears here.
    finally:
        # Python 3.13 and later warn about connections that stay open.
        db.close()
