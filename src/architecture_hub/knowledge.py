"""Common knowledge: what is known in general, with its sources and a day of review. It informs decisions and is never one."""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, date, datetime
from importlib.resources import files
from typing import Any

from .brief import _same, words
from .db import Actor, Db, Row, record, transaction
from .hub import Refused
from .notation import one_line, quoted
from .scans import ScanHub
from .scope import disciplines as read_disciplines
from .sources import Source, check, review_by


def due(row: Row, today: date | None = None) -> bool:
    return bool(row["review_by"] and row["review_by"] < (today or datetime.now(UTC).date()))


class KnowledgeHub(ScanHub):
    """The whole hub."""

    def load_pack(self, actor: Actor, text: str | None = None) -> str:
        """Load a pack. What was loaded before and did not change is left alone; what changed gets a new version."""
        pack = json.loads(text or files("architecture_hub").joinpath("packs/common.json").read_text(encoding="utf-8"))
        new = changed = 0
        with transaction(self.dsn) as db:
            db.execute("SELECT pg_advisory_xact_lock(4711, 3)")
            known = {
                r["id"]: r
                for r in db.execute("SELECT * FROM knowledge WHERE pack = %s AND state = 'current'", (pack["pack"],))
            }
            for item in pack["items"]:
                sources = [
                    vars(check(s["url"], s["title"], s["kind"], s.get("supports", ""))) for s in item.get("sources", [])
                ]
                if item["kind"] != "topic" and not sources:
                    raise Refused(f"{item['key']} has no source, so it is not knowledge")
                old = known.get(item["id"])
                if old and self._content_of(old) == self._content_of({**item, "sources": sources}):
                    continue
                if old and old["made_by"] != f"pack {pack['pack']}":
                    continue  # somebody checked this item again here, and that is newer than the pack
                self._store(db, pack["pack"], item, sources, f"pack {pack['pack']}", old["version"] + 1 if old else 1)
                new, changed = new + (not old), changed + bool(old)
            with db.cursor() as cursor:
                cursor.executemany(
                    "INSERT INTO knowledge_link VALUES (%s, %s, %s) ON CONFLICT DO NOTHING", pack["links"]
                )
            if new or changed:
                record(
                    db,
                    actor,
                    "knowledge loaded",
                    pack["pack"],
                    new=new,
                    changed=changed,
                    built_from=pack.get("built_from"),
                )
        return f"{new} new and {changed} changed items from the pack {pack['pack']}"

    @staticmethod
    def _content_of(row: dict[str, Any]) -> str:
        names = ("title", "title_pt", "says", "says_pt", "disciplines", "sources")
        return json.dumps(
            [row.get(n) or ("" if n not in ("disciplines", "sources") else []) for n in names],
            sort_keys=True,
            ensure_ascii=False,
        )

    @staticmethod
    def _store(
        db: Db,
        pack: str,
        item: dict[str, Any],
        sources: Sequence[dict[str, Any]],
        by: str,
        version: int,
        state: str = "current",
    ) -> None:
        if state == "current":
            db.execute("UPDATE knowledge SET state = 'replaced' WHERE id = %s AND state = 'current'", (item["id"],))
        today = datetime.now(UTC).date().isoformat()
        row = {
            "id": item["id"],
            "version": version,
            "pack": pack,
            "key": item["key"],
            "kind": item["kind"],
            "title": item["title"],
            "title_pt": item.get("title_pt", ""),
            "says": item.get("says", ""),
            "says_pt": item.get("says_pt", ""),
            "disciplines": item.get("disciplines", []),
            "jurisdiction": item.get("jurisdiction"),
            "checked": item.get("checked_on", today),
            "review": item.get("review_by"),
            "state": state,
            "by": by,
            "sources": json.dumps(list(sources), ensure_ascii=False),
        }
        db.execute(
            "INSERT INTO knowledge (id, version, pack, key, kind, title, title_pt, says, says_pt, disciplines, jurisdiction, checked_on, review_by, state, made_by, sources) VALUES "
            "(%(id)s, %(version)s, %(pack)s, %(key)s, %(kind)s, %(title)s, %(title_pt)s, %(says)s, %(says_pt)s, %(disciplines)s, %(jurisdiction)s, %(checked)s, %(review)s, %(state)s, %(by)s, %(sources)s)",
            row,
        )

    # ------------------------------------------------------------------ reading

    def learn(self, db: Db, question: str, limit: int = 6, disciplines: Sequence[str] = ()) -> list[Row]:
        """The items that fit a question, in English or Portuguese. An item past its day of review comes later, not never."""
        asked = list(dict.fromkeys(words(question)))
        rows = db.execute("SELECT * FROM knowledge WHERE state = 'current' AND kind <> 'topic' ORDER BY id").fetchall()
        if disciplines:
            rows = [r for r in rows if set(r["disciplines"]) & set(disciplines)]
        bags = [
            Counter(words(" ".join([r["title"], r["title_pt"]] * 3 + [r["key"], r["says"], r["says_pt"]])))
            for r in rows
        ]
        if not asked or not rows:
            return []
        hits = [{q: sum(n for w, n in bag.items() if _same(q, w)) for q in asked} for bag in bags]
        rare = {q: math.log(1 + (len(rows) + 0.5) / (sum(1 for h in hits if h[q]) + 0.5)) for q in asked}
        mean = sum(sum(b.values()) for b in bags) / len(bags)
        scored = []
        for row, bag, hit in zip(rows, bags, hits, strict=True):
            score = sum(
                rare[q] * n * 2.2 / (n + 1.2 * (0.25 + 0.75 * sum(bag.values()) / mean)) for q, n in hit.items() if n
            )
            # Many words of the question in one item say more than one rare word.
            score *= sum(1 for n in hit.values() if n) / len(asked)
            if score:
                scored.append((score * (0.6 if due(row) else 1), row))
        return [r for _, r in sorted(scored, key=lambda x: (-x[0], x[1]["id"]))][:limit]

    def knowledge(self, db: Db, name: str) -> Row:
        row = db.execute(
            "SELECT * FROM knowledge WHERE starts_with(id, %s) AND state IN ('current', 'proposed') ORDER BY state, version DESC LIMIT 1",
            (name,),
        ).fetchone()
        if not row or len(name) < 8:
            raise Refused(f"no knowledge is called '{name}'")
        return row

    @staticmethod
    def knowledge_lines(rows: Sequence[Row], full: bool = False) -> list[str]:
        """Knowledge always says that it is knowledge, when it was checked, and when somebody must look again."""
        lines = []
        for r in rows:
            place = f" {r['jurisdiction']}" if r["jurisdiction"] else ""
            state = " not-checked-yet" if r["state"] == "proposed" else ""
            lines.append(
                f"{r['id']} {r['kind'].replace(' ', '-')}{place}{state} checked {r['checked_on']} | {one_line(r['title'])}"
            )
            lines.append(f"  says {quoted(r['says'] or r['says_pt'], 700 if full else 260)}")
            if due(r):
                lines.append(f"! look again before you use it: its review was due on {r['review_by']}")
            elif r["kind"] == "rule of law":
                lines.append(
                    f"! law as read on {r['checked_on']}; look again by {r['review_by']}; this is not legal advice"
                )
            # The law itself comes first when the statement rests on it.
            ordered = sorted(r["sources"], key=lambda s: r["kind"] == "rule of law" and s["kind"] != "law")
            sources = ordered if full else ordered[:1]
            for s in sources:
                lines.append(
                    f"  source {s['kind']}{'' if s['known'] else ' (unknown site)'} {s['url']} {quoted(s['title'], 160)}"
                    + (f" supports {quoted(s['supports'], 240)}" if full and s["supports"] else "")
                )
        return lines

    def around(self, db: Db, identity: str) -> list[str]:
        """What is broader, what must be understood first, and which decisions follow it."""
        lines = []
        for r in db.execute(
            "SELECT l.relation, k.id, k.title FROM knowledge_link l JOIN knowledge k ON k.id = l.target AND k.state = 'current' WHERE l.origin = %s ORDER BY l.relation, k.title",
            (identity,),
        ):
            lines.append(f"  {r['relation']} {r['id']} | {one_line(r['title'])}")
        for r in db.execute(
            "SELECT l.id, l.origin, d.id AS decision, d.title FROM link l JOIN decision d ON d.id = l.origin_node WHERE l.target_node = %s AND l.valid_to IS NULL AND l.origin <> 'inferred'",
            (identity,),
        ):
            lines.append(f"  followed by {r['decision']} | {one_line(r['title'])}")
        return lines

    # ------------------------------------------------------------------ research

    def research(
        self,
        actor: Actor,
        says: str,
        title: str,
        sources: Sequence[dict[str, str]],
        *,
        disciplines: Sequence[str] = (),
        refreshes: str = "",
        law: bool = False,
        jurisdiction: str = "",
    ) -> str:
        """Keep what an agent found online. It counts after another agent has read the sources too."""
        if len(says.strip()) < 30:
            raise Refused("write the statement as one full sentence or more")
        good: list[Source] = [
            check(s.get("url", ""), s.get("title", ""), s.get("kind", ""), s.get("supports", "")) for s in sources
        ]
        if not good:
            raise Refused("research needs at least one source that you opened")
        if any(not s.supports for s in good):
            raise Refused("say for each source what it supports")
        kinds = [s.kind for s in good]
        if law and "law" not in kinds:
            raise Refused("a statement about law needs the law or the regulator itself as a source")
        today = datetime.now(UTC).date()
        with transaction(self.dsn) as db:
            old = self.knowledge(db, refreshes) if refreshes else None
            identity = (
                old["id"]
                if old
                else "K-" + hashlib.sha256(f"adr-hub research 1\n{title.strip().lower()}".encode()).hexdigest()[:12]
            )
            newest = db.execute("SELECT max(version) AS v FROM knowledge WHERE id = %s", (identity,)).fetchone()
            item = {
                "id": identity,
                "key": old["key"] if old else f"research/{identity}",
                "kind": "rule of law" if "law" in kinds else "practice",
                "title": one_line(title, 160),
                "title_pt": old["title_pt"] if old else "",
                "says": " ".join(says.split())[:1500],
                "says_pt": "",
                "jurisdiction": jurisdiction or (old["jurisdiction"] if old else None),
                "disciplines": sorted(read_disciplines(disciplines)) or (old["disciplines"] if old else []),
                "checked_on": today.isoformat(),
                "review_by": review_by(kinds, today).isoformat(),
            }
            self._store(
                db,
                old["pack"] if old else "research",
                item,
                [vars(s) for s in good],
                actor.name,
                (newest["v"] if newest and newest["v"] else 0) + 1,
                "proposed",
            )
            record(
                db,
                actor,
                "researched",
                identity,
                title=title,
                sources=[s.url for s in good],
                persona=actor.persona,
                refreshes=bool(old),
            )
        return f"proposed: {identity}; another agent opens the sources and agrees with arch_review"

    def review_knowledge(self, actor: Actor, identity: str, agree: bool, reason: str) -> str:
        if not reason.strip():
            raise Refused("say what you read, in one sentence")
        with transaction(self.dsn) as db:
            row = db.execute(
                "SELECT * FROM knowledge WHERE id = %s AND state = 'proposed' ORDER BY version DESC LIMIT 1 FOR UPDATE",
                (identity,),
            ).fetchone()
            if not row:
                raise Refused(f"{identity} does not wait for a check")
            if row["made_by"] == actor.name:
                raise Refused("another agent must check this; you wrote it")
            if agree:
                db.execute("UPDATE knowledge SET state = 'replaced' WHERE id = %s AND state = 'current'", (identity,))
            db.execute(
                "UPDATE knowledge SET state = %s WHERE id = %s AND version = %s",
                ("current" if agree else "withdrawn", identity, row["version"]),
            )
            record(
                db,
                actor,
                "knowledge checked" if agree else "knowledge withdrawn",
                identity,
                reason=reason,
                version=row["version"],
                persona=actor.persona,
            )
        return "current" if agree else "withdrawn"

    def _infer_link(self, db: Db, actor: Actor, decision: Row, item: dict[str, Any], quote: str) -> str:
        """`follows` may point to an item of knowledge, by its identity."""
        target = str(item.get("target", ""))
        if item.get("relation") == "follows" and target.startswith("K-"):
            if not quote:
                raise Refused("a link needs evidence: a passage of the decision, word for word")
            known = self.knowledge(db, target)
            if not self._link(db, decision["id"], "follows", known["id"], "inferred", actor.name, evidence=quote):
                return "known: this link exists already"
            record(db, actor, "link inferred", decision["id"], relation="follows", target=known["id"], evidence=quote)
            return f"inferred: {decision['id']} -follows-> {known['id']}"
        return super()._infer_link(db, actor, decision, item, quote)
