"""Commands for the person: prepare, connect, see, answer. Agents use MCP."""

from __future__ import annotations

import argparse
import difflib
import getpass
import json
import os
import sys
from pathlib import Path

from .db import Actor, LocalServer, broken_event, transaction
from .hub import Refused
from .keys import create, find
from .knowledge import KnowledgeHub
from .personas import PERSONAS
from .report import markdown, sarif
from .scans import pipeline
from .scope import DISCIPLINES


def _dsn() -> str:
    if named := os.environ.get("ADR_HUB_DSN"):
        return named
    server = LocalServer()
    server.start()
    return server.dsn


def _parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(
        prog="adr-hub", description="Architecture decisions as digital twins of the files in your repositories."
    )
    top.add_argument("--person", default=os.environ.get("ADR_HUB_PERSON") or getpass.getuser())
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
    sub.add_parser("verify", help="check the seals of the history")
    sub.add_parser("mcp", help="serve MCP on standard input and output; needs ADR_HUB_KEY")
    sub.add_parser("stop", help="stop the local Postgres")
    return top


def _names(hub: KnowledgeHub, chosen: str) -> list[str]:
    with transaction(hub.dsn) as db:
        return [chosen] if chosen else [r["name"] for r in db.execute("SELECT name FROM source ORDER BY name")]


def run(arguments: list[str] | None = None) -> int:
    o = _parser().parse_args(arguments)
    if o.command == "stop":
        LocalServer().stop()
        return 0
    if o.command == "ci":
        found, excused = pipeline(Path(o.folder), Path(o.plan).read_text(encoding="utf-8") if o.plan else None, o.since)
        print(markdown(Path(o.folder).resolve().name, found, [f"{excused} excused"]))
        if o.sarif:
            Path(o.sarif).write_text(sarif(found), encoding="utf-8")
        return 1 if found else 0
    hub = KnowledgeHub(_dsn())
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
        if o.hook:
            text = f"Architecture hub. Compare these questions with the memory you can reach, then show the person only what is left.\n{text}"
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
    try:
        sys.exit(run())
    except (Refused, RuntimeError, ValueError) as error:
        sys.exit(f"adr-hub: {error}")
