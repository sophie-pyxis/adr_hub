"""The use cases: connect a repository, keep its twins in step, ask, confirm, and write to the source."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from posixpath import normpath
from typing import Any

from . import mapfile
from .adrfile import Marker, stamp
from .db import Actor, Db, Row, record, transaction
from .discover import Found, discover
from .gitrepo import GitError, GitRepo
from .identity import decision_identity, normalise, revision_hash, short, short_revision
from .relations import stated_relations
from .scope import WHERE, Place, Scope, applies, inside
from .scope import disciplines as read_disciplines
from .texts import answer_of, question

# Where each repository is on this computer. The shared database cannot know that for everybody.
PLACES = Path(os.environ.get("ADR_HUB_PLACES", "~/.config/adr-hub/places.json")).expanduser()
BRANCH_TOPIC = "sync"
ASK_AT_ONCE = 5
# Only these can be settled by the memory of the user; they are easy to undo.
MEMORY_MAY_SETTLE = {"scope", "part", "link"}


class Refused(ValueError):
    """The request is clear, but a rule says no. The message says what to do instead."""


@dataclass
class SyncReport:
    source: str
    new: list[str] = field(default_factory=list)
    file_ahead: list[str] = field(default_factory=list)
    both_changed: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    copies: list[str] = field(default_factory=list)
    doubtful: list[str] = field(default_factory=list)
    files_read: int = 0

    @property
    def quiet(self) -> bool:
        return not (self.new or self.file_ahead or self.both_changed or self.missing or self.copies)


def twin_state(edition: Row) -> str:
    file, hub, common = edition["file_revision"], edition["hub_revision"], edition["common_revision"]
    if file is None and common is not None:
        return "file missing"
    if file == hub:
        return "in step"
    if hub == common:
        return "file ahead"
    return "twin ahead" if file == common else "both changed"


def _key(*parts: object) -> str:
    text = json.dumps(parts, sort_keys=True, ensure_ascii=False, default=str)
    return "q_" + hashlib.sha256(text.encode()).hexdigest()[:10]


class Hub:
    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    @staticmethod
    def _places() -> dict[str, str]:
        return dict(json.loads(PLACES.read_text(encoding="utf-8"))) if PLACES.exists() else {}

    def _repo(self, source: Row) -> GitRepo:
        """The folder of a repository on this computer. A hosted hub has none, and says so."""
        path = str(self._places().get(source["id"]) or source["path"])
        if not Path(path).is_dir():
            raise Refused(
                f"{source['name']} is not on this computer; do this where its folder is, after `adr-hub connect <folder>`"
            )
        return GitRepo(path)

    def _remember_place(self, source: str, path: Path) -> None:
        PLACES.parent.mkdir(parents=True, exist_ok=True)
        PLACES.write_text(json.dumps({**self._places(), source: str(path)}, indent=1), encoding="utf-8")

    # ------------------------------------------------------------------ connect and sync

    def connect(
        self,
        path: Path | str,
        actor: Actor,
        *,
        name: str | None = None,
        mode: str = "branch",
        private: bool = False,
        area: str | None = None,
        project: str | None = None,
        disciplines: Iterable[str] = (),
        central: bool = False,
    ) -> SyncReport:
        if actor.agent:
            raise Refused("only a person registers a repository; bring the request with arch_decide")
        repo = GitRepo(path)
        root = self._root_for(repo)
        source = f"S-{root[:12]}"
        row = {
            "id": source,
            "root": root,
            "name": name or repo.path.name,
            "path": str(repo.path),
            "mode": mode,
            "private": private,
            "area": area,
            "project": project,
            "disciplines": sorted(read_disciplines(disciplines)),
            "central": central,
        }
        with transaction(self.dsn) as db:
            db.execute(
                "INSERT INTO source (id, root, name, path, mode, private, area, project, disciplines, central) VALUES (%(id)s, %(root)s, %(name)s, %(path)s, "
                "%(mode)s, %(private)s, %(area)s, %(project)s, %(disciplines)s, %(central)s) ON CONFLICT (id) DO UPDATE SET path = EXCLUDED.path, "
                "mode = EXCLUDED.mode, private = EXCLUDED.private, area = coalesce(EXCLUDED.area, source.area), "
                "project = coalesce(EXCLUDED.project, source.project), "
                "disciplines = CASE WHEN EXCLUDED.disciplines = '{}' THEN source.disciplines ELSE EXCLUDED.disciplines END",
                row,
            )
            record(
                db,
                actor,
                "repository connected",
                source,
                **{k: v for k, v in row.items() if k not in ("id", "root", "path")},
            )
        self._remember_place(source, repo.path)
        return self.sync(source, actor)

    def _root_for(self, repo: GitRepo) -> str:
        """The first commit names a repository, unless a registered one has the same first commit and another life."""
        root = repo.root_commit()
        with transaction(self.dsn) as db:
            row = db.execute("SELECT * FROM source WHERE root = %s", (root,)).fetchone()
        path = Path(self._places().get(row["id"], row["path"])) if row else None
        if not path or not path.is_dir() or repo.is_copy_of(GitRepo(path)):
            return root
        return hashlib.sha256(f"adr-hub derived 1\n{root}\n{repo.origin() or repo.path.name}".encode()).hexdigest()

    def source(self, db: Db, name: str) -> Row:
        found = db.execute("SELECT * FROM source WHERE id = %s OR name = %s", (name, name)).fetchone()
        if not found:
            raise Refused(f"no repository is registered as '{name}'")
        return found

    def sync(self, name: str, actor: Actor, full: bool = False) -> SyncReport:
        """Compare the committed files with the twins. Reads only what changed since the last time."""
        with transaction(self.dsn) as db:
            source = self.source(db, name)
            # Two syncs of one repository take turns.
            db.execute("SELECT pg_advisory_xact_lock(4712, hashtext(%s))", (source["id"],))
            source = self.source(db, name)
            repo = self._repo(source)
            if source["root"] not in (repo.root_commit(), self._root_for(repo)):
                raise Refused(f"{source['path']} is now another repository: its first commit changed")
            report = SyncReport(source["id"])
            head = repo.head()
            if head == source["synced"] and not full:
                return report
            known = {r["path"]: r for r in db.execute("SELECT * FROM edition WHERE source = %s", (source["id"],))}
            tracked = [f for f in repo.files() if f.lower().endswith(".md")]
            wanted = set(tracked) | set(known)
            if source["synced"] and not full:
                try:
                    changed = set(repo.changed_since(source["synced"]))
                except GitError:
                    changed = wanted  # the known commit is gone, for example after a rewrite
                touched = {known[p]["decision"] for p in changed & known.keys()}
                wanted = {p for p in wanted if p in changed} | {p for p, e in known.items() if e["decision"] in touched}
            texts = repo.read(sorted(wanted & set(tracked)))
            report.files_read = len(texts)
            found = discover(texts)
            report.doubtful = found.doubtful
            seen: set[str] = set()
            for item in self._owners_first(found.decisions, known):
                self._take(db, repo, source, item, known, seen, report, actor)
            for path in sorted(wanted - texts.keys()):
                edition = known.get(path)
                if edition and path not in seen and edition["file_revision"]:
                    db.execute(
                        "UPDATE edition SET file_revision = NULL WHERE source = %s AND path = %s", (source["id"], path)
                    )
                    report.missing.append(path)
                    record(db, actor, "file missing", edition["decision"], path=path)
            self._relate(db, source["id"], actor)
            self._read_map(db, repo, source, actor)
            db.execute("UPDATE source SET synced = %s WHERE id = %s", (head, source["id"]))
            self._ask(db, source["id"], report)
            if not report.quiet:
                record(
                    db, actor, "synced", source["id"], commit=head, new=len(report.new), changed=len(report.file_ahead)
                )
        return report

    @staticmethod
    def _owners_first(found: list[Found], known: dict[str, Row]) -> list[Found]:
        """When an identifier was copied, the file that had it first is handled first."""
        return sorted(found, key=lambda f: (not any(e.path in known for e in f.editions), f.key))

    def _identify(
        self, db: Db, repo: GitRepo, source: Row, item: Found, known: dict[str, Row], taken: set[str]
    ) -> tuple[str, str, bool]:
        """Return the short id, the full fingerprint, and whether the identifier was a copy of another decision."""
        for edition in item.editions:
            mark = edition.adr.marker.id if edition.adr.marker else None
            owner = known[edition.path]["decision"] if edition.path in known else None
            if owner and owner not in taken and mark in (None, owner):
                row = db.execute("SELECT id, fingerprint FROM decision WHERE id = %s", (owner,)).fetchone()
                assert row
                return row["id"], row["fingerprint"], False
        root = source["root"]
        born = repo.first_path(item.main.path)
        marks = {e.adr.marker.id for e in item.editions if e.adr.marker}
        copied = False
        for mark in sorted(marks):
            row = db.execute(
                "SELECT d.*, e.path, e.file_revision FROM decision d LEFT JOIN edition e ON e.decision = d.id WHERE d.id = %s",
                (mark,),
            ).fetchone()
            if row is None:
                full = decision_identity(root, born)
                # A renamed and edited file in a new clone: the written value is the authority.
                return (
                    mark,
                    full if short(full) == mark else hashlib.sha256(f"written {mark}".encode()).hexdigest(),
                    False,
                )
            if mark not in taken and row["source"] == source["id"] and row["path"] not in repo.files():
                return row["id"], row["fingerprint"], False
            copied = True
        turn, full = 1, decision_identity(root, born)
        while short(full) in taken or db.execute("SELECT 1 FROM decision WHERE id = %s", (short(full),)).fetchone():
            turn += 1
            full = decision_identity(root, f"{born}#{turn}")
        return short(full), full, copied

    def _take(
        self,
        db: Db,
        repo: GitRepo,
        source: Row,
        item: Found,
        known: dict[str, Row],
        seen: set[str],
        report: SyncReport,
        actor: Actor,
    ) -> None:
        taken = {known[p]["decision"] for p in seen if p in known} | set(report.new)
        identity, fingerprint, copied = self._identify(db, repo, source, item, known, taken)
        adr = item.main.adr
        exists = db.execute("SELECT * FROM decision WHERE id = %s", (identity,)).fetchone()
        status = adr.status or "unknown"
        if not exists:
            versions = repo.history(item.main.path)
            mark = adr.marker
            where, _, pattern = (mark.scope if mark and mark.scope else "repository").partition(":")
            if where not in WHERE:
                where, pattern = "repository", ""
            place = {
                "everything": "",
                "area": source["area"],
                "project": source["project"],
                "path": f"{source['id']}:{pattern}",
            }.get(where, source["id"]) or ""
            db.execute(
                "INSERT INTO decision (id, fingerprint, source, number, title, status, status_line, scope_where, scope_at, disciplines, scope_origin, born_at) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    *(
                        identity,
                        fingerprint,
                        source["id"],
                        adr.number,
                        adr.title,
                        status,
                        adr.status_line,
                        where,
                        place,
                    ),
                    *(
                        list(mark.disciplines) if mark else [],
                        "stated" if mark and mark.scope else "default",
                        versions[0].at if versions else None,
                    ),
                ),
            )
            report.new.append(identity)
            record(db, actor, "decision found", identity, title=adr.title, path=item.main.path, fingerprint=fingerprint)
            if copied and mark:
                report.copies.append(identity)
                self._link(
                    db, identity, "derived_from", mark.id, "extracted", actor.name, evidence="its identifier was copied"
                )
        elif (exists["title"], exists["status"], exists["status_line"], exists["number"]) != (
            adr.title,
            status,
            adr.status_line,
            adr.number,
        ):
            db.execute(
                "UPDATE decision SET title = %s, status = %s, status_line = %s, number = %s, confirmed = confirmed AND status = %s WHERE id = %s",
                (adr.title, status, adr.status_line, adr.number, status, identity),
            )
        for edition in item.editions:
            seen.add(edition.path)
            self._take_edition(db, repo, source, identity, edition.language, edition.path, edition.text, report, actor)

    def _take_edition(
        self,
        db: Db,
        repo: GitRepo,
        source: Row,
        identity: str,
        language: str,
        path: str,
        text: str,
        report: SyncReport,
        actor: Actor,
    ) -> None:
        row = db.execute("SELECT * FROM edition WHERE decision = %s AND language = %s", (identity, language)).fetchone()
        content = normalise(text)
        if row is None:
            previous, last = None, None
            versions = repo.history(path)
            for version, old in zip(versions, repo.contents(versions), strict=False):
                if normalise(old) != last:
                    last = normalise(old)
                    previous = self._add_revision(
                        db, identity, language, last, previous, "file", version.at, version.commit
                    )
            if last != content:
                previous = self._add_revision(
                    db, identity, language, content, previous, "file", datetime.now(UTC), repo.head()
                )
            db.execute("DELETE FROM edition WHERE source = %s AND path = %s", (source["id"], path))
            db.execute(
                "INSERT INTO edition VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (identity, language, source["id"], path, previous, previous, previous),
            )
            return
        if row["path"] != path:
            db.execute(
                "UPDATE edition SET path = %s, source = %s WHERE decision = %s AND language = %s",
                (path, source["id"], identity, language),
            )
            record(db, actor, "file moved", identity, before=row["path"], after=path)
        now = self._content(db, identity, language, row["file_revision"] or row["common_revision"])
        if now == content:
            if row["file_revision"] is None:
                self._set(db, row, file_revision=row["common_revision"])
            return
        if self._content(db, identity, language, row["hub_revision"]) == content:
            # The change made in the hub has arrived in the file.
            self._set(db, row, file_revision=row["hub_revision"], common_revision=row["hub_revision"])
            return
        when = repo.history(path)[-1]
        new = self._add_revision(db, identity, language, content, row["common_revision"], "file", when.at, when.commit)
        if row["hub_revision"] == row["common_revision"]:
            self._set(db, row, file_revision=new, hub_revision=new, common_revision=new)
            report.file_ahead.append(identity)
            record(db, actor, "file ahead", identity, language=language, revision=new)
        else:
            self._set(db, row, file_revision=new)
            report.both_changed.append(identity)
            record(
                db,
                actor,
                "both changed",
                identity,
                language=language,
                file=new,
                hub=row["hub_revision"],
                common=row["common_revision"],
            )

    @staticmethod
    def _set(db: Db, edition: Row, **changes: str | None) -> None:
        names = ", ".join(f"{name} = %({name})s" for name in changes)
        db.execute(
            f"UPDATE edition SET {names} WHERE decision = %(d)s AND language = %(l)s",
            {**changes, "d": edition["decision"], "l": edition["language"]},
        )

    @staticmethod
    def _add_revision(
        db: Db,
        identity: str,
        language: str,
        content: str,
        previous: str | None,
        origin: str,
        at: object,
        commit: str | None,
    ) -> str:
        new = revision_hash(content, previous)
        db.execute(
            "INSERT INTO revision (decision, language, hash, previous, content, origin, commit, at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            (identity, language, new, previous, content, origin, commit, at),
        )
        return new

    @staticmethod
    def _content(db: Db, identity: str, language: str, revision: str | None) -> str | None:
        row = db.execute(
            "SELECT content FROM revision WHERE decision = %s AND language = %s AND hash = %s",
            (identity, language, revision),
        ).fetchone()
        return row["content"] if row else None

    def broken_revision(self) -> str | None:
        """The first revision whose hash does not match its text and its predecessor."""
        with transaction(self.dsn) as db:
            for row in db.execute("SELECT * FROM revision ORDER BY decision, language, recorded_at"):
                if revision_hash(row["content"], row["previous"]) != row["hash"]:
                    return f"{row['decision']} {row['language']} {short_revision(row['hash'])}"
        return None

    # ------------------------------------------------------------------ relations

    @staticmethod
    def _link(
        db: Db,
        origin: str,
        relation: str,
        target: str,
        how: str,
        by: str,
        *,
        part: str | None = None,
        evidence: str | None = None,
        checked: str | None = None,
    ) -> bool:
        done = db.execute(
            "INSERT INTO link (origin_node, relation, target_node, part, origin, evidence, made_by, checked_by) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
            "ON CONFLICT (origin_node, relation, target_node) WHERE valid_to IS NULL DO NOTHING",
            (origin, relation, target, part, how, evidence, by, checked),
        )
        return done.rowcount == 1

    def _relate(self, db: Db, source: str, actor: Actor) -> None:
        """Turn the words of the status lines into links. What the source no longer says ends today."""
        rows = db.execute(
            "SELECT d.id, d.status, d.status_line, e.path FROM decision d JOIN edition e ON e.decision = d.id "
            "WHERE d.source = %s AND e.source = d.source AND e.file_revision IS NOT NULL ORDER BY e.language = 'base' DESC",
            (source,),
        ).fetchall()
        by_path = {r["path"]: r["id"] for r in rows}
        status = {r["id"]: r["status"] for r in rows}
        said: dict[tuple[str, str, str], list[tuple[bool, str | None, str]]] = {}
        for row in rows:
            for stated in stated_relations(row["status_line"]):
                other = by_path.get(normpath(str(PurePosixPath(row["path"]).parent / stated.path)))
                if other and other != row["id"]:
                    pair = (other, row["id"]) if stated.reverse else (row["id"], other)
                    said.setdefault((pair[0], stated.relation, pair[1]), []).append(
                        (stated.partial, stated.part, row["status_line"])
                    )
        live = {
            (r["origin_node"], r["relation"], r["target_node"]): r
            for r in db.execute(
                "SELECT l.* FROM link l JOIN decision d ON d.id = l.origin_node WHERE d.source = %s AND l.origin = 'stated' AND l.valid_to IS NULL",
                (source,),
            )
        }
        for key, ways in said.items():
            parts = sorted({part for _, part, _ in ways if part}, key=len)
            partial = any(p for p, _, _ in ways)
            part = parts[-1] if parts else ("?" if partial else None)
            # "superseded by A and B" with "A supersedes a part": together they replace all of it, and nothing is open.
            if part == "?" and status.get(key[2]) == "superseded":
                part = "a share of it"
            if key in live and live[key]["part"] == part:
                continue
            if key in live:
                db.execute("UPDATE link SET valid_to = clock_timestamp() WHERE id = %s", (live[key]["id"],))
            confirmed = db.execute(
                "SELECT part FROM link WHERE origin_node = %s AND relation = %s AND target_node = %s AND valid_to IS NULL",
                key,
            ).fetchone()
            if not confirmed:
                self._link(
                    db,
                    *key,
                    "stated",
                    actor.name,
                    part=part,
                    evidence=" / ".join(sorted({line for _, _, line in ways})),
                )
        for key, row in live.items():
            if key not in said:
                db.execute("UPDATE link SET valid_to = clock_timestamp() WHERE id = %s", (row["id"],))

    def _read_map(self, db: Db, repo: GitRepo, source: Row, actor: Actor) -> None:
        text = repo.read([mapfile.PATH]).get(mapfile.PATH)
        if not text:
            return
        try:
            known = mapfile.parse(text)
        except ValueError:
            return  # the files are the authority; a broken map is rebuilt at the next write
        for name in ("area", "project"):
            if getattr(known, name) and not source[name]:
                db.execute(f"UPDATE source SET {name} = %s WHERE id = %s", (getattr(known, name), source["id"]))
        for mapped in known.decisions:
            if db.execute("SELECT 1 FROM decision WHERE id = %s AND source = %s", (mapped.id, source["id"])).fetchone():
                for target in mapped.governs:
                    self._link(
                        db,
                        mapped.id,
                        "governs",
                        f"code:{source['id']}:{target}",
                        "stated",
                        actor.name,
                        evidence=mapfile.PATH,
                    )

    def infer(self, actor: Actor, items: Sequence[dict[str, Any]]) -> list[str]:
        """Take the proposals of the central agent. Each item gets its own answer, and nothing here is a fact yet."""
        return [self._infer_one(actor, item) for item in items]

    def _infer_one(self, actor: Actor, item: dict[str, Any]) -> str:
        try:
            with transaction(self.dsn) as db:
                decision = self.decision(db, str(item.get("decision", "")))
                kind = item.get("kind")
                quote = str(item.get("evidence", "")).strip()
                if quote and quote not in self._current_text(db, decision["id"]):
                    raise Refused("the evidence is not in the text of the decision; quote it word for word")
                if kind == "scope":
                    return self._infer_scope(db, actor, decision, item, quote)
                if kind == "link":
                    return self._infer_link(db, actor, decision, item, quote)
                raise Refused("kind must be `scope` or `link`")
        except (Refused, ValueError) as error:
            return f"refused: {error}"

    def _infer_scope(self, db: Db, actor: Actor, decision: Row, item: dict[str, Any], quote: str) -> str:
        scope = self._scope_of(db, decision, item)
        if decision["scope_origin"] in ("confirmed", "stated"):
            raise Refused("the scope of this decision is already settled")
        db.execute(
            "UPDATE decision SET scope_where = %s, scope_at = %s, disciplines = %s, scope_origin = 'inferred' WHERE id = %s",
            (scope.where, scope.at, sorted(scope.disciplines), decision["id"]),
        )
        record(
            db,
            actor,
            "scope inferred",
            decision["id"],
            where=scope.where,
            at=scope.at,
            disciplines=sorted(scope.disciplines),
            evidence=quote,
        )
        self._ask_scope(db, decision["source"])
        return f"inferred: {decision['id']} counts in {scope.where}"

    def _scope_of(self, db: Db, decision: Row, item: dict[str, Any]) -> Scope:
        source = self.source(db, decision["source"])
        where = str(item.get("where", "repository"))
        given = str(item.get("at") or "")
        at = {
            "everything": "",
            "area": given or source["area"] or "",
            "project": given or source["project"] or "",
            "repository": source["id"],
        }.get(where)
        if at is None:
            at = f"{source['id']}:{given}" if given else ""
        return Scope(where, at, read_disciplines(item.get("disciplines", ())))

    def _infer_link(self, db: Db, actor: Actor, decision: Row, item: dict[str, Any], quote: str) -> str:
        relation, target = str(item.get("relation", "")), str(item.get("target", ""))
        if relation not in (
            "affects",
            "governs",
            "depends_on",
            "conflicts_with",
            "completes",
            "child_of",
            "follows",
            "cites",
        ):
            raise Refused("this relation cannot be inferred; `supersedes` comes from the source or from a person")
        if not quote:
            raise Refused("a link needs evidence: a passage of the decision, word for word")
        if relation in ("depends_on", "conflicts_with", "completes", "child_of"):
            other = self.decision(db, target)
            target = other["id"]
            if relation == "child_of":
                self._check_child(db, decision, other)
        elif relation == "governs":
            source = self.source(db, decision["source"])
            if target.partition("#")[0] not in self._repo(source).files():
                raise Refused(f"{target.partition('#')[0]} is not a tracked file of {source['name']}")
            target = f"code:{source['id']}:{target}"
        else:
            target = f"{'thing' if relation == 'affects' else 'ref'}:{' '.join(target.split())[:200]}"
        before = db.execute(
            "SELECT 1 FROM event WHERE action = 'link rejected' AND subject = %s AND detail->>'relation' = %s AND detail->>'target' = %s AND detail->>'evidence' = %s",
            (decision["id"], relation, target, quote),
        ).fetchone()
        if before:
            raise Refused("this link was rejected before, with the same evidence")
        if not self._link(db, decision["id"], relation, target, "inferred", actor.name, evidence=quote):
            return "known: this link exists already"
        record(db, actor, "link inferred", decision["id"], relation=relation, target=target, evidence=quote)
        return f"inferred: {decision['id']} -{relation}-> {target}"

    def review(self, actor: Actor, link_id: int, agree: bool, reason: str) -> str:
        """A second agent reads the passage and agrees or not. Nobody checks their own link."""
        if not reason.strip():
            raise Refused("say why, in one sentence")
        with transaction(self.dsn) as db:
            link = db.execute("SELECT * FROM link WHERE id = %s AND valid_to IS NULL FOR UPDATE", (link_id,)).fetchone()
            if not link or link["origin"] != "inferred":
                raise Refused("there is no open inference with this number")
            if link["made_by"] == actor.name:
                raise Refused("another agent must check this link; you made it")
            if agree:
                db.execute(
                    "UPDATE link SET origin = 'cross-checked', checked_by = %s WHERE id = %s", (actor.name, link_id)
                )
            else:
                db.execute("UPDATE link SET valid_to = clock_timestamp() WHERE id = %s", (link_id,))
            detail = {
                "relation": link["relation"],
                "target": link["target_node"],
                "evidence": link["evidence"],
                "reason": reason,
            }
            record(db, actor, "link cross-checked" if agree else "link rejected", link["origin_node"], **detail)
        return "cross-checked" if agree else "rejected"

    def _check_child(self, db: Db, child: Row, parent: Row) -> None:
        source = self.source(db, child["source"])
        home = Place(source["id"], source["area"], source["project"])
        if not inside(self.scope(child), self.scope(parent), home):
            raise Refused("the scope of the child must lie inside the scope of its parent")

    # ------------------------------------------------------------------ reading

    @staticmethod
    def scope(decision: Row) -> Scope:
        return Scope(
            decision["scope_where"], decision["scope_at"] or decision["source"], frozenset(decision["disciplines"])
        )

    def decision(self, db: Db, name: str) -> Row:
        """By `D-...`, by an unambiguous start of it, or by `repository:number`."""
        source, _, number = name.rpartition(":")
        if source:
            rows = db.execute(
                "SELECT d.* FROM decision d JOIN source s ON s.id = d.source WHERE (s.name = %s OR s.id = %s) AND ltrim(d.number, '0') = ltrim(%s, '0')",
                (source, source, number),
            ).fetchall()
        else:
            start = name if name.startswith("D-") else f"D-{name}"
            if len(start) < 8:
                raise Refused("name a decision as `repository:number` or with 6 or more characters of its D- identity")
            rows = db.execute("SELECT * FROM decision WHERE starts_with(id, %s)", (start,)).fetchall()
        if len(rows) != 1:
            raise Refused(f"{'no decision matches' if not rows else 'more than one decision matches'} '{name}'")
        return rows[0]

    def _current_text(self, db: Db, identity: str) -> str:
        rows = db.execute(
            "SELECT r.content FROM edition e JOIN revision r ON r.decision = e.decision AND r.language = e.language AND r.hash = e.hub_revision WHERE e.decision = %s",
            (identity,),
        )
        return "\n".join(row["content"] for row in rows)

    def applying(self, name: str, path: str, disciplines: Iterable[str] = ()) -> list[Row]:
        """The decisions in force for one file, the widest first."""
        with transaction(self.dsn) as db:
            source = self.source(db, name)
            known = read_disciplines(disciplines) or frozenset(source["disciplines"])
            place = Place(source["id"], source["area"], source["project"], path, known)
            rows = db.execute("SELECT * FROM decision WHERE status = 'accepted' ORDER BY id").fetchall()
        return sorted((r for r in rows if applies(self.scope(r), place)), key=lambda r: -WHERE[r["scope_where"]])

    # ------------------------------------------------------------------ questions

    def _put(
        self,
        db: Db,
        kind: str,
        source: str | None,
        subject: str,
        facts: dict[str, Any],
        options: list[str],
        seen: object,
        weight: int,
        **payload: object,
    ) -> str:
        """One question for one state of the world: while nothing changed, it has the same key and is asked once."""
        key = _key(kind, subject, seen)
        db.execute(
            "UPDATE question SET state = 'withdrawn' WHERE kind = %s AND subject = %s AND state = 'open' AND id <> %s",
            (kind, subject, key),
        )
        db.execute(
            "INSERT INTO question (id, kind, source, subject, prompt, options, payload, seen, weight) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) "
            "ON CONFLICT (id) DO UPDATE SET state = CASE WHEN question.state = 'withdrawn' THEN 'open' ELSE question.state END",
            (
                key,
                kind,
                source,
                subject,
                question(kind, facts),
                options,
                json.dumps({**payload, "facts": facts}),
                json.dumps(seen, default=str),
                weight,
            ),
        )
        return key

    def _ask(self, db: Db, source: str, report: SyncReport) -> None:
        name = self.source(db, source)["name"]
        for path in report.doubtful:
            self._put(
                db,
                "doubtful",
                source,
                f"{source}:{path}",
                {"repo": name, "path": path},
                ["yes", "no"],
                path,
                2,
                path=path,
            )
        waiting = db.execute(
            "SELECT id, status, title FROM decision WHERE source = %s AND NOT confirmed AND author IS NULL ORDER BY id",
            (source,),
        ).fetchall()
        if waiting:
            count = {s: sum(r["status"] == s for r in waiting) for s in sorted({r["status"] for r in waiting})}
            seen = [[r["id"], r["status"]] for r in waiting]
            self._put(
                db,
                "adopt",
                source,
                source,
                {"repo": name, "counts": [[s, n] for s, n in count.items()]},
                ["yes", "no"],
                seen,
                5,
                ids=[r["id"] for r in waiting],
            )
        self._withdraw_empty(db, "adopt", source, bool(waiting))
        for row in db.execute(
            "SELECT l.*, a.number AS an, a.title AS at, b.number AS bn, b.title AS bt FROM link l JOIN decision a ON a.id = l.origin_node "
            "JOIN decision b ON b.id = l.target_node WHERE a.source = %s AND l.part = '?' AND l.valid_to IS NULL",
            (source,),
        ).fetchall():
            facts = {"repo": name, "a": row["an"], "at": row["at"], "b": row["bn"], "bt": row["bt"]}
            self._put(
                db,
                "part",
                source,
                f"link:{row['origin_node']}:{row['target_node']}",
                facts,
                [],
                row["evidence"],
                4,
                link=row["id"],
                evidence=row["evidence"],
            )
        for edition in db.execute(
            "SELECT e.*, d.number, d.title FROM edition e JOIN decision d ON d.id = e.decision WHERE e.source = %s",
            (source,),
        ).fetchall():
            state = twin_state(edition)
            subject = f"{edition['decision']}:{edition['language']}"
            seen = [edition["file_revision"], edition["hub_revision"]]
            label = f"{name}:{edition['number']} ({edition['title']}, {edition['path']})"
            if state == "both changed":
                self._put(
                    db,
                    "conflict",
                    source,
                    subject,
                    {"label": label},
                    ["file", "hub"],
                    seen,
                    9,
                )
            elif state == "file missing":
                self._put(
                    db,
                    "missing",
                    source,
                    subject,
                    {"label": label},
                    ["restore", "retire"],
                    seen,
                    7,
                )
            else:
                db.execute(
                    "UPDATE question SET state = 'withdrawn' WHERE kind IN ('conflict', 'missing') AND subject = %s AND state = 'open'",
                    (subject,),
                )
        self._ask_scope(db, source)
        self._ask_write(db, source)

    @staticmethod
    def _withdraw_empty(db: Db, kind: str, subject: str, keep: bool) -> None:
        if not keep:
            db.execute(
                "UPDATE question SET state = 'withdrawn' WHERE kind = %s AND subject = %s AND state = 'open'",
                (kind, subject),
            )

    def _ask_scope(self, db: Db, source: str) -> None:
        rows = db.execute(
            "SELECT * FROM decision WHERE source = %s AND scope_origin = 'inferred' ORDER BY id", (source,)
        ).fetchall()
        self._withdraw_empty(db, "scope", source, bool(rows))
        if not rows:
            return
        name = self.source(db, source)["name"]
        lines = [
            f"{r['number']} {r['title']}: {r['scope_where']}, {', '.join(r['disciplines']) or 'all disciplines'}"
            for r in rows
        ]
        seen = [[r["id"], r["scope_where"], r["scope_at"], r["disciplines"]] for r in rows]
        self._put(
            *(
                db,
                "scope",
                source,
                source,
                {"repo": name, "n": len(rows)},
                ["yes", "no"],
                seen,
                3,
            ),
            ids=[r["id"] for r in rows],
            lines=lines,
        )

    def _ask_write(self, db: Db, source: str) -> None:
        try:
            plan = self._plan(db, source)
        except Refused:
            return  # the folder is on another computer; the next sync there asks
        self._withdraw_empty(db, "write", source, bool(plan))
        if plan:
            row = self.source(db, source)
            branch = f"adr-hub/{BRANCH_TOPIC}" if row["mode"] == "branch" else self._repo(row).branch()
            seen = {
                path: hashlib.sha256(text.encode()).hexdigest()[:16]
                for path, text in plan.items()
                if path != mapfile.PATH
            }
            self._put(
                db,
                "write",
                source,
                source,
                {"repo": row["name"], "n": len(plan), "branch": branch},
                ["yes", "no"],
                seen,
                6,
                files=sorted(plan),
            )

    def pulse(self, actor: Actor, limit: int = ASK_AT_ONCE) -> dict[str, Any]:
        """What needs a person now, the most important first."""
        with transaction(self.dsn) as db:
            rows = db.execute(
                "SELECT * FROM question WHERE state = 'open' ORDER BY (memory = 'disagrees') DESC NULLS LAST, weight DESC, asked_at, id"
            ).fetchall()
            one = db.execute(
                "SELECT (SELECT count(*) FROM decision) AS decisions, (SELECT count(*) FROM decision WHERE confirmed) AS confirmed, "
                "(SELECT count(*) FROM question WHERE state = 'settled') AS settled, "
                "(SELECT count(*) FROM link WHERE origin = 'inferred' AND valid_to IS NULL) AS inferred"
            ).fetchone()
        return {**(one or {}), "open": len(rows), "questions": rows[: min(limit, ASK_AT_ONCE)]}

    def remember(self, actor: Actor, question: str, verdict: str, note: str = "", pointer: str = "") -> str:
        """Take the comparison with the user's own memory. Its text stays with the user; here comes one sentence."""
        if verdict not in ("agrees", "disagrees", "nothing found"):
            raise Refused("the verdict is `agrees`, `disagrees` or `nothing found`")
        if len(note) > 240 or "\n" in note:
            raise Refused("send one short sentence, not the text of the memory")
        with transaction(self.dsn) as db:
            row = self._open(db, question)
            settles = verdict == "agrees" and row["kind"] in MEMORY_MAY_SETTLE and row["options"]
            db.execute(
                "UPDATE question SET memory = %s, memory_note = %s, memory_pointer = %s, state = %s WHERE id = %s",
                (verdict, note, pointer, "settled" if settles else "open", question),
            )
            if settles and row["kind"] == "scope":
                db.execute(
                    "UPDATE decision SET scope_origin = 'supported by memory' WHERE id = ANY(%s) AND scope_origin = 'inferred'",
                    (row["payload"]["ids"],),
                )
            record(db, actor, "compared with memory", question, verdict=verdict, settled=bool(settles))
        return "settled" if settles else "still needs the person"

    @staticmethod
    def _open(db: Db, question: str) -> Row:
        row = db.execute("SELECT * FROM question WHERE id = %s FOR UPDATE", (question,)).fetchone()
        if not row:
            raise Refused(f"there is no question {question}")
        if row["state"] != "open":
            raise Refused(f"question {question} is {row['state']}")
        return row

    def confirm(self, actor: Actor, question: str, answer: str, *, channel: str, note: str = "") -> str:
        """Record the answer of the person, and do what it says. `channel` says how the person was asked."""
        with transaction(self.dsn) as db:
            row = self._open(db, question)
            answer = answer_of(row["options"], answer)
            if row["options"] and answer not in row["options"]:
                raise Refused(f"answer with one of: {', '.join(row['options'])}")
            if not answer:
                raise Refused("the answer is empty")
            basis = "the person's own answer"
            if row["memory"]:
                basis += f"; local memory: {row['memory']}"
            if row["payload"].get("evidence"):
                basis += f"; passage: {row['payload']['evidence']}"
            db.execute(
                "INSERT INTO confirmation (question, answer, note, person, agent, model, client, channel, basis, seen) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    question,
                    answer,
                    note or None,
                    actor.person,
                    actor.agent,
                    actor.model,
                    actor.client,
                    channel,
                    basis,
                    json.dumps(row["seen"]),
                ),
            )
            db.execute("UPDATE question SET state = 'answered' WHERE id = %s", (question,))
            record(
                db,
                actor,
                "confirmed",
                question,
                kind=row["kind"],
                about=row["subject"],
                answer=answer,
                note=note,
                channel=channel,
                basis=basis,
            )
            effect = getattr(self, f"_on_{row['kind']}")(db, actor, row, answer)
            if row["source"] and row["kind"] != "write":
                self._ask_write(db, row["source"])
        return str(effect)

    def _on_adopt(self, db: Db, actor: Actor, row: Row, answer: str) -> str:
        if answer == "no":
            return "nothing changed; correct the files, and the next sync asks again"
        db.execute("UPDATE decision SET confirmed = true WHERE id = ANY(%s)", (row["payload"]["ids"],))
        return f"{len(row['payload']['ids'])} twins confirmed as their repository states them"

    def _on_doubtful(self, db: Db, actor: Actor, row: Row, answer: str) -> str:
        return (
            "noted; give it a status and a number in the file, and the next sync takes it"
            if answer == "yes"
            else "noted; it will not be asked again"
        )

    def _on_part(self, db: Db, actor: Actor, row: Row, answer: str) -> str:
        link = db.execute(
            "UPDATE link SET valid_to = clock_timestamp() WHERE id = %s RETURNING *", (row["payload"]["link"],)
        ).fetchone()
        assert link
        whole = answer.lower() in ("all", "all of it", "whole", "tudo")
        self._link(
            db,
            link["origin_node"],
            link["relation"],
            link["target_node"],
            "confirmed",
            actor.person,
            part=None if whole else answer,
            evidence=link["evidence"],
        )
        return f"{link['origin_node']} replaces {'all' if whole else answer} of {link['target_node']}"

    def _on_scope(self, db: Db, actor: Actor, row: Row, answer: str) -> str:
        origin = "confirmed" if answer == "yes" else "default"
        db.execute(
            "UPDATE decision SET scope_origin = %s WHERE id = ANY(%s) AND scope_origin = 'inferred'",
            (origin, row["payload"]["ids"]),
        )
        if answer == "no":
            db.execute(
                "UPDATE decision SET scope_where = 'repository', scope_at = source, disciplines = '{}' WHERE id = ANY(%s) AND scope_origin = 'default'",
                (row["payload"]["ids"],),
            )
        return "scope confirmed" if answer == "yes" else "scope set back to the repository"

    def _on_conflict(self, db: Db, actor: Actor, row: Row, answer: str) -> str:
        edition = self._edition(db, row["subject"])
        keep = edition["file_revision"] if answer == "file" else edition["hub_revision"]
        text = self._content(db, edition["decision"], edition["language"], keep)
        assert text is not None
        if answer == "file":
            self._set(db, edition, hub_revision=keep, common_revision=keep)
            return "the text of the file stays; the other stays in the history"
        new = self._add_revision(
            db, edition["decision"], edition["language"], text, edition["file_revision"], "hub", datetime.now(UTC), None
        )
        self._set(db, edition, hub_revision=new, common_revision=edition["file_revision"])
        return "the text of the hub stays and waits to be written; the other stays in the history"

    def _on_missing(self, db: Db, actor: Actor, row: Row, answer: str) -> str:
        edition = self._edition(db, row["subject"])
        if answer == "retire":
            db.execute("UPDATE decision SET status = 'retired' WHERE id = %s", (edition["decision"],))
            db.execute(
                "UPDATE link SET valid_to = clock_timestamp() WHERE valid_to IS NULL AND origin_node = %s",
                (edition["decision"],),
            )
            db.execute(
                "DELETE FROM edition WHERE decision = %s AND language = %s", (edition["decision"], edition["language"])
            )
            return "retired; its history stays"
        return "the file will be written again"

    def _on_write(self, db: Db, actor: Actor, row: Row, answer: str) -> str:
        if answer == "no":
            return "nothing written"
        return self._write(db, actor, row["source"])

    @staticmethod
    def _edition(db: Db, subject: str) -> Row:
        identity, language = subject.split(":", 1)
        row = db.execute("SELECT * FROM edition WHERE decision = %s AND language = %s", (identity, language)).fetchone()
        assert row
        return row

    # ------------------------------------------------------------------ changing a decision

    def edit(self, actor: Actor, name: str, text: str, language: str = "base") -> str:
        """Change the twin. The file follows after a yes to the write."""
        with transaction(self.dsn) as db:
            decision = self.decision(db, name)
            row = self._edition(db, f"{decision['id']}:{language}")
            if decision["status"] in ("accepted", "superseded", "rejected"):
                raise Refused(f"an {decision['status']} decision is not edited; propose a new one that replaces it")
            if twin_state(row) == "both changed":
                raise Refused("this twin has an open conflict; settle it first")
            content = normalise(text)
            if self._content(db, decision["id"], language, row["hub_revision"]) == content:
                return "no change"
            new = self._add_revision(
                db, decision["id"], language, content, row["hub_revision"], "hub", datetime.now(UTC), None
            )
            self._set(db, row, hub_revision=new)
            record(db, actor, "twin changed", decision["id"], language=language, revision=new)
            self._ask_write(db, decision["source"])
        return f"twin ahead: {short_revision(new)}"

    # ------------------------------------------------------------------ writing to the source

    def _marker(self, db: Db, decision: Row) -> Marker:
        """Only confirmed or stated facts travel in the file."""
        settled = decision["scope_origin"] in ("confirmed", "stated")
        links = db.execute(
            "SELECT relation, target_node, part FROM link WHERE origin_node = %s AND valid_to IS NULL AND origin IN ('stated', 'confirmed') AND relation IN ('child_of', 'supersedes') ORDER BY target_node",
            (decision["id"],),
        ).fetchall()
        parent = next((r["target_node"] for r in links if r["relation"] == "child_of"), None)
        replaced = tuple(r["target_node"] for r in links if r["relation"] == "supersedes" and r["part"] is None)
        where = decision["scope_where"]
        if where == "path":
            where += ":" + decision["scope_at"].partition(":")[2]
        return Marker(
            decision["id"],
            where if settled else None,
            tuple(decision["disciplines"]) if settled else (),
            parent,
            replaced,
        )

    def _plan(self, db: Db, source_id: str) -> dict[str, str]:
        """Every file that must change so that the source holds the confirmed facts."""
        source = self.source(db, source_id)
        repo = self._repo(source)
        base = repo.pending(BRANCH_TOPIC) or "HEAD"
        rows = db.execute(
            "SELECT e.*, d.confirmed FROM edition e JOIN decision d ON d.id = e.decision WHERE e.source = %s ORDER BY e.path",
            (source_id,),
        ).fetchall()
        texts = repo.read([r["path"] for r in rows] + [mapfile.PATH], base)
        plan: dict[str, str] = {}
        for row in rows:
            state = twin_state(row)
            restore = state == "file missing" and self._answered(
                db, "missing", f"{row['decision']}:{row['language']}", "restore"
            )
            if state in ("both changed", "file missing") and not restore:
                continue
            if not (row["confirmed"] or restore or state == "twin ahead"):
                continue
            decision = self.decision(db, row["decision"])
            old = texts.get(row["path"])
            wanted = self._content(db, row["decision"], row["language"], row["hub_revision"])
            assert wanted is not None
            text = (
                old
                if old is not None and normalise(old) == wanted
                else wanted.replace("\n", "\r\n")
                if old and "\r\n" in old
                else wanted
            )
            new = stamp(text, self._marker(db, decision))
            if new != old:
                plan[row["path"]] = new
        if plan or mapfile.PATH in texts:
            new_map = self.map(db, source, repo)
            old_map = texts.get(mapfile.PATH)
            # The commit in the first line moves with every commit, so it alone is no reason to write.
            if old_map is None or plan or old_map.split("\n", 1)[1:] != new_map.split("\n", 1)[1:]:
                plan[mapfile.PATH] = new_map
        for path, text in self._more_files(db, source).items():
            if repo.read([path], base).get(path) != text:
                plan[path] = text
        return plan

    def _more_files(self, db: Db, source: Row) -> dict[str, str]:
        """Other files that travel with the map. The scanning hub adds the rules."""
        return {}

    @staticmethod
    def _answered(db: Db, kind: str, subject: str, answer: str) -> bool:
        row = db.execute(
            "SELECT c.answer FROM confirmation c JOIN question q ON q.id = c.question WHERE q.kind = %s AND q.subject = %s ORDER BY c.id DESC LIMIT 1",
            (kind, subject),
        ).fetchone()
        return bool(row and row["answer"] == answer)

    def map(self, db: Db, source: Row, repo: GitRepo) -> str:
        decisions = []
        for d in db.execute(
            "SELECT * FROM decision WHERE source = %s AND status <> 'retired' ORDER BY id", (source["id"],)
        ).fetchall():
            editions = db.execute(
                "SELECT * FROM edition WHERE decision = %s ORDER BY language = 'base' DESC, language", (d["id"],)
            ).fetchall()
            if not editions:
                continue
            links = db.execute(
                "SELECT * FROM link WHERE origin_node = %s AND valid_to IS NULL AND origin IN ('stated', 'confirmed')",
                (d["id"],),
            ).fetchall()
            prefix = f"code:{source['id']}:"
            decisions.append(
                mapfile.Mapped(
                    d["id"],
                    d["number"] or "",
                    editions[0]["path"],
                    short_revision(editions[0]["hub_revision"]),
                    d["status"],
                    tuple(e["path"] for e in editions[1:]),
                    tuple(r["target_node"].removeprefix(prefix) for r in links if r["relation"] == "governs"),
                    tuple(
                        (r["target_node"], r["part"])
                        for r in links
                        if r["relation"] == "supersedes" and r["part"] not in (None, "?")
                    ),
                )
            )
        return mapfile.render(
            mapfile.RepoMap(
                source["id"],
                repo.head(),
                source["area"],
                source["project"],
                tuple(source["disciplines"]),
                tuple(decisions),
            )
        )

    def plan(self, name: str) -> dict[str, tuple[str | None, str]]:
        """What would be written: for each file, the text now and the text after."""
        with transaction(self.dsn) as db:
            source = self.source(db, name)
            plan = self._plan(db, source["id"])
            repo = self._repo(source)
            now = repo.read(plan, repo.pending(BRANCH_TOPIC) or "HEAD")
        return {path: (now.get(path), text) for path, text in plan.items()}

    def _write(self, db: Db, actor: Actor, source_id: str) -> str:
        source = self.source(db, source_id)
        plan = self._plan(db, source_id)
        if not plan:
            return "nothing to write"
        repo = self._repo(source)
        message = f"Record the identity and scope of decisions in {len(plan)} files"
        commit_with = (
            repo.commit_direct if source["mode"] == "direct" else lambda f, m: repo.commit_on_branch(BRANCH_TOPIC, f, m)
        )
        branch, commit = commit_with(plan, message)
        record(db, actor, "written", source_id, branch=branch, commit=commit, files=sorted(plan))
        return f"{len(plan)} files committed on {branch} at {commit[:7]}; nothing was pushed"
