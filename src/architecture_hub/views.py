"""Figures drawn from the graph. The words come from the hub, and the shape from the visual engine."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .adrfile import parse
from .brief import SHOWN
from .db import Db, Row
from .notation import one_line
from .scope import DISCIPLINES, WHERE
from .texts import written
from .visuals import diagram, diagram_catalog

Spec = dict[str, Any]
Say = Callable[..., str]


def english(text: str, **parts: object) -> str:
    return text.format(**parts) if parts else text


KIND = {"accepted": "inforce", "proposed": "waiting", "superseded": "closed", "rejected": "closed", "retired": "closed"}


def render(spec: Spec, target: str = "svg", language: str | None = None) -> str:
    if written(language) == "pt-BR":
        spec = {**spec, "lang": "pt"}
    return str(diagram.render(spec, target=target))


def pick(need: str, how_many: int = 3) -> list[dict[str, Any]]:
    return list(diagram_catalog.pick(need, how_many))


def _title(db: Db, decision: Row, language: str | None) -> str:
    """The title in the edition of the reader, when there is one."""
    row = db.execute(
        "SELECT r.content FROM edition e JOIN revision r ON (r.decision, r.language, r.hash) = (e.decision, e.language, e.hub_revision) "
        "WHERE e.decision = %s AND starts_with(lower(e.language), %s)",
        (decision["id"], (language or "en").split("-")[0].lower()),
    ).fetchone()
    return (parse(row["content"]).title if row else "") or str(decision["title"])


def _node(db: Db, name: str, col: int, focus: bool = False, say: Say = english, language: str | None = None) -> Spec:
    if name.startswith("D-"):
        row = db.execute(
            "SELECT d.*, s.name AS home FROM decision d JOIN source s ON s.id = d.source WHERE d.id = %s", (name,)
        ).fetchone()
        assert row
        label = one_line(_title(db, row, language), 72)
        return {
            "id": name,
            "label": label,
            "sub": f"{row['home']}:{row['number']} {say(row['status'])}",
            "kind": KIND.get(row["status"], "waiting"),
            "col": col,
            "focus": focus,
        }
    if name.startswith("K-"):
        item = db.execute(
            "SELECT title, checked_on FROM knowledge WHERE id = %s ORDER BY state = 'current' DESC, version DESC LIMIT 1",
            (name,),
        ).fetchone()
        assert item
        return {
            "id": name,
            "label": one_line(item["title"], 72),
            "sub": say("checked {day}", day=item["checked_on"]),
            "kind": "known",
            "col": col,
        }
    kind, _, rest = name.partition(":")
    text = rest.partition(":")[2] if kind == "code" else rest
    return {
        "id": name,
        "label": one_line(text.rsplit("/", 1)[-1], 34),
        "sub": say("code") if kind == "code" else say("named in the text"),
        "kind": "code" if kind == "code" else "thing",
        "col": col,
    }


def _part(part: str | None) -> str:
    """`a share of it` is our own note for a replacement that several decisions divide between them."""
    return "" if not part else " in part" if part in ("a share of it", "?") else f": {one_line(part, 22)}"


def neighbourhood(db: Db, node: str, say: Say = english, language: str | None = None) -> Spec:
    """One decision, with what points to it on the left and what it points to on the right."""
    rows = db.execute(
        "SELECT * FROM link WHERE valid_to IS NULL AND origin = ANY(%s) AND (origin_node = %s OR target_node = %s) ORDER BY id LIMIT 14",
        (list(SHOWN), node, node),
    ).fetchall()
    nodes = {node: _node(db, node, 1, True, say, language)}
    edges = []
    for r in rows:
        other, col = (r["target_node"], 2) if r["origin_node"] == node else (r["origin_node"], 0)
        nodes.setdefault(other, _node(db, other, col, say=say, language=language))
        label = say(r["relation"].replace("_", " ")) + (
            say(" in part")
            if r["part"] in ("a share of it", "?")
            else f": {one_line(r['part'], 22)}"
            if r["part"]
            else ""
        )
        edges.append(
            {
                "from": r["origin_node"],
                "to": r["target_node"],
                "label": label,
                "kind": "was" if r["relation"] == "supersedes" else "data",
            }
        )
    # No empty row before the first box.
    first = min(n["col"] for n in nodes.values())
    for item in nodes.values():
        item["col"] -= first
    title = (
        say("No known links yet")
        if not rows
        else say("1 known link")
        if len(rows) == 1
        else say("{n} known links", n=len(rows))
    )
    return {
        "title": title,
        "represents": say("the links of this decision that are more than an inference"),
        "layout": "flow",
        "nodes": list(nodes.values()),
        "edges": edges,
    }


def by_scope(db: Db, say: Say = english) -> Spec:
    """Where decisions count, against their disciplines."""
    rows = db.execute("SELECT scope_where, disciplines FROM decision WHERE status = 'accepted'").fetchall()
    used = [d for d in DISCIPLINES if any(d in r["disciplines"] for r in rows)]
    cols = [*used, "all"]
    values = [
        [
            sum(r["scope_where"] == w and (c in r["disciplines"] if c != "all" else not r["disciplines"]) for r in rows)
            for c in cols
        ]
        for w in WHERE
    ]
    open_ones = sum(not r["disciplines"] for r in rows)
    return {
        "type": "heatmap",
        "title": say("{a} of {b} decisions in force name no discipline", a=open_ones, b=len(rows)),
        "represents": say("decisions in force, by where they count and for whom"),
        "rows": [say(w) for w in WHERE],
        "cols": [say(c) for c in cols],
        "values": values,
    }


def numbers(db: Db, say: Say = english) -> Spec:
    differences, basis = last_scan(db, say)
    row = db.execute(
        "SELECT count(*) FILTER (WHERE status = 'accepted') AS force, count(*) FILTER (WHERE status = 'superseded') AS old, count(*) FILTER (WHERE confirmed) AS sure, "
        "count(*) AS n, (SELECT count(*) FROM question WHERE state = 'open') AS open FROM decision"
    ).fetchone()
    assert row
    items: list[Spec] = [
        {"label": say("In force"), "value": row["force"], "note": say("{n} replaced", n=row["old"])},
        {"label": say("Confirmed by a person"), "value": row["sure"], "note": say("of {n} twins", n=row["n"])},
        {
            "label": say("Wait for you"),
            "value": row["open"],
            "tone": "watch" if row["open"] else "good",
            "note": say("questions in the pulse"),
        },
        {
            "label": say("Differences"),
            "value": "?" if differences is None else differences,
            "tone": "bad" if differences else "",
            "note": basis,
        },
    ]
    return {
        "type": "kpis",
        "title": say("{n} questions wait for a person", n=row["open"]),
        "represents": say("the state of the hub now"),
        "items": items,
    }


def last_scan(db: Db, say: Say = english) -> tuple[int | None, str]:
    """Differences of the newest full scan of each repository, and what that number rests on. Without a rule, nobody knows."""
    rows: list[Row] = db.execute(
        "SELECT DISTINCT ON (subject) (detail->>'differences')::int AS n FROM event WHERE action = 'scanned' AND (detail->>'full')::boolean ORDER BY subject, id DESC"
    ).fetchall()
    one = db.execute(
        "SELECT (SELECT count(*) FROM source) AS sources, (SELECT count(*) FROM rule WHERE state = 'accepted') AS rules"
    ).fetchone()
    assert one
    if not one["rules"]:
        return None, say("no rule is in force yet")
    if not rows:
        return None, say("nothing was scanned")
    return sum(r["n"] for r in rows), say(
        "{a} of {b} repositories, {c} rules", a=len(rows), b=one["sources"], c=one["rules"]
    )
