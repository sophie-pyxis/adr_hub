"""Use cases: propose, link, decide, read, export."""

from __future__ import annotations

from . import store as db_
from .domain import Kind, RuleBroken, Status, check_content, check_transition
from .store import Store


class NotFound(LookupError):
    """No record has this number."""


class AdrHub:
    def __init__(self, store: Store) -> None:
        self.store = store

    def propose(
        self, actor: str, kind: Kind, title: str, sections: dict[str, str], level: int | None
    ) -> dict:
        check_content(kind, level, sections)
        prefix = f"ADR-L{level}" if kind is Kind.ADR else kind.upper()
        with self.store.transaction() as db:
            record = {
                "number": db_.next_number(db, prefix),
                "kind": kind,
                "level": level,
                "title": title,
                "sections": sections,
                "status": Status.PROPOSED,
                "author": actor,
                "created_at": db_.now(),
            }
            db_.insert(db, record)
            db_.add_event(db, record["number"], actor, "proposed", "")
            return self._read(db, record["number"])

    def add_evidence(self, actor: str, number: str, evidence: str) -> dict:
        with self.store.transaction() as db:
            self._read(db, number)
            if self._read(db, evidence)["kind"] != Kind.EVIDENCE:
                raise RuleBroken(f"{evidence} is not an evidence record")
            db_.add_link(db, evidence, "supports", number)
            db_.add_event(db, number, actor, "evidence linked", evidence)
            return self._read(db, number)

    def decide(
        self, actor: str, number: str, status: Status, reason: str, replaced_by: str | None = None
    ) -> dict:
        if not reason.strip():
            raise RuleBroken("a decision needs a reason")
        if (status is Status.SUPERSEDED) != (replaced_by is not None):
            raise RuleBroken("'replaced_by' is required to supersede a record, and only then")
        with self.store.transaction() as db:
            record = self._read(db, number)
            evidence = sum(
                x["relation"] == "supports" and x["target"] == number for x in record["links"]
            )
            check_transition(record, status, actor, evidence)
            if replaced_by:
                other = self._read(db, replaced_by)
                if other["status"] != Status.ACCEPTED or other["kind"] != record["kind"]:
                    raise RuleBroken("the replacement must be an accepted record of the same kind")
                if (other["level"] or 0) < (record["level"] or 0):
                    raise RuleBroken("a lower level cannot replace a higher one")
                if replaced_by == number:
                    raise RuleBroken("a record cannot replace itself")
                db_.add_link(db, replaced_by, "supersedes", number)
            db_.set_status(db, number, status)
            db_.add_event(db, number, actor, status, reason)
            return self._read(db, number)

    def read(self, number: str) -> dict:
        with self.store.transaction() as db:
            return self._read(db, number)

    def search(self, text: str = "", status: Status | None = None, limit: int = 50) -> list[dict]:
        with self.store.transaction() as db:
            return db_.search(db, text, status, limit)

    def markdown(self, number: str) -> str:
        record = self.read(number)
        level = f" | **Level:** {record['level']}" if record["level"] else ""
        lines = [
            f"# {record['number']}: {record['title']}",
            f"**Status:** {record['status']}{level} | **Author:** {record['author']}",
        ]
        for name, text in record["sections"].items():
            lines += [f"## {name.replace('_', ' ').capitalize()}", text]
        if record["links"]:
            lines.append("## Links")
            lines.append(
                "\n".join(f"- {x['source']} {x['relation']} {x['target']}" for x in record["links"])
            )
        lines.append("## History")
        lines.append(
            "\n".join(
                f"- {e['at'][:10]}: {e['action']} by {e['actor']}"
                + (f" ({e['reason']})" if e["reason"] else "")
                for e in record["events"]
            )
        )
        return "\n\n".join(lines) + "\n"

    @staticmethod
    def _read(db, number: str) -> dict:
        record = db_.fetch(db, number)
        if record is None:
            raise NotFound(number)
        return record | {"links": db_.links(db, number), "events": db_.events(db, number)}
