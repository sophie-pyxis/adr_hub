"""New decisions: an agent or a person drafts, and a person decides."""

from __future__ import annotations

import hashlib
import re
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import PurePosixPath

from .adrfile import parse
from .db import Actor, Db, Row, record, transaction
from .hub import Hub, Refused
from .identity import normalise, short
from .notation import one_line
from .scope import Scope, disciplines
from .sources import Source

NEEDS = {1: ("context", "decision", "consequences"), 3: ("options",), 4: ("cost", "privacy")}
TITLES = {
    "options": "Options refused",
    "cost": "Cost",
    "privacy": "Privacy",
    "context": "Context",
    "decision": "Decision",
    "consequences": "Consequences",
}
SECOND_PERSON_FROM = 4
CODE_LIFE = timedelta(minutes=10)


def needed(level: int) -> list[str]:
    return [name for start, names in NEEDS.items() if level >= start for name in names]


class DecisionHub(Hub):
    """The hub with the life of a decision: propose, accept, reject, replace."""

    def propose(
        self,
        actor: Actor,
        source: str,
        title: str,
        sections: dict[str, str],
        *,
        where: str = "repository",
        at: str = "",
        about: list[str] | None = None,
        replaces: str | None = None,
        evidence: list[str] | None = None,
        sources: list[Source] | None = None,
        not_checked: str = "",
    ) -> tuple[str, str]:
        """Draft a decision in one repository. Returns its identity and the question for the person."""
        title = one_line(title, 120)
        if len(title) < 5:
            raise Refused("the title is too short to find again")
        if unknown := sections.keys() - TITLES.keys():
            raise Refused(f"unknown section: {', '.join(sorted(unknown))}; use {', '.join(TITLES)}")
        if actor.agent and not sources and len(not_checked.strip()) < 10:
            raise Refused("add at least one source that you opened, or say in `not_checked` why you could not search")
        with transaction(self.dsn) as db:
            home = self.source(db, source)
            db.execute("SELECT pg_advisory_xact_lock(4712, hashtext(%s))", (home["id"],))
            place = {
                "everything": "",
                "area": at or home["area"] or "",
                "project": at or home["project"] or "",
                "repository": home["id"],
            }
            scope = Scope(where, place.get(where, f"{home['id']}:{at}" if at else ""), disciplines(about or []))
            if where in ("everything", "area", "project") and not home["central"]:
                raise Refused("a decision wider than one repository lives in the central repository; propose it there")
            if missing := [name for name in needed(scope.level) if not sections.get(name, "").strip()]:
                raise Refused(f"level {scope.level} also needs: {', '.join(missing)}")
            if scope.level >= SECOND_PERSON_FROM and not evidence:
                raise Refused(f"level {scope.level} needs evidence: a measure, a test or an audit")
            old = self.decision(db, replaces) if replaces else None
            if old and old["status"] != "accepted":
                raise Refused(f"only an accepted decision can be replaced; {replaces} is {old['status']}")
            if old and self.scope(old).level > scope.level:
                raise Refused("a narrower decision cannot replace a wider one; ask for an exception")
            folder, number = self._next(db, home["id"])
            slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60].strip("-") or "decision"
            path = f"{folder}/{number}-{slug}.md"
            identity = hashlib.sha256(
                f"adr-hub draft 1\n{home['id']}\n{path}\n{secrets.token_hex(16)}".encode()
            ).hexdigest()
            text = self._render(number, title, sections, evidence or [], sources or [], not_checked)
            db.execute(
                "INSERT INTO decision (id, fingerprint, source, number, title, status, status_line, author, drafted_by, level, scope_where, scope_at, disciplines, scope_origin, born_at) "
                "VALUES (%s, %s, %s, %s, %s, 'proposed', 'proposed', %s, %s, %s, %s, %s, %s, 'confirmed', clock_timestamp())",
                (
                    short(identity),
                    identity,
                    home["id"],
                    number,
                    title,
                    actor.person,
                    actor.agent,
                    scope.level,
                    scope.where,
                    scope.at,
                    sorted(scope.disciplines),
                ),
            )
            new = self._add_revision(db, short(identity), "base", normalise(text), None, "hub", datetime.now(UTC), None)
            db.execute(
                "INSERT INTO edition VALUES (%s, 'base', %s, %s, NULL, %s, NULL)",
                (short(identity), home["id"], path, new),
            )
            record(
                db,
                actor,
                "proposed",
                short(identity),
                title=title,
                level=scope.level,
                replaces=old["id"] if old else None,
                evidence=evidence or [],
            )
            facts = {
                "label": f"{home['name']}:{number} ({title})",
                "level": scope.level,
                "old": f"{old['number']} ({old['title']})" if old else None,
            }
            payload = {"id": short(identity), "replaces": old["id"] if old else None, "level": scope.level}
            question = self._put(
                db, "accept", home["id"], short(identity), facts, ["accept", "reject"], [new], 8, **payload
            )
            self._ask_write(db, home["id"])
        return short(identity), question

    @staticmethod
    def _next(db: Db, source: str) -> tuple[str, str]:
        rows = db.execute(
            "SELECT d.number, e.path FROM decision d JOIN edition e ON e.decision = d.id WHERE d.source = %s AND e.language = 'base'",
            (source,),
        ).fetchall()
        numbers = [r["number"] for r in rows if (r["number"] or "").isdigit()]
        width = max([len(n) for n in numbers] or [4])
        folders = [str(PurePosixPath(r["path"]).parent) for r in rows]
        return max(set(folders), key=folders.count) if folders else "docs/adr", str(
            max([int(n) for n in numbers] or [0]) + 1
        ).zfill(width)

    @staticmethod
    def _render(
        number: str, title: str, sections: dict[str, str], evidence: list[str], sources: list[Source], not_checked: str
    ) -> str:
        lines = [f"# {number}: {title}", "", "**Status:** proposed", ""]
        for name in (
            TITLES
            if "options" not in sections
            else ["context", "decision", "options", "consequences", "cost", "privacy"]
        ):
            if text := sections.get(name, "").strip():
                lines += [f"## {TITLES[name]}", "", text, ""]
        if evidence:
            lines += ["## Evidence", "", *[f"- {one_line(item, 300)}" for item in evidence], ""]
        if sources:
            today = f"{datetime.now(UTC):%Y-%m-%d}"
            lines += [
                "## Sources",
                "",
                *[
                    f"- {one_line(s.title, 200)} ({s.kind}, read on {today}). [Link]({s.url})"
                    + (f" {one_line(s.supports, 200)}" if s.supports else "")
                    for s in sources
                ],
                "",
            ]
        elif not_checked:
            lines += ["## Sources", "", f"Not checked online: {one_line(not_checked, 200)}", ""]
        return "\n".join(lines)

    def code(self, person: str, question: str) -> str:
        """A short code for one question. Only the screen and the command line of the person show it."""
        code = f"{secrets.randbelow(10**6):06d}"
        with transaction(self.dsn) as db:
            row = self._open(db, question)
            until = (datetime.now(UTC) + CODE_LIFE).isoformat()
            secret = hashlib.sha256(f"{question}:{person}:{code}".encode()).hexdigest()
            db.execute("DELETE FROM code WHERE question = %s", (row["id"],))
            db.execute("INSERT INTO code VALUES (%s, %s, %s, %s, 0)", (row["id"], person, secret, until))
            record(db, Actor(person), "code shown", question)
        return code

    def needs_code(self, question: str) -> bool:
        with transaction(self.dsn) as db:
            row = self._open(db, question)
        return bool(row["kind"] == "accept" and row["payload"]["level"] >= SECOND_PERSON_FROM)

    def check_code(self, actor: Actor, question: str, given: str) -> None:
        """Three wrong attempts end the code. The attempt is counted even though the request is refused."""
        with transaction(self.dsn) as db:
            row = db.execute(
                "UPDATE code SET tries = tries + 1 WHERE question = %s RETURNING *", (question,)
            ).fetchone()
            right = row and secrets.compare_digest(
                row["secret"], hashlib.sha256(f"{question}:{actor.person}:{given.strip()}".encode()).hexdigest()
            )
            good = bool(row and right and row["tries"] <= 3 and row["until"] > datetime.now(UTC))
            if good or (row and row["tries"] >= 3):
                db.execute("DELETE FROM code WHERE question = %s", (question,))
        if not good:
            raise Refused(f"the code is wrong or too old; the person gets a new one with `adr-hub code {question}`")

    def confirm(self, actor: Actor, question: str, answer: str, *, channel: str, note: str = "", code: str = "") -> str:
        if self.needs_code(question) and answer.strip() == "accept":
            self.check_code(actor, question, code)
        return super().confirm(actor, question, answer, channel=channel, note=note)

    def _on_accept(self, db: Db, actor: Actor, row: Row, answer: str) -> str:
        decision = self.decision(db, row["payload"]["id"])
        if answer == "accept":
            self._check_acceptance(decision, actor)
        old = (
            self.decision(db, row["payload"]["replaces"]) if row["payload"]["replaces"] and answer == "accept" else None
        )
        now = datetime.now(UTC)
        today = f"{now.day} {now:%B %Y}"
        word = "accepted" if answer == "accept" else "rejected"
        line = f"{word} on {today}"
        if old:
            if old["status"] != "accepted":
                raise Refused(f"{old['number']} is {old['status']} now, so it cannot be replaced")
            self._link(db, decision["id"], "supersedes", old["id"], "confirmed", actor.person)
            line += f", supersedes {self._reference(db, decision, old)}"
            self._restate(db, old, "superseded", f"superseded by {self._reference(db, old, decision)} on {today}")
            # The children of a replaced decision are not replaced with it, but somebody must look.
            for child in db.execute(
                "SELECT origin_node FROM link WHERE target_node = %s AND relation = 'child_of' AND valid_to IS NULL",
                (old["id"],),
            ).fetchall():
                kid = self.decision(db, child["origin_node"])
                facts = {"label": f"{kid['number']} ({kid['title']})", "old": old["number"]}
                self._put(
                    db, "recheck", kid["source"], kid["id"], facts, ["yes", "no"], [decision["id"]], 7, id=kid["id"]
                )
            if old["source"] != decision["source"]:
                self._ask_write(db, old["source"])
        self._restate(db, decision, word, line)
        db.execute("UPDATE decision SET effective_from = clock_timestamp() WHERE id = %s", (decision["id"],))
        return f"{decision['number']} is {word}" + (f"; {old['number']} is superseded" if old else "")

    def _on_recheck(self, db: Db, actor: Actor, row: Row, answer: str) -> str:
        return "it stays in force" if answer == "yes" else "propose what replaces it; until then it stays in force"

    @staticmethod
    def _check_acceptance(decision: Row, actor: Actor) -> None:
        own = decision["author"] == actor.person
        if own and decision["level"] >= SECOND_PERSON_FROM:
            raise Refused(f"level {decision['level']} needs a second person; {actor.person} is behind this draft")
        if own and not decision["drafted_by"]:
            raise Refused("nobody accepts a text of their own; ask another person")

    def _reference(self, db: Db, here: Row, there: Row) -> str:
        """A relative link inside one repository, and the identity across repositories."""
        if here["source"] != there["source"]:
            return f"{self.source(db, there['source'])['name']}:{there['number']} ({there['id']})"
        path = db.execute(
            "SELECT path FROM edition WHERE decision = %s ORDER BY language = 'base' DESC LIMIT 1", (there["id"],)
        ).fetchone()
        assert path
        return f"[{there['number']}]({PurePosixPath(path['path']).name})"

    def _restate(self, db: Db, decision: Row, status: str, line: str) -> None:
        """Change the status line of the twin, and nothing else in its text."""
        edition = self._edition(db, f"{decision['id']}:base")
        text = self._content(db, decision["id"], "base", edition["hub_revision"])
        assert text is not None
        old = parse(text).status_line
        new = text.replace(old, line, 1)
        if parse(new).status != status:
            raise Refused(f"the status line of {decision['number']} has a form that I cannot change safely: {old!r}")
        revision = self._add_revision(
            db, decision["id"], "base", normalise(new), edition["hub_revision"], "hub", datetime.now(UTC), None
        )
        self._set(db, edition, hub_revision=revision)
        db.execute(
            "UPDATE decision SET status = %s, status_line = %s, confirmed = true WHERE id = %s",
            (status, line, decision["id"]),
        )
