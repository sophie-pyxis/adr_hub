"""Compare code and infrastructure with the decisions in force, piece by piece."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from . import checks, report
from .checks import Difference, Rule, make_rule
from .db import Actor, Db, Row, record, transaction
from .drafts import DecisionHub
from .gitrepo import GitError, GitRepo
from .hub import Refused, _key
from .notation import one_line
from .scope import Place, applies

FRESH = timedelta(days=7)
BIGGEST_FILE = 400_000


@dataclass
class Scan:
    source: str
    commit: str
    files: int = 0
    found: list[Difference] = field(default_factory=list)
    excused: int = 0
    rules: int = 0
    uncovered: list[str] = field(default_factory=list)
    no_code: list[str] = field(default_factory=list)
    folder: str = ""


@dataclass(frozen=True)
class Verdict:
    """What one resource rule can say, given what was seen."""

    rule: str
    decision: str
    label: str
    answer: str
    why: str
    found: tuple[Difference, ...] = ()


class ScanHub(DecisionHub):
    """The hub that also checks reality."""

    # ------------------------------------------------------------------ rules

    def propose_rule(self, actor: Actor, decision: str, says: str, body: dict[str, Any]) -> str:
        """Draft a rule from one passage. The question shows what it would find today."""
        with transaction(self.dsn) as db:
            row = self.decision(db, decision)
            if says not in self._current_text(db, row["id"]):
                raise Refused("`says` must be a passage of the decision, word for word")
            if row["status"] != "accepted":
                raise Refused("only an accepted decision can have a rule")
            key = "R-" + _key(row["id"], says, body)[2:]
            rule = make_rule(key, row["id"], self._label(db, row), one_line(says, 300), body)
            done = db.execute(
                "INSERT INTO rule (id, decision, says, body, made_by) VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
                (key, row["id"], says, json.dumps(body), actor.name),
            )
            if not done.rowcount:
                return f"known: {key} exists already"
            today = self._today(db, rule, row)
            what, what_pt = self._words(rule)
            facts = {"label": rule.label, "what": what, "found": today[0], "what_pt": what_pt, "found_pt": today[1]}
            self._put(db, "rule", row["source"], key, facts, ["yes", "no"], [key], 4, rule=key, evidence=says)
            record(db, actor, "rule proposed", key, decision=row["id"], body=body)
        return f"proposed: {key}; today it finds {today[0]}"

    def _today(self, db: Db, rule: Rule, decision: Row) -> tuple[str, str]:
        """What the rule would find now, in both languages, so that nobody accepts it blindly."""
        if rule.check == "resource":
            return (
                "what the infrastructure shows at the next check",
                "o que a infraestrutura mostrar na próxima checagem",
            )
        count, names = 0, []
        for source in db.execute("SELECT * FROM source ORDER BY name").fetchall():
            try:
                files = self._files(self._repo(source), None)
            except Refused:
                continue  # that folder is on another computer
            found = checks.check([rule], self._scoped(source, decision, files))
            count += len(found)
            names += [source["name"]] if found else []
        where = f" in {', '.join(names)}" if names else ""
        return f"{count} differences{where}", f"{count} diferenças{where.replace(' in ', ' em ', 1)}"

    @staticmethod
    def _words(rule: Rule) -> tuple[str, str]:
        paths, names = ", ".join(rule.paths), ", ".join(rule.names)
        here, aqui = (f" in {paths}", f" em {paths}") if rule.paths != ("**",) else ("", "")
        value = f" = {json.dumps(rule.equals)}" if rule.equals is not None else ""
        return {
            "forbid-text": (
                f"No line may match `{rule.pattern}`{here}.",
                f"Nenhuma linha pode conter `{rule.pattern}`{aqui}.",
            ),
            "require-text": (
                f"Every file{here} must match `{rule.pattern}`.",
                f"Todo arquivo{aqui} precisa conter `{rule.pattern}`.",
            ),
            "forbid-import": (f"Nothing may import {names}{here}.", f"Nada pode importar {names}{aqui}."),
            "forbid-dependency": (
                f"No package file may list {names}.",
                f"Nenhum arquivo de pacotes pode listar {names}.",
            ),
            "resource": (
                f"Declared resources need {', '.join(rule.fields)}{value}.",
                f"Recursos declarados precisam de {', '.join(rule.fields)}{value}.",
            ),
        }[rule.check]

    def _label(self, db: Db, decision: Row) -> str:
        return f"{self.source(db, decision['source'])['name']}:{decision['number']} {decision['title']}"

    def _on_rule(self, db: Db, actor: Actor, row: Row, answer: str) -> str:
        db.execute(
            "UPDATE rule SET state = %s WHERE id = %s",
            ("accepted" if answer == "yes" else "ended", row["payload"]["rule"]),
        )
        for other in db.execute("SELECT id FROM source WHERE id <> %s", (row["source"],)).fetchall():
            self._ask_write(db, other["id"])
        return "the rule is in force" if answer == "yes" else "the rule is dropped"

    def _rules(self, db: Db) -> list[tuple[Rule, Row]]:
        found = []
        for r in db.execute(
            "SELECT r.id AS rule_id, r.says AS rule_says, r.body, d.* FROM rule r JOIN decision d ON d.id = r.decision WHERE r.state = 'accepted' AND d.status = 'accepted' ORDER BY r.id"
        ):
            found.append((make_rule(r["rule_id"], r["id"], "", one_line(r["rule_says"], 300), r["body"]), r))
        return [(replace(rule, label=self._label(db, r)), r) for rule, r in found]

    def _exceptions(self, db: Db, source: str) -> list[dict[str, Any]]:
        rows = db.execute(
            "SELECT rule, path, reason, until FROM exception WHERE source = %s AND state = 'accepted' ORDER BY id",
            (source,),
        ).fetchall()
        return [{**r, "until": r["until"].isoformat()} for r in rows]

    def _more_files(self, db: Db, source: Row) -> dict[str, str]:
        """The rules that a pipeline of this repository needs. A private decision never travels to another repository."""
        chosen = []
        for rule, decision in self._rules(db):
            home = self.source(db, decision["source"])
            if home["private"] and home["id"] != source["id"]:
                continue
            if self._reaches(source, decision):
                chosen.append(rule)
        known = self._repo(source).read([checks.RULES_FILE])
        return {checks.RULES_FILE: checks.dump(chosen, self._exceptions(db, source["id"]))} if chosen or known else {}

    def _reaches(self, source: Row, decision: Row) -> bool:
        scope = self.scope(decision)
        if scope.where == "path":
            return scope.at.startswith(source["id"] + ":")
        return applies(
            scope, Place(source["id"], source["area"], source["project"], "", frozenset(source["disciplines"]))
        )

    # ------------------------------------------------------------------ exceptions

    def ask_exception(self, actor: Actor, rule: str, repository: str, path: str, reason: str, until: str) -> str:
        """An exception has a reason, an approver and an end."""
        end = date.fromisoformat(until)
        if not datetime.now(UTC).date() < end <= datetime.now(UTC).date() + timedelta(days=366):
            raise Refused("an exception ends within one year; after that, ask again or replace the decision")
        if len(reason.strip()) < 10:
            raise Refused("say why, so that the next reader can judge it")
        with transaction(self.dsn) as db:
            source = self.source(db, repository)
            known = next((r for r, _ in self._rules(db) if r.id == rule), None)
            if not known:
                raise Refused(f"there is no rule {rule} in force")
            row = db.execute(
                "INSERT INTO exception (rule, source, path, reason, until) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                (rule, source["id"], path, reason, end),
            ).fetchone()
            assert row
            facts = {
                "where": f"{source['name']}/{path}",
                "label": known.label,
                "until": until,
                "reason": one_line(reason, 200),
            }
            key = self._put(
                db,
                "exception",
                source["id"],
                f"exception:{row['id']}",
                facts,
                ["yes", "no"],
                [rule, path, until],
                5,
                exception=row["id"],
                evidence=known.says,
            )
            record(db, actor, "exception asked", rule, path=path, until=until, reason=reason)
        return key

    def _on_exception(self, db: Db, actor: Actor, row: Row, answer: str) -> str:
        db.execute(
            "UPDATE exception SET state = %s, person = %s WHERE id = %s",
            ("accepted" if answer == "yes" else "refused", actor.person, row["payload"]["exception"]),
        )
        return (
            "the exception counts until its end"
            if answer == "yes"
            else "no exception; fix the code or replace the decision"
        )

    # ------------------------------------------------------------------ scanning code

    @staticmethod
    def _files(repo: GitRepo, changed: set[str] | None) -> dict[str, str]:
        wanted = [f for f in repo.files() if checks.readable(f) and (changed is None or f in changed)]
        return {p: t for p, t in repo.read(wanted).items() if len(t) <= BIGGEST_FILE and "\0" not in t[:1000]}

    def _scoped(self, source: Row, decision: Row, files: dict[str, str]) -> dict[str, str]:
        scope, known = self.scope(decision), frozenset(source["disciplines"])
        home = Place(source["id"], source["area"], source["project"], "", known)
        # A decision may show the forbidden thing as an example, so its own files are not code.
        code = {p: t for p, t in files.items() if not p.endswith(".md")}
        return {p: t for p, t in code.items() if applies(scope, replace(home, path=p))}

    def scan(self, actor: Actor, name: str, *, full: bool = False, since: str = "", write: bool = False) -> Scan:
        """Everyday: only what changed since `since` or since the map. Full: every tracked text file."""
        with transaction(self.dsn) as db:
            source = self.source(db, name)
            repo = self._repo(source)
            changed = None if full else self._changed(repo, since)
            files = self._files(repo, changed)
            result = Scan(source["id"], repo.head(), len(files))
            exceptions, today = self._exceptions(db, source["id"]), datetime.now(UTC).date().isoformat()
            for rule, decision in self._rules(db):
                if rule.check == "resource" or not self._reaches(source, decision):
                    continue
                result.rules += 1
                for d in checks.check([rule], self._scoped(source, decision, files)):
                    if checks.excused(d, exceptions, today):
                        result.excused += 1
                    else:
                        result.found.append(d)
            for s in db.execute(
                "SELECT s.*, d.title FROM suspicion s JOIN decision d ON d.id = s.decision WHERE s.source = %s AND s.state <> 'dismissed' ORDER BY s.id",
                (source["id"],),
            ).fetchall():
                text = files.get(s["path"], "")
                if s["found"] in text:
                    line = text[: text.index(s["found"])].count("\n") + 1
                    certainty = "suspected" if s["state"] == "suspected" else "confirmed by a person"
                    end = line + s["found"].rstrip("\n").count("\n")
                    label = self._label(db, self.decision(db, s["decision"]))
                    result.found.append(
                        Difference(
                            f"S-{s['id']}",
                            s["decision"],
                            label,
                            s["title"],
                            s["path"],
                            line,
                            end,
                            s["found"],
                            certainty,
                            s["instead"],
                            s["why"],
                        )
                    )
            result.found.sort(key=lambda d: (d.certainty != "broken by rule", d.path, d.line))
            if full:
                self._reverse(db, source, files, result)
            record(
                db,
                actor,
                "scanned",
                source["id"],
                commit=result.commit,
                files=result.files,
                full=full,
                differences=len(result.found),
            )
        if write:
            result.folder = self._save(repo, source, result, files)
        return result

    @staticmethod
    def _changed(repo: GitRepo, since: str) -> set[str]:
        from . import mapfile

        if not since and (text := repo.read([mapfile.PATH]).get(mapfile.PATH)):
            since = mapfile.parse(text).commit
        if not since:
            raise Refused("this repository has no map yet; ask for a full scan")
        try:
            return set(repo.changed_since(since))
        except GitError:
            raise Refused(f"the commit {since[:12]} is not in this clone; ask for a full scan") from None

    @staticmethod
    def _reverse(db: Db, source: Row, files: dict[str, str], result: Scan) -> None:
        """Code that no decision names, and decisions with no code."""
        prefix = f"code:{source['id']}:"
        rows = db.execute(
            "SELECT origin_node, target_node FROM link WHERE relation = 'governs' AND valid_to IS NULL AND origin <> 'inferred' AND starts_with(target_node, %s)",
            (prefix,),
        ).fetchall()
        named = {r["target_node"].removeprefix(prefix).partition("#")[0] for r in rows}
        folders = {
            p.rsplit("/", 1)[0]
            for p in files
            if "/" in p and p.endswith((".py", ".ts", ".js", ".sql", ".tf", ".java", ".go", ".kt"))
        }
        result.uncovered = sorted(f for f in folders if not any(n.startswith(f + "/") for n in named))
        ruled = {r["decision"] for r in db.execute("SELECT decision FROM rule WHERE state = 'accepted'")}
        having = {r["origin_node"] for r in rows} | ruled
        result.no_code = [
            r["id"]
            for r in db.execute(
                "SELECT id FROM decision WHERE source = %s AND status = 'accepted' ORDER BY number", (source["id"],)
            )
            if r["id"] not in having
        ]

    @staticmethod
    def _save(repo: GitRepo, source: Row, result: Scan, files: dict[str, str]) -> str:
        base = Path(repo.path) / ".adr-hub" / "reports"
        folder = base / f"{datetime.now(UTC):%Y-%m-%d-%H%M%S}"
        folder.mkdir(parents=True, exist_ok=True)
        # The report may describe a weakness, so Git ignores it from the first moment.
        (base / ".gitignore").write_text("*\n", encoding="utf-8", newline="\n")
        notes = [f"commit {result.commit[:12]}, {result.files} files, {result.rules} rules, {result.excused} excused"]
        notes += [f"no decision names code in: {', '.join(result.uncovered[:20])}"] if result.uncovered else []
        notes += [f"no code or rule is linked to: {', '.join(result.no_code[:30])}"] if result.no_code else []
        (folder / "differences.md").write_text(
            report.markdown(source["name"], result.found, notes), encoding="utf-8", newline="\n"
        )
        (folder / "results.sarif").write_text(report.sarif(result.found), encoding="utf-8", newline="\n")
        if fixes := report.patch(result.found, files):
            (folder / "fixes.patch").write_text(fixes, encoding="utf-8", newline="")
        return str(folder)

    def suspect(
        self, actor: Actor, decision: str, repository: str, path: str, found: str, why: str, instead: str | None = None
    ) -> str:
        """An agent read the code and thinks that it differs. It stays a suspicion until a person says yes."""
        with transaction(self.dsn) as db:
            source, row = self.source(db, repository), self.decision(db, decision)
            text = self._repo(source).read([path]).get(path)
            if not checks.readable(path) or text is None:
                raise Refused(f"{path} is not a readable tracked file of {source['name']}")
            if not found.strip() or found not in text:
                raise Refused("`found` must be the code itself, character for character")
            if row["status"] != "accepted" or not applies(
                self.scope(row),
                Place(source["id"], source["area"], source["project"], path, frozenset(source["disciplines"])),
            ):
                raise Refused("this decision does not count for this file")
            made = db.execute(
                "INSERT INTO suspicion (decision, source, path, found, instead, why, made_by) VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING RETURNING id",
                (row["id"], source["id"], path, found, instead, one_line(why, 400), actor.name),
            ).fetchone()
            if not made:
                return "known: this place was reported before"
            facts = {"where": f"{source['name']}/{path}", "label": self._label(db, row), "why": one_line(why, 300)}
            self._put(
                db,
                "difference",
                source["id"],
                f"suspicion:{made['id']}",
                facts,
                ["yes", "no"],
                [found],
                3,
                suspicion=made["id"],
                evidence=found[:300],
            )
            record(db, actor, "difference suspected", row["id"], path=path, why=why)
        return f"suspected: S-{made['id']}"

    def _on_difference(self, db: Db, actor: Actor, row: Row, answer: str) -> str:
        db.execute(
            "UPDATE suspicion SET state = %s WHERE id = %s",
            ("confirmed" if answer == "yes" else "dismissed", row["payload"]["suspicion"]),
        )
        return (
            "confirmed; fix the code, ask for an exception, or replace the decision"
            if answer == "yes"
            else "dismissed; it will not be reported again"
        )

    # ------------------------------------------------------------------ observations and infrastructure

    def observe(
        self,
        actor: Actor,
        lane: str,
        scope: str,
        resources: Sequence[dict[str, Any]],
        *,
        complete: bool,
        seen_at: datetime | None = None,
    ) -> str:
        """Keep what was seen, with its lane. Clouds forget their history in days or weeks; the hub does not."""
        if lane != "agent" and actor.agent:
            raise Refused("files and live inventories are read by the hub, not sent by an agent")
        if lane == "agent" and complete:
            raise Refused("what an agent saw is never complete")
        moment = seen_at or datetime.now(UTC)
        if moment > datetime.now(UTC) + timedelta(minutes=5):
            raise Refused("an observation cannot come from the future")
        with transaction(self.dsn) as db:
            db.execute(
                "INSERT INTO observation (lane, scope, complete, seen_at, made_by, resources) VALUES (%s, %s, %s, %s, %s, %s)",
                (lane, scope, complete, moment, actor.name, json.dumps(list(resources))),
            )
            record(db, actor, "observed", scope, lane=lane, resources=len(resources), complete=complete)
        return f"{len(resources)} resources of {scope}, lane {lane}"

    def verify(self, scope: str, now: datetime | None = None) -> list[Verdict]:
        """Broken, holds, holds as declared, or unknown. Never more certain than what was seen."""
        now = now or datetime.now(UTC)
        with transaction(self.dsn) as db:
            latest = {
                r["lane"]: r
                for r in db.execute(
                    "SELECT DISTINCT ON (lane) * FROM observation WHERE scope = %s ORDER BY lane, seen_at DESC, id DESC",
                    (scope,),
                )
            }
            rules = [rule for rule, _ in self._rules(db) if rule.check == "resource"]
        return [self._judge(rule, latest, now) for rule in rules]

    @staticmethod
    def _judge(rule: Rule, latest: dict[str, Row], now: datetime) -> Verdict:
        def say(answer: str, why: str, found: Sequence[Difference] = ()) -> Verdict:
            return Verdict(rule.id, rule.decision, rule.label, answer, why, tuple(found))

        if not latest:
            return say("unknown", "nobody looked at this scope")
        fresh = {lane: r for lane, r in latest.items() if now - r["seen_at"] <= FRESH}
        for lane in ("live", "file", "agent"):
            if lane in fresh and (found := checks.check_resources([rule], fresh[lane]["resources"])):
                return say("broken", f"seen {fresh[lane]['seen_at']:%Y-%m-%d} in lane {lane}", found)
        if not fresh:
            newest = max(r["seen_at"] for r in latest.values())
            return say("unknown", f"the last look was on {newest:%Y-%m-%d}, more than {FRESH.days} days ago")
        types = {f.split("=", 1)[0] for f in rule.fields}

        def relevant(row: Row) -> int:
            return sum(r["type"] in types for r in row["resources"])

        if "live" in fresh and fresh["live"]["complete"]:
            return say("holds", f"{relevant(fresh['live'])} resources checked in a complete inventory")
        if "file" in fresh:
            return say(
                "holds as declared",
                f"{relevant(fresh['file'])} declared resources checked; manual changes are not visible",
            )
        return say("unknown", "what was seen is partial, so absence cannot be shown")


def pipeline(folder: Path, plan: str | None = None, since: str = "") -> tuple[list[Difference], int]:
    """For a build: the rules from the committed file, and no server or database."""
    from .terraform import resources

    repo = GitRepo(folder)
    text = repo.read([checks.RULES_FILE]).get(checks.RULES_FILE)
    if not text:
        raise Refused(f"there is no {checks.RULES_FILE} in this repository")
    rules, exceptions = checks.load(text)
    files = ScanHub._files(repo, set(repo.changed_since(since)) if since else None)
    code = {p: t for p, t in files.items() if not p.endswith(".md")}
    found = checks.check(rules, code) + (checks.check_resources(rules, resources(plan)) if plan else [])
    today = datetime.now(UTC).date().isoformat()
    left = [d for d in found if not checks.excused(d, exceptions, today)]
    return left, len(found) - len(left)


__all__ = ["Scan", "ScanHub", "Verdict", "pipeline"]
