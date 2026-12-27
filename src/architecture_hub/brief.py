"""Turn a question into compact lines: search, status, impact, tree and path."""

from __future__ import annotations

import math
import re
from collections import Counter, deque

from .adrfile import fold, parse
from .db import Db, Row
from .notation import ORIGIN, STATUS, one_line, quoted, short_id

SHOWN = ("stated", "extracted", "cross-checked", "supported by memory", "confirmed")
# A replacement that several decisions divide, or whose part nobody has named yet.
SHORT = {"decision": "dec", "context": "ctx", "options": "opt", "consequences": "con"}
UNNAMED = ("a share of it", "?")
STOP = frozenset(
    [
        "a",
        "an",
        "the",
        "of",
        "to",
        "in",
        "on",
        "for",
        "and",
        "or",
        "is",
        "are",
        "was",
        "be",
        "we",
        "our",
        "do",
        "does",
        "did",
        "what",
        "why",
        "how",
        "when",
        "which",
        "who",
        "this",
        "that",
        "it",
        "its",
        "with",
        "from",
        "by",
        "as",
        "at",
        "not",
        "o",
        "os",
        "as",
        "um",
        "uma",
        "de",
        "da",
        "do",
        "das",
        "dos",
        "em",
        "no",
        "na",
        "nos",
        "nas",
        "para",
        "por",
        "com",
        "que",
        "se",
        "e",
        "ou",
        "foi",
        "ser",
        "qual",
        "quais",
        "como",
        "quando",
        "onde",
        "porque",
        "nosso",
        "nossa",
    ]
)
_WORD = re.compile(r"[a-z0-9]+(?:[._/-][a-z0-9]+)*")


def words(text: str) -> list[str]:
    found = []
    for word in _WORD.findall(fold(text)):
        if word not in STOP:
            found.append(word)
            found += [piece for piece in re.split(r"[._/-]", word) if piece != word and piece not in STOP]
    return found


def _same(a: str, b: str) -> bool:
    """`decision` finds `decisions`: a shared start of five letters or more, with a short rest."""
    n = min(len(a), len(b))
    return a == b or (n >= 5 and a[: n - 1] == b[: n - 1] and abs(len(a) - len(b)) <= 3)


def search(db: Db, question: str, limit: int = 8, among: list[str] | None = None) -> list[Row]:
    """BM25 over all language editions together. A replaced decision ranks below the one in force."""
    rows = db.execute(
        "SELECT d.*, s.name AS source_name, string_agg(r.content, E'\\n') AS content FROM decision d JOIN source s ON s.id = d.source "
        "LEFT JOIN edition e ON e.decision = d.id LEFT JOIN revision r ON (r.decision, r.language, r.hash) = (e.decision, e.language, e.hub_revision) "
        "GROUP BY d.id, s.name ORDER BY d.id"
    ).fetchall()
    if among is not None:
        rows = [r for r in rows if r["id"] in among]
    asked = list(dict.fromkeys(words(question)))
    if not asked:
        return rows[:limit]
    bags = [
        Counter(words(f"{r['title']} {r['title']} {r['title']} {r['source_name']} {r['number']} {r['content'] or ''}"))
        for r in rows
    ]
    mean = sum(map(sum, (b.values() for b in bags))) / (len(bags) or 1) or 1
    hits = [{q: sum(n for w, n in bag.items() if _same(q, w)) for q in asked} for bag in bags]
    rare = {q: math.log(1 + (len(bags) + 0.5) / (sum(1 for h in hits if h[q]) + 0.5)) for q in asked}
    scored = []
    for row, bag, hit in zip(rows, bags, hits, strict=True):
        size = 0.25 + 0.75 * sum(bag.values()) / mean
        score = sum(rare[q] * n * 2.2 / (n + 1.2 * size) for q, n in hit.items() if n)
        if score:
            scored.append((score * (1.0 if row["status"] in ("accepted", "proposed") else 0.7), row))
    return [row for _, row in sorted(scored, key=lambda x: (-x[0], x[1]["id"]))][:limit]


class Lines:
    """Collects lines and gives each decision a short name the first time it appears."""

    def __init__(self, db: Db) -> None:
        self.db = db
        self.out: list[str] = []
        self.names: dict[str, str] = {}

    def name(self, node: str) -> str:
        """`D1` for a decision; the plain text for code and other things."""
        if not node.startswith("D-"):
            kind, _, rest = node.partition(":")
            return one_line(rest.partition(":")[2] if kind == "code" else rest)
        if node not in self.names:
            row = self.db.execute(
                "SELECT d.*, s.name AS source_name FROM decision d JOIN source s ON s.id = d.source WHERE d.id = %s",
                (node,),
            ).fetchone()
            self.names[node] = f"D{len(self.names) + 1}"
            if row:
                born = f" {row['born_at']:%Y-%m-%d}" if row["born_at"] else ""
                state = str(STATUS.get(row["status"], row["status"])) + (
                    "?" if row["status"] == "accepted" and not row["confirmed"] else ""
                )
                number = str(row["number"] or "-").lstrip("0") or "0"
                self.out.append(
                    f"{self.names[node]}={short_id(node)} {row['source_name']}:{number} {state}{born}|{one_line(row['title'])}"
                )
        return self.names[node]

    def link(self, row: Row) -> None:
        start, end = self.name(row["origin_node"]), self.name(row["target_node"])
        part = "" if not row["part"] else " (in part)" if row["part"] in UNNAMED else f" ({one_line(row['part'], 60)})"
        self.out.append(
            f"{start} {row['relation']} {end}{part} L{row['id']} {ORIGIN.get(row['origin'], row['origin'])}"
        )

    def links(self, node: str, relations: tuple[str, ...] = (), both: bool = True) -> None:
        rows = self.db.execute(
            "SELECT * FROM link WHERE valid_to IS NULL AND (origin_node = %s OR (%s AND target_node = %s)) ORDER BY relation = 'supersedes' DESC, id",
            (node, both, node),
        ).fetchall()
        chosen = [r for r in rows if not relations or r["relation"] in relations]
        for row in chosen:
            if row["origin"] in SHOWN:
                self.link(row)
        if hidden := sum(r["origin"] == "inferred" for r in chosen):
            self.out.append(f"?{hidden} inferred on {self.name(node)}, unchecked")

    def section(self, node: str, key: str, limit: int = 600) -> None:
        row = self.db.execute(
            "SELECT r.content FROM edition e JOIN revision r ON (r.decision, r.language, r.hash) = (e.decision, e.language, e.hub_revision) "
            "WHERE e.decision = %s ORDER BY e.language = 'base' DESC LIMIT 1",
            (node,),
        ).fetchone()
        text = parse(row["content"]).sections.get(key) if row else None
        if text:
            self.out.append(f"{self.name(node)}.{SHORT[key]} {quoted(text, limit)}")

    def in_force(self, node: str) -> None:
        """Say plainly when a decision was replaced, in whole or in part, and by what."""
        rows = self.db.execute(
            "SELECT * FROM link WHERE target_node = %s AND relation = 'supersedes' AND valid_to IS NULL AND origin = ANY(%s) ORDER BY id",
            (node, list(SHOWN)),
        ).fetchall()
        for row in rows:
            name, other = self.name(node), self.name(row["origin_node"])
            part = "" if not row["part"] else "(part)" if row["part"] in UNNAMED else f"({one_line(row['part'], 60)})"
            self.out.append(f"!{name}{part} replaced by {other}")


def status(db: Db, node: str) -> list[str]:
    lines = Lines(db)
    lines.name(node)
    lines.in_force(node)
    lines.section(node, "decision")
    lines.links(node)
    return lines.out


def why(db: Db, node: str) -> list[str]:
    lines = Lines(db)
    lines.name(node)
    lines.in_force(node)
    for key in ("decision", "context", "options", "consequences"):
        lines.section(node, key)
    lines.links(node)
    return lines.out


def impact(db: Db, node: str, steps: int = 3) -> list[str]:
    """What is touched if this decision changes: forward along effects, backward along dependence."""
    lines = Lines(db)
    lines.name(node)
    lines.in_force(node)
    rows = db.execute("SELECT * FROM link WHERE valid_to IS NULL ORDER BY id").fetchall()
    seen, queue, found, hidden = {node}, deque([(node, 0)]), 0, 0
    while queue:
        here, depth = queue.popleft()
        if depth == steps:
            continue
        for row in rows:
            forward = row["origin_node"] == here and row["relation"] in ("affects", "governs", "feeds", "observed_as")
            backward = row["target_node"] == here and row["relation"] in ("depends_on", "child_of")
            if not (forward or backward):
                continue
            if row["origin"] not in SHOWN:
                hidden += 1
                continue
            other = row["target_node"] if forward else row["origin_node"]
            lines.link(row)
            found += 1
            if other not in seen:
                seen.add(other)
                if other.startswith("D-"):
                    queue.append((other, depth + 1))
                else:
                    for shared in rows:
                        if (
                            shared["target_node"] == other
                            and shared["origin_node"] not in seen
                            and shared["origin"] in SHOWN
                        ):
                            lines.out.append(f"{lines.name(shared['origin_node'])} also governs {lines.name(other)}")
    for row in rows:
        if (
            node in (row["origin_node"], row["target_node"])
            and row["relation"] == "conflicts_with"
            and row["origin"] in SHOWN
        ):
            lines.out.append("!conflict")
            lines.link(row)
    if not found:
        lines.out.append("no known links")
    if hidden:
        lines.out.append(f"?{hidden} inferred, unchecked")
    return lines.out


def tree(db: Db, node: str) -> list[str]:
    """Up to the root, down to all children, and the line of replacements in both directions."""
    lines = Lines(db)
    lines.name(node)
    for relation in ("child_of", "supersedes"):
        rows = db.execute(
            "WITH RECURSIVE up(id, node) AS (SELECT l.id, l.target_node FROM link l WHERE l.origin_node = %(n)s AND l.relation = %(r)s AND l.valid_to IS NULL "
            "UNION SELECT l.id, l.target_node FROM link l JOIN up ON l.origin_node = up.node WHERE l.relation = %(r)s AND l.valid_to IS NULL), "
            "down(id, node) AS (SELECT l.id, l.origin_node FROM link l WHERE l.target_node = %(n)s AND l.relation = %(r)s AND l.valid_to IS NULL "
            "UNION SELECT l.id, l.origin_node FROM link l JOIN down ON l.target_node = down.node WHERE l.relation = %(r)s AND l.valid_to IS NULL) "
            "SELECT * FROM link WHERE id IN (SELECT id FROM up UNION SELECT id FROM down) AND origin = ANY(%(s)s) ORDER BY id",
            {"n": node, "r": relation, "s": list(SHOWN)},
        ).fetchall()
        for row in rows:
            lines.link(row)
    if len(lines.out) == 1:
        lines.out.append("no parent/child/replacement")
    return lines.out


def path(db: Db, start: str, end: str) -> list[str]:
    """The shortest chain of links between two decisions."""
    rows = db.execute(
        "SELECT * FROM link WHERE valid_to IS NULL AND origin = ANY(%s) ORDER BY id", (list(SHOWN),)
    ).fetchall()
    came: dict[str, Row | None] = {start: None}
    queue = deque([start])
    while queue and end not in came:
        here = queue.popleft()
        for row in rows:
            if here in (row["origin_node"], row["target_node"]):
                other = row["target_node"] if row["origin_node"] == here else row["origin_node"]
                if other not in came:
                    came[other] = row
                    queue.append(other)
    lines = Lines(db)
    if end not in came:
        lines.name(start)
        lines.name(end)
        return [*lines.out, "no known path"]
    chain, here = [], end
    while step := came[here]:
        chain.append(step)
        row = step
        here = row["target_node"] if row["origin_node"] == here else row["origin_node"]
    for row in reversed(chain):
        lines.link(row)
    return lines.out
