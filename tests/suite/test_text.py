"""Identity, ADR text and stated relations: pure functions, no Git and no database."""

import pytest

from architecture_hub.adrfile import Marker, parse, stamp
from architecture_hub.identity import decision_identity, revision_hash, short
from architecture_hub.relations import Stated, stated_relations

ADR = """**English** | [Português](../pt-BR/adr/0003-x.md)

# 0003: Keep the price

**Status:** accepted | **Architect:** Ana

## Context

Why.

## Decision

What.

## Consequences

- One.
"""


def test_identity_depends_on_origin_and_not_on_text() -> None:
    one = decision_identity("a" * 40, "docs/adr/0003-x.md")
    assert one == decision_identity("a" * 40, "docs/adr/0003-x.md")
    assert one != decision_identity("a" * 40, "docs/adr/0004-x.md")
    assert one != decision_identity("b" * 40, "docs/adr/0003-x.md")
    assert short(one) == f"D-{one[:12]}"


def test_revision_follows_content_and_history_but_not_the_identifier() -> None:
    first = revision_hash(ADR, None)
    assert revision_hash(stamp(ADR, Marker("D-0123456789ab")), None) == first
    assert revision_hash(ADR.replace("\n", "\r\n"), None) == first
    assert revision_hash(ADR.replace("What", "Other"), None) != first
    assert revision_hash(ADR, first) != first


def test_parse_reads_title_number_status_and_sections() -> None:
    adr = parse(ADR)
    assert (adr.number, adr.title, adr.status) == ("0003", "Keep the price", "accepted")
    assert list(adr.sections) == ["context", "decision", "consequences"]
    assert adr.marker is None


def test_parse_reads_front_matter_and_other_languages() -> None:
    adr = parse(
        "---\nid: adr-0010\ntitle: One copy\nstatus: Accepted\n---\n\n# One copy\n\n## Context\n\nx\n\n## Decision\n\ny\n"
    )
    assert (adr.number, adr.title, adr.status) == ("0010", "One copy", "accepted")
    portuguese = parse(
        "# 0010: Selos\n\n**Estado:** aceita | **Arquiteta:** X\n\n## Contexto\n\nx\n\n## Decisão\n\ny\n"
    )
    assert (portuguese.status, list(portuguese.sections)) == ("accepted", ["context", "decision"])


@pytest.mark.parametrize("ends", ["\n", "\r\n"])
@pytest.mark.parametrize("last", [True, False])
def test_stamp_adds_one_line_and_changes_nothing_else(ends: str, last: bool) -> None:
    text = ADR if last else ADR.rstrip("\n")
    text = text.replace("\n", ends)
    marker = Marker(
        "D-0123456789ab", scope="repository", disciplines=("data", "security"), supersedes=("D-ba9876543210",)
    )
    done = stamp(text, marker)
    assert stamp(done, marker) == done
    assert parse(done).marker == marker
    added = [line for line in done.split(ends) if "adr-hub" in line]
    assert len(added) == 1
    assert done.replace(added[0] + ends, "", 1) == text


def test_stamp_uses_front_matter_when_there_is_one() -> None:
    text = "---\nid: adr-0010\nstatus: accepted\n---\n\n# One copy\n"
    marker = Marker("D-0123456789ab", scope="project", disciplines=("data",))
    done = stamp(text, marker)
    assert "<!--" not in done
    assert parse(done).marker == marker
    assert stamp(done, Marker("D-0123456789ab")).count("adr_hub:") == 1
    assert revision_hash(done, None) == revision_hash(text, None)


# Every form found in the published repositories on 27 December 2026.
FORMS = [
    ("accepted", []),
    ("accepted on 26 December 2026, supersedes [0002](0002-n.md)", [Stated("supersedes", "0002-n.md")]),
    ("accepted, supersedes a part of [0003](0003-f.md)", [Stated("supersedes", "0003-f.md", partial=True)]),
    ("accepted, changes the projection of [0001](0001-e.md)", [Stated("supersedes", "0001-e.md", "projection", True)]),
    ("accepted, completes [0004](0004-l.md)", [Stated("completes", "0004-l.md")]),
    ("accepted, extended by [0004](0004-h.md)", [Stated("completes", "0004-h.md", reverse=True)]),
    ("accepted, replaces the details of [0003](0003-i.md)", [Stated("supersedes", "0003-i.md", "details", True)]),
    (
        "accepted, supersedes the form of the model in [0003](0003-s.md)",
        [Stated("supersedes", "0003-s.md", "form of the model", True)],
    ),
    ("accepted; details replaced by [0006](0006-k.md)", [Stated("supersedes", "0006-k.md", "details", True, True)]),
    (
        "accepted; hash and score completed by [0007](0007-r.md)",
        [Stated("completes", "0007-r.md", "hash and score", True, True)],
    ),
    (
        "accepted; replaces the rule about backup in [0004](0004-s.md)",
        [Stated("supersedes", "0004-s.md", "rule about backup", True)],
    ),
    (
        "accepted; the exact projection was changed by [0004](0004-p.md)",
        [Stated("supersedes", "0004-p.md", "exact projection", True, True)],
    ),
    (
        "accepted; the form of the model is superseded by [0005](0005-o.md)",
        [Stated("supersedes", "0005-o.md", "form of the model", True, True)],
    ),
    ("superseded by [0004](0004-m.md) on 26 December 2026", [Stated("supersedes", "0004-m.md", reverse=True)]),
    (
        "superseded by [0005](0005-p.md) and [0006](0006-m.md) on 26 December 2026",
        [Stated("supersedes", "0005-p.md", reverse=True), Stated("supersedes", "0006-m.md", reverse=True)],
    ),
    ("accepted, see also [0009](0009-z.md)", [Stated("relates_to", "0009-z.md")]),
]


@pytest.mark.parametrize(("status", "expected"), FORMS)
def test_stated_relations(status: str, expected: list[Stated]) -> None:
    assert stated_relations(status) == expected
