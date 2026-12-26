"""Prove that search finds what people type, and nothing that they did not ask for.

What it does: searches with accents, without them, in capitals and with signs of the query language.
Who calls it: pytest, on every push.
What it returns: nothing; a failed assertion stops the CI.

    "façade" / "FACADE" / "faça" -> the same record
"""

# Lets annotations use modern forms on every supported version.
from __future__ import annotations

# A fake connection stands for a build without FTS5.
import sqlite3

# Unicode can write one letter in two ways.
import unicodedata

# The test framework.
import pytest

# The type of the client.
from fastapi.testclient import TestClient

# The old behaviour, for comparison.
from adr_hub.before import old_search

# Kinds of the domain.
from adr_hub.domain import Kind

# The use cases.
from adr_hub.service import AdrHub

# The check of the build.
from adr_hub.store import StoreError, check_fts5

# The query builder.
from adr_hub.text import query

# Helpers shared by the tests.
from conftest import BASIC, accept, adr, get

# The last word is Portuguese for "migration", and it is the search that people reported as broken.
TEXT = BASIC | {"context": "A façade hides the naïve file in São Paulo. The team calls it migração."}


# Failed on version 2 with zero results.
@pytest.mark.parametrize(
    "typed",  # what a person may type for the same word
    # Accents, no accents, capitals, a prefix, two words, and separate accent marks.
    ["migração", "façade", "facade", "FAÇADE", "Faça", "naïve façade", unicodedata.normalize("NFD", "façade")],
)
# Each way of typing must lead to the same record.
def test_accented_words_in_sections_are_found(hub: AdrHub, typed: str) -> None:
    """Accents, capitals, order and Unicode form make no difference."""
    # One record with the sentence.
    number = hub.propose("ana", Kind.ADR, "Move the core", TEXT, 1).number
    # It is found.
    assert [row["number"] for row in hub.search(typed)] == [number]


# The proof that the old code had the defect, on the same text.
def test_version_2_could_not_find_them() -> None:
    """The old search saw the escape signs of JSON and not the letters."""
    # The same record in the form of the old function.
    records = {"ADR-L1-0001": ("Move the core", TEXT)}
    # The accented word is lost.
    assert old_search(records, "façade") == []
    # A word without accents was found, so the old function itself works.
    assert old_search(records, "hides") == ["ADR-L1-0001"]


# Failed on version 2: lower() of SQLite knows only the letters A to Z.
def test_capitals_with_accents_in_titles_are_found(hub: AdrHub) -> None:
    """A title in capitals is found by a word in small letters."""
    # Some teams write titles this way.
    hub.propose("ana", Kind.ADR, "MOVE SÃO PAULO TO THE FAÇADE", BASIC, 1)
    # Small letters find it.
    assert len(hub.search("façade")) == 1


# Failed on version 2: the names of the fields were part of the searched text.
def test_field_names_are_not_content(hub: AdrHub) -> None:
    """Searching for the word 'consequences' finds texts, not JSON fields."""
    # Every decision has a section with this name.
    hub.propose("ana", Kind.ADR, "Move the core", BASIC, 1)
    # No text has the word.
    assert hub.search("consequences") == []


# Each of these means something to FTS5 or to SQL.
@pytest.mark.parametrize(
    "typed",  # operators, unfinished quotes, column names and wild cards
    # Ten inputs, and only three of them ask for a word that is there.
    ['"', "*", "core OR 1=1", "title:core", "NEAR(core move)", "core*", "^core", "-core", "'; DROP record; --", "%"],
)
# Each of them would change the meaning of an unsafe query.
def test_signs_of_the_query_language_are_only_text(hub: AdrHub, typed: str) -> None:
    """No text can break the search or use its operators."""
    # A record that a working operator would find.
    hub.propose("ana", Kind.ADR, "Move the core", BASIC, 1)
    # Words like OR and NEAR are searched as words.
    found = hub.search(typed)
    # Only inputs whose words are all in the record may find it.
    assert bool(found) == (typed in ("core*", "^core", "-core"))


# The builder is small enough to read its output.
def test_the_query_is_always_quoted() -> None:
    """Words become prefixes, phrases stay exact, and signs disappear."""
    # One word, one phrase and one operator.
    assert query('façade "account created" AND') == '"façade"* "account created" "AND"*'
    # Signs alone give nothing.
    assert query('%% "" *') == ""


# Signs that say nothing must not return the whole archive.
def test_a_text_without_words_finds_nothing(client: TestClient) -> None:
    """A text of signs gives an empty list, while no text gives everything."""
    # A record that must not appear by accident.
    adr(client)
    # Percent is a wild card in other databases.
    assert get(client, "/records?text=%25%25").json() == []
    # No text lists all records.
    assert len(get(client, "/records").json()) == 1


# The filter and the words work together.
def test_the_status_filter_follows_the_history(client: TestClient) -> None:
    """After an acceptance the record moves to the other filter."""
    # A proposal that will change its status.
    number = adr(client).json()["number"]
    # Found among the proposals.
    assert len(get(client, "/records?text=delta&status=proposed").json()) == 1
    # The second person accepts it.
    accept(client, number)
    # No longer a proposal.
    assert get(client, "/records?text=delta&status=proposed").json() == []
    # People also paste the number.
    assert len(get(client, f"/records?text={number}&status=accepted").json()) == 1


# Some systems build SQLite without full-text search.
def test_a_build_without_fts5_gets_a_clear_message() -> None:
    """The message says what is missing and what to install."""

    # Stands for a connection of such a build.
    class Without(sqlite3.Connection):
        """A connection that refuses virtual tables."""

        # The only method that the check uses.
        def execute(self, *_: object) -> sqlite3.Cursor:
            """Fail as SQLite does when the module is missing."""
            # The real words of SQLite.
            raise sqlite3.OperationalError("no such module: fts5")

    # factory makes sqlite3 use our class.
    db = sqlite3.connect(":memory:", factory=Without)
    # The person reads a sentence, not a stack trace.
    with pytest.raises(StoreError, match="python.org"):
        # The check of the first run.
        check_fts5(db)
    # Python warns about connections that stay open.
    db.close()
