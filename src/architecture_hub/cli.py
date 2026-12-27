"""Commands for the person: prepare, connect, see, answer. Agents use MCP."""

from __future__ import annotations

import argparse
import difflib
import getpass
import io
import json
import os
import platform
import shutil
import sys
from pathlib import Path

from . import deploy
from .db import Actor, LocalServer, backup, broken_event, prepare, transaction
from .hub import Refused
from .keys import create, find
from .paths import BUDGETS, ENVIRONMENTS, FORMS, LIMITS, NEEDS, way
from .personas import PERSONAS
from .report import markdown, sarif
from .scans import pipeline
from .scope import DISCIPLINES
from .texts import NAMES, question, valid
from .welcome import ArchitectureHub


def _dsn(environment: str | None) -> str:
    """The named environment, the address in ADR_HUB_DSN, or our own Postgres on this computer."""
    named = deploy.address(environment) or (
        deploy.safe_address(os.environ["ADR_HUB_DSN"]) if os.environ.get("ADR_HUB_DSN") else None
    )
    if named:
        prepare(named)
        return named
    server = LocalServer()
    server.start()
    return server.dsn


def _parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(
        prog="adr-hub", description="Architecture decisions as digital twins of the files in your repositories."
    )
    top.add_argument("--person", default=os.environ.get("ADR_HUB_PERSON") or getpass.getuser())
    top.add_argument(
        "--env",
        default=os.environ.get("ADR_HUB_ENV"),
        help="an environment of environments.toml, such as dev, uat or prod",
    )
    sub = top.add_subparsers(dest="command", required=True)
    connect = sub.add_parser("connect", help="register a repository and find its decisions")
    connect.add_argument("folder", nargs="+")
    connect.add_argument("--mode", choices=["branch", "direct"], default="branch")
    connect.add_argument("--area")
    connect.add_argument("--project")
    connect.add_argument("--disciplines", default="", help=", ".join(DISCIPLINES))
    connect.add_argument("--private", action="store_true")
    connect.add_argument("--central", action="store_true", help="decisions wider than one repository live here")
    for name, text in (("sync", "compare files and twins"), ("diff", "show what would be written")):
        sub.add_parser(name, help=text).add_argument("repository", nargs="?", default="")
    pulse = sub.add_parser("pulse", help="what needs you now")
    pulse.add_argument("--hook", action="store_true", help="output for the start of a session")
    answer = sub.add_parser("answer", help="answer one question")
    answer.add_argument("question")
    answer.add_argument("answer")
    answer.add_argument("--note", default="")
    answer.add_argument("--code", default="")
    sub.add_parser("code", help="show the one-time code of a question").add_argument("question")
    scan = sub.add_parser("scan", help="compare code with the decisions in force, and save a report")
    scan.add_argument("repository")
    scan.add_argument("--full", action="store_true", help="the whole repository, not only what changed")
    scan.add_argument("--since", default="")
    seen = sub.add_parser("infrastructure", help="read `terraform show -json` and check it")
    seen.add_argument("scope")
    seen.add_argument("file", nargs="?", help="without a file: check what was seen before")
    build = sub.add_parser("ci", help="for a build: check the committed rules without a server")
    build.add_argument("--folder", default=".")
    build.add_argument("--since", default="", help="only files changed since this commit")
    build.add_argument("--plan", help="the output of `terraform show -json <plan>`")
    build.add_argument("--sarif", help="also write the result for code scanning")
    key = sub.add_parser("key", help="create the key of one agent")
    key.add_argument("name")
    key.add_argument(
        "--as",
        dest="persona",
        required=True,
        choices=list(PERSONAS),
        help="the kind of principal architect that this agent is",
    )
    learn = sub.add_parser("knowledge", help="load the common knowledge, or search it")
    learn.add_argument("question", nargs="*")
    sub.add_parser("screen-key", help="create your own key for the screens")
    screens = sub.add_parser("screens", help="open the read-only screens on this computer")
    screens.add_argument("--port", type=int, default=8020)
    me = sub.add_parser("me", help="your language, what you can spend, what binds you, and how you want to run the hub")
    me.add_argument("--language", help=", ".join(NAMES))
    me.add_argument("--form", choices=list(FORMS), help="local, cloud (free or cheap) or company")
    me.add_argument("--budget", choices=list(BUDGETS))
    me.add_argument("--serves", choices=list(NEEDS), default="me")
    me.add_argument("--limits", default="", help=", ".join(LIMITS))
    me.add_argument("--environments", choices=list(ENVIRONMENTS), default="one")
    me.add_argument("--way", help="the way that you choose")
    files = sub.add_parser("deploy", help="write the files for the way that you chose; nothing is created in any cloud")
    files.add_argument("--out", default="deploy")
    sub.add_parser("check", help="check the database of an environment")
    web = sub.add_parser("serve", help="one address for a team: MCP and screens")
    web.add_argument("--bind", default="127.0.0.1")
    web.add_argument("--port", type=int, default=8080)
    web.add_argument("--host", action="append", default=[], help="a public name of this address")
    sub.add_parser("backup", help="save the whole database to a file").add_argument("file")
    sub.add_parser("verify", help="check the seals of the history")
    sub.add_parser("mcp", help="serve MCP on standard input and output; needs ADR_HUB_KEY")
    sub.add_parser("stop", help="stop the local Postgres")
    return top


def _names(hub: ArchitectureHub, chosen: str) -> list[str]:
    with transaction(hub.dsn) as db:
        return [chosen] if chosen else [r["name"] for r in db.execute("SELECT name FROM source ORDER BY name")]


def _me(hub: ArchitectureHub, me: Actor, o: argparse.Namespace) -> None:
    """The first visit without an LLM."""
    if o.language:
        hub.set_language(me, valid(o.language))
    profile = hub.profile(me.person)
    if not profile:
        raise Refused(f"choose a language first: `adr-hub me --language <{' | '.join(NAMES)}>`")
    n = 1 if profile["language"].startswith("pt") else 0
    if o.form:
        hub.set_form(me, o.form)
        profile = hub.profile(me.person) or profile
    if o.budget:
        hub.set_situation(me, o.budget, o.serves, [x.strip() for x in o.limits.split(",") if x.strip()], o.environments)
    if o.way:
        hub.choose_way(me, o.way)
    profile = hub.profile(me.person)
    assert profile
    print(f"{NAMES.get(profile['language'], profile['language'])} | {profile['way'] or '-'}")
    if hub.next_step(me.person) == "form":
        print("\n".join(f"  adr-hub me --form {name}: {words[n]}" for name, words in FORMS.items()))
    elif hub.next_step(me.person) == "situation":
        print(
            "  adr-hub me --budget <{}> --serves <{}> --environments <{}> --limits <{}>".format(
                *("|".join(x) for x in (BUDGETS, NEEDS, ENVIRONMENTS)), ",".join(LIMITS)
            )
        )
    if "budget" in profile["situation"]:
        for fit in hub.ways(me.person):
            print(
                f"{'*' if fit.fits else ' '} {fit.way.id}: {fit.way.name[n]}. {fit.way.cost[n]}"
                + ("" if fit.fits else f" ({'; '.join(r[n] for r in fit.reasons)})")
            )


def run(arguments: list[str] | None = None) -> int:
    o = _parser().parse_args(arguments)
    if o.command == "stop":
        LocalServer().stop()
        return 0
    if o.command == "ci":
        found, excused = pipeline(Path(o.folder), Path(o.plan).read_text(encoding="utf-8") if o.plan else None, o.since)
        print(markdown(Path(o.folder).resolve().name, found, [f"{excused} excused"]))
        if o.sarif:
            Path(o.sarif).write_text(sarif(found), encoding="utf-8", newline="\n")
        return 1 if found else 0
    hub = ArchitectureHub(_dsn(o.env))
    me = Actor(o.person)
    if o.command == "connect":
        for folder in o.folder:
            report = hub.connect(
                *(Path(folder), me),
                mode=o.mode,
                area=o.area,
                project=o.project,
                disciplines=o.disciplines.split(","),
                private=o.private,
                central=o.central,
            )
            print(
                f"{Path(folder).resolve().name}: {len(report.new)} new decisions, {len(report.doubtful)} doubtful files"
            )
    elif o.command == "sync":
        for name in _names(hub, o.repository):
            r = hub.sync(name, me)
            print(
                f"{name}: "
                + (
                    "in step"
                    if r.quiet
                    else f"new {len(r.new)}, changed {len(r.file_ahead)}, conflict {len(r.both_changed)}, missing {len(r.missing)}"
                )
            )
    elif o.command == "diff":
        for name in _names(hub, o.repository):
            for path, (before, after) in hub.plan(name).items():
                print(
                    "".join(
                        difflib.unified_diff(
                            (before or "").splitlines(True),
                            after.splitlines(True),
                            f"{name}/{path}",
                            f"{name}/{path}",
                            n=1,
                        )
                    )
                )
    elif o.command == "pulse":
        from .server import pulse_text

        text = pulse_text(hub, me)
        if not o.hook:
            tongue = (hub.profile(me.person) or {}).get("language")
            text = (
                "\n".join(
                    f"{q['id']}  {question(q['kind'], q['payload']['facts'], tongue)}"
                    for q in hub.pulse(me)["questions"]
                )
                or "-"
            )
        if o.hook:
            text = f"HUB pulse. Compare q_ w/ memory you can reach -> show person only what is left, in their lang.\n{text}"
            text = json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}})
        print(text)
    elif o.command == "scan":
        result = hub.scan(me, o.repository, full=o.full, since=o.since, write=True)
        print(
            f"{result.files} files, {result.rules} rules, {len(result.found)} differences, {result.excused} excused\n{result.folder}"
        )
    elif o.command == "infrastructure":
        if o.file:
            from .terraform import resources

            print(hub.observe(me, "file", o.scope, resources(Path(o.file).read_text(encoding="utf-8")), complete=False))
        for v in hub.verify(o.scope):
            print(f"{v.answer}: {v.label} ({v.why})", *(f"  {d.found}" for d in v.found), sep="\n")
    elif o.command == "answer":
        print(hub.confirm(me, o.question, o.answer, channel="command line", note=o.note, code=o.code))
    elif o.command == "code":
        print(hub.code(o.person, o.question))
    elif o.command == "key":
        print(create(hub.dsn, o.name, o.person, "agent", o.persona))
    elif o.command == "knowledge":
        if not o.question:
            print(hub.load_pack(me))
        else:
            with transaction(hub.dsn) as db:
                print("\n".join(hub.knowledge_lines(hub.learn(db, " ".join(o.question)))) or "nothing found")
    elif o.command == "me":
        _me(hub, me, o)
    elif o.command == "deploy":
        profile = hub.profile(o.person)
        if not profile or not profile["way"]:
            raise Refused(
                "first choose a way: `adr-hub me --language en --form local`; `adr-hub me` shows what comes next"
            )
        for name, text in deploy.plan(
            way(profile["way"]), profile["situation"]["environments"], profile["language"]
        ).items():
            file = Path(o.out) / name
            if file.exists() and file.read_text(encoding="utf-8") != text:
                raise Refused(f"{file} exists and is different; move it, or use --out")
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text, encoding="utf-8", newline="\n")
            print(file)
    elif o.command == "check":
        with transaction(hub.dsn) as db:
            row = db.execute(
                "SELECT split_part(version(), ' ', 2) AS postgres, (SELECT count(*) FROM decision) AS n, coalesce((SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()), false) AS ssl"
            ).fetchone()
        assert row
        print(
            f"{platform.system()} {platform.machine()}, Python {platform.python_version()}, git {shutil.which('git') or 'MISSING: https://git-scm.com/downloads'}"
        )
        print(
            f"ok: Postgres {row['postgres']}, {row['n']} decisions, {'encrypted' if row['ssl'] else 'local connection'}"
        )
    elif o.command == "serve":
        import uvicorn

        from .login import from_settings
        from .serve import make_site

        uvicorn.run(
            make_site(hub, o.host or ["127.0.0.1", "localhost"], from_settings()),
            host=o.bind,
            port=o.port,
            log_level="warning",
            proxy_headers=True,
        )
    elif o.command == "backup":
        backup(hub.dsn, Path(o.file))
        print(o.file)
    elif o.command == "screen-key":
        print(create(hub.dsn, f"{o.person} screen", o.person, "person"))
    elif o.command == "screens":
        import uvicorn

        from .web import make_app

        print(f"http://127.0.0.1:{o.port}")
        uvicorn.run(make_app(hub), host="127.0.0.1", port=o.port, log_level="warning")
    elif o.command == "verify":
        with transaction(hub.dsn) as db:
            event = broken_event(db)
        revision = hub.broken_revision()
        print(
            "every seal matches"
            if event is None and revision is None
            else f"broken: event {event}, revision {revision}"
        )
        return 0 if event is None and revision is None else 1
    elif o.command == "mcp":
        from .server import make_server

        agent = find(hub.dsn, os.environ.get("ADR_HUB_KEY", ""), "agent")
        if not agent:
            print("ADR_HUB_KEY is missing or unknown: create one with `adr-hub key <agent name>`", file=sys.stderr)
            return 2
        make_server(hub, Actor(agent.person, agent.agent, os.environ.get("ADR_HUB_MODEL"), persona=agent.persona)).run()
    return 0


def main() -> None:
    # A pipe on Windows uses an old alphabet, and one arrow or accent would stop the program.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        sys.exit(run())
    except (Refused, RuntimeError, ValueError) as error:
        sys.exit(f"adr-hub: {error}")
