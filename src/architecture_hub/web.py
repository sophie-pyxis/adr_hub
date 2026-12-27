"""Screens for people. They show, and they change nothing: a decision is made in the conversation with the LLM."""

from __future__ import annotations

import html
import re
import secrets
from datetime import datetime
from typing import Annotated, Any

from fastapi import Cookie, FastAPI, Form, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse

from . import brief, views
from .adrfile import parse
from .db import Actor, Db, transaction
from .hub import Refused, twin_state
from .keys import find
from .knowledge import KnowledgeHub, due

e = html.escape
COLOURS = {
    "accepted": "ok",
    "proposed": "wait",
    "in step": "ok",
    "both changed": "bad",
    "file missing": "bad",
    "twin ahead": "wait",
    "file ahead": "wait",
}
CSS = """
:root{color-scheme:dark;--bg:#0f1419;--panel:#161c24;--line:#2c3644;--ink:#e6edf3;--ink2:#a9b7c6;--acc:#8fd3ff;--ok:#7ee2a8;--wait:#f5c451;--bad:#ff8f8f}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 Inter,system-ui,sans-serif}
header{position:sticky;top:0;z-index:2;display:flex;gap:6px 18px;flex-wrap:wrap;align-items:center;padding:12px 28px;background:#0f1419ee;border-bottom:1px solid var(--line)}
header b{font-size:16px;margin-right:12px}nav{display:flex;gap:4px;flex-wrap:wrap}nav a{padding:6px 12px;border-radius:9px;color:var(--ink2);text-decoration:none}
nav a:hover,nav a[aria-current]{background:var(--panel);color:var(--ink)}main{max-width:1240px;margin:0 auto;padding:28px}
h1{font-size:26px;line-height:1.25;margin:0 0 6px}h2{font-size:18px;margin:32px 0 10px}a{color:var(--acc)}.sub{color:var(--ink2);margin:0 0 20px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px 18px;margin:12px 0}.grid{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr);gap:22px}
@media(max-width:900px){.grid{grid-template-columns:1fr}main{padding:18px}}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--ink2);font-weight:600;font-size:13px}.chip{display:inline-block;padding:1px 10px;border-radius:99px;border:1px solid var(--line);font-size:13px;color:var(--ink2);white-space:nowrap}
.chip.ok{color:var(--ok);border-color:#2f6b4c}.chip.wait{color:var(--wait);border-color:#6b5a2a}.chip.bad{color:var(--bad);border-color:#7a3a3a}
.say{display:flex;gap:12px;align-items:center;margin-top:12px;padding:10px 12px;border:1px dashed var(--line);border-radius:10px;color:var(--ink2)}.say q{flex:1;color:var(--ink);quotes:none}
button,input{font:inherit;color:var(--ink);background:#1d2530;border:1px solid var(--line);border-radius:9px;padding:8px 14px;min-height:38px}button{cursor:pointer}
:focus-visible{outline:3px solid var(--acc);outline-offset:2px}pre{white-space:pre-wrap;margin:0;font:13px/1.55 ui-monospace,Menlo,monospace}.fig{overflow-x:auto}.fig figure{margin:0}.fig svg{display:block;max-width:none}
.code{font:700 44px ui-monospace,Menlo,monospace;letter-spacing:.18em}.empty{color:var(--ink2);padding:22px 0}form.find{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 14px}form.find input{flex:1 1 260px}
"""
SCRIPT = "document.addEventListener('click',async v=>{const b=v.target.closest('[data-copy]');if(!b)return;await navigator.clipboard.writeText(b.dataset.copy);b.textContent='Copied';setTimeout(()=>b.textContent='Copy',1500)})"
PAGES = (
    ("/", "Overview"),
    ("/pulse", "Pulse"),
    ("/decisions", "Decisions"),
    ("/knowledge", "Knowledge"),
    ("/sources", "Sources"),
    ("/activity", "Activity"),
)


def chip(text: str) -> str:
    return f'<span class="chip {COLOURS.get(text, "")}">{e(text)}</span>'


def say(sentence: str) -> str:
    """In place of a button that changes something: words for the LLM."""
    return f'<div class="say">Say to your LLM: <q>{e(sentence)}</q><button type="button" data-copy="{e(sentence)}">Copy</button></div>'


def figure(spec: dict[str, Any]) -> str:
    return f'<div class="card fig" tabindex="0" role="region" aria-label="{e(str(spec["title"]))}">{views.render(spec)}</div>'


def when(moment: datetime | None) -> str:
    return f"{moment:%-d %b %Y}" if moment else ""


def prose(text: str) -> str:
    """The text of a decision as text: marks of Markdown stay visible, and nothing is run."""
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        rows = block.split("\n")
        if all(r.lstrip().startswith(("- ", "* ")) for r in rows):
            out.append("<ul>" + "".join(f"<li>{e(r.lstrip()[2:])}</li>" for r in rows) + "</ul>")
        else:
            out.append(f"<p>{e(block)}</p>")
    return "".join(out)


def _which(part: str | None) -> str:
    if not part:
        return "This decision is"
    return "A part of this decision is" if part in ("a share of it", "?") else f"The part “{e(part)}” is"


def make_app(hub: KnowledgeHub) -> FastAPI:
    app = FastAPI(title="Architecture hub", docs_url=None, redoc_url=None, openapi_url=None)
    sessions: dict[str, Actor] = {}
    Session = Annotated[str | None, Cookie(alias="ah_session")]

    def page(title: str, sub: str, body: str, here: str = "", status: int = 200) -> HTMLResponse:
        nav = "".join(
            f'<a href="{path}"{" aria-current=page" if path == here else ""}>{name}</a>' for path, name in PAGES
        )
        nonce = secrets.token_urlsafe(12)
        text = (
            f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{e(title)}</title><style>{CSS}</style></head>'
            f"<body><header><b>Architecture hub</b><nav>{nav if here != 'login' else ''}</nav></header><main><h1>{e(title)}</h1><p class=sub>{e(sub)}</p>{body}</main>"
            f'<script nonce="{nonce}">{SCRIPT}</script></body></html>'
        )
        policy = f"default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-{nonce}'; img-src data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
        return HTMLResponse(
            text,
            status,
            {
                "Content-Security-Policy": policy,
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
            },
        )

    @app.middleware("http")
    async def only_people(request: Request, call_next: Any) -> Response:
        """No page without a person, and no other host name: a web page elsewhere must not reach this server."""
        host = request.headers.get("host", "").rsplit(":", 1)[0]
        if host not in ("127.0.0.1", "localhost", "testserver"):
            return Response("unknown host", 421)
        if request.url.path != "/login" and request.cookies.get("ah_session") not in sessions:
            return RedirectResponse("/login", 303)
        answer: Response = await call_next(request)
        return answer

    @app.exception_handler(Refused)
    async def refused(_: Request, error: Refused) -> HTMLResponse:
        return page("Not found", str(error), '<p><a href="/decisions">All decisions</a></p>', status=404)

    @app.get("/login")
    def login() -> HTMLResponse:
        form = '<form method="post" class="find"><input type="password" name="key" aria-label="Your key" placeholder="Your key" autofocus required><button>Open</button></form>'
        return page(
            "Who are you?",
            "Paste your own key. The command `adr-hub screen-key` makes one. The key of an agent does not open these pages.",
            form,
            "login",
        )

    @app.post("/login")
    def enter(key: Annotated[str, Form()]) -> Response:
        person = find(hub.dsn, key.strip(), "person")
        if not person:
            return page(
                "This key does not open the screens",
                "Use the key of a person.",
                '<p><a href="/login">Try again</a></p>',
                "login",
                403,
            )
        token = secrets.token_urlsafe(32)
        sessions[token] = person
        answer = RedirectResponse("/", 303)
        answer.set_cookie("ah_session", token, httponly=True, samesite="strict", max_age=8 * 3600)
        return answer

    @app.get("/")
    def overview() -> HTMLResponse:
        with transaction(hub.dsn) as db:
            body = figure(views.numbers(db)) + figure(views.by_scope(db))
        return page(
            "Do our decisions still hold?",
            "What is in force, what waits for you, and where reality differs.",
            body + say("What does the architecture hub need from me today?"),
            "/",
        )

    @app.get("/pulse")
    def pulse() -> HTMLResponse:
        found = hub.pulse(Actor("screen"))
        cards = []
        for q in found["questions"]:
            memory = f"<p>Your memory: {chip(q['memory'])} {e(q['memory_note'] or '')}</p>" if q["memory"] else ""
            proof = f"<pre>{e(str(q['payload']['evidence']))}</pre>" if q["payload"].get("evidence") else ""
            lines = "".join(
                f"<li>{e(str(t))}</li>" for t in q["payload"].get("lines", q["payload"].get("files", []))[:20]
            )
            code = f'<p><a href="/code/{e(q["id"])}">Show the one-time code</a></p>' if hub.needs_code(q["id"]) else ""
            cards.append(
                f'<div class="card"><b>{e(q["prompt"])}</b>{memory}{proof}{f"<ul>{lines}</ul>" if lines else ""}{code}{say(f"Bring me question {q['id']} of the architecture hub")}</div>'
            )
        left = found["open"] - len(found["questions"])
        body = "".join(cards) or '<p class="empty">Nothing needs you now.</p>'
        return page(
            f"{found['open']} questions need a person",
            f"The most important first{f'; {left} more come after these' if left else ''}.",
            body,
            "/pulse",
        )

    @app.get("/code/{question}")
    def code(question: str, ah_session: Session = None) -> HTMLResponse:
        if not hub.needs_code(question):
            raise Refused("this question needs no code")
        number = hub.code(sessions[ah_session or ""].person, question)
        return page(
            "Tell this code to your LLM",
            "It works once, for this question and for you, during ten minutes.",
            f'<div class="card code">{number}</div>',
        )

    @app.get("/decisions")
    def decisions(q: str = "", status: str = "") -> HTMLResponse:
        with transaction(hub.dsn) as db:
            rows = brief.search(db, q, 200)
        rows = [r for r in rows if status in ("", r["status"])]
        lines = "".join(
            f'<tr><td><a href="/decisions/{r["id"]}">{e(r["title"])}</a></td><td>{e(r["source_name"])}:{e(r["number"] or "-")}</td><td>{chip(r["status"])}</td>'
            f"<td>{e(r['scope_where'])}{', ' + e(', '.join(r['disciplines'])) if r['disciplines'] else ''}</td><td>{when(r['born_at'])}</td></tr>"
            for r in rows
        )
        form = f'<form class="find"><input name="q" value="{e(q)}" placeholder="Search in English or Portuguese" aria-label="Search"><button>Search</button></form>'
        table = (
            f"<table><tr><th>Decision<th>Where<th>Status<th>Counts in<th>First recorded</tr>{lines}</table>"
            if rows
            else '<p class="empty">No decision uses these words.</p>'
        )
        return page("Decisions", f"{len(rows)} shown", form + table, "/decisions")

    @app.get("/decisions/{name}")
    def decision(name: str) -> HTMLResponse:
        with transaction(hub.dsn) as db:
            d = hub.decision(db, name)
            source = hub.source(db, d["source"])
            editions = db.execute(
                "SELECT * FROM edition WHERE decision = %s ORDER BY language = 'base' DESC, language", (d["id"],)
            ).fetchall()
            text = hub._current_text(db, d["id"]).split("\n# ", 2)
            adr = parse("\n# ".join(text[:2]) if len(text) > 1 else text[0])
            sections = "".join(f"<h2>{e(k.capitalize())}</h2>{prose(v)}" for k, v in adr.sections.items())
            replaced = db.execute(
                "SELECT l.part, d.id, d.title FROM link l JOIN decision d ON d.id = l.origin_node WHERE l.target_node = %s AND l.relation = 'supersedes' AND l.valid_to IS NULL AND l.origin = ANY(%s)",
                (d["id"], list(brief.SHOWN)),
            ).fetchall()
            note = "".join(
                f'<div class="card">{_which(r["part"])} replaced by <a href="/decisions/{r["id"]}">{e(r["title"])}</a>.</div>'
                for r in replaced
            )
            drawing = figure(views.neighbourhood(db, d["id"]))
            links = _links(db, d["id"])
            history = db.execute(
                "SELECT * FROM event WHERE subject = %s ORDER BY id DESC LIMIT 20", (d["id"],)
            ).fetchall()
        twins = "".join(
            f"<tr><td>{e(x['path'])}</td><td>{e(x['language'])}</td><td>{chip(twin_state(x))}</td></tr>"
            for x in editions
        )
        events = "".join(
            f"<tr><td>{e(h['at'][:16].replace('T', ' '))}</td><td>{e(h['action'])}</td><td>{e(h['agent'] or h['person'])}</td></tr>"
            for h in history
        )
        side = f"<h2>Twin</h2><table>{twins}</table><h2>Links</h2>{links}<h2>History</h2><table>{events}</table>"
        sure = (
            "confirmed"
            if d["confirmed"]
            else "accepted at source, not confirmed"
            if d["status"] == "accepted"
            else "not confirmed"
        )
        scope = f"{d['scope_where']}{', ' + ', '.join(d['disciplines']) if d['disciplines'] else ', all disciplines'} ({d['scope_origin']})"
        top = f"<p>{chip(d['status'])} {chip(sure)} {chip(scope)}</p>{note}"
        ask = say(f"What would change if we replaced {source['name']}:{d['number']}?")
        return page(
            d["title"],
            f"{source['name']}:{d['number']} · {d['id']} · first recorded {when(d['born_at'])}",
            f'{top}{drawing}{ask}<div class="grid"><div>{sections}</div><div>{side}</div></div>',
        )

    def _links(db: Db, node: str) -> str:
        rows = db.execute(
            "SELECT * FROM link WHERE (origin_node = %s OR target_node = %s) AND valid_to IS NULL ORDER BY id",
            (node, node),
        ).fetchall()
        lines = brief.Lines(db)
        out = []
        for r in rows:
            other = r["target_node"] if r["origin_node"] == node else r["origin_node"]
            row = db.execute("SELECT title FROM decision WHERE id = %s", (other,)).fetchone()
            name = f'<a href="/decisions/{other}">{e(row["title"])}</a>' if row else e(lines.name(other))
            way = (
                r["relation"].replace("_", " ")
                if r["origin_node"] == node
                else f"{r['relation'].replace('_', ' ')} this, from"
            )
            out.append(
                f"<tr><td>{e(way)}{' (' + e(r['part']) + ')' if r['part'] else ''}</td><td>{name}</td><td>{chip(r['origin'])}</td></tr>"
            )
        return f"<table>{''.join(out)}</table>" if out else '<p class="empty">No links yet.</p>'

    @app.get("/knowledge")
    def knowledge(q: str = "") -> HTMLResponse:
        with transaction(hub.dsn) as db:
            rows = hub.learn(db, q, 30) if q else []
            one = db.execute(
                "SELECT count(*) FILTER (WHERE kind <> 'topic') AS n, count(*) FILTER (WHERE kind = 'rule of law') AS law, count(*) FILTER (WHERE review_by < current_date) AS late, "
                "min(review_by) AS next FROM knowledge WHERE state = 'current'"
            ).fetchone()
            topics = db.execute(
                "SELECT k.title, count(l.origin) AS n FROM knowledge k JOIN knowledge_link l ON l.target = k.id AND l.relation = 'broader' WHERE k.kind = 'topic' AND k.state = 'current' AND k.key LIKE 'block/%' GROUP BY k.id, k.version, k.title ORDER BY k.key"
            ).fetchall()
        assert one
        cards = []
        for r in rows:
            sources = "".join(
                f'<li>{chip(s["kind"])} <a href="{e(s["url"])}" rel="noopener noreferrer">{e(s["title"])}</a>{": " + e(s["supports"]) if s["supports"] else ""}</li>'
                for s in r["sources"]
            )
            late = f"<p>{chip('look again before use')} its review was due on {r['review_by']}</p>" if due(r) else ""
            law = (
                '<p class="sub">Law as read on that day. This is not legal advice.</p>'
                if r["kind"] == "rule of law"
                else ""
            )
            cards.append(
                f'<div class="card"><b>{e(r["title"])}</b> {chip(r["kind"])} {chip(f"checked {r['checked_on']}")} {chip(f"review by {r['review_by']}")}<p>{e(r["says"] or r["says_pt"])}</p>{late}{law}<ul>{sources}</ul></div>'
            )
        form = f'<form class="find"><input name="q" value="{e(q)}" placeholder="Search in English or Portuguese" aria-label="Search"><button>Search</button></form>'
        empty = (
            '<p class="empty">Nothing here yet. Load the common pack: <code>adr-hub knowledge</code></p>'
            if not one["n"]
            else '<p class="empty">No item uses these words.</p>'
            if q
            else ""
        )
        listed = (
            ""
            if q
            else "<p>"
            + " ".join(
                f'<a class="chip" href="/knowledge?q={e(t["title"])}">{e(t["title"])} {t["n"]}</a>' for t in topics
            )
            + "</p>"
        )
        sub = f"{one['n']} items that inform and bind nobody. {one['law']} rest on law, {one['late']} are past their review, and the next review is on {one['next'] or '-'}."
        return page("Common knowledge", sub, form + ("".join(cards) or empty) + listed, "/knowledge")

    @app.get("/sources")
    def sources() -> HTMLResponse:
        with transaction(hub.dsn) as db:
            rows = db.execute(
                "SELECT s.*, count(DISTINCT d.id) AS n, (SELECT max(at) FROM event WHERE subject = s.id AND action IN ('synced', 'repository connected')) AS seen "
                "FROM source s LEFT JOIN decision d ON d.source = s.id GROUP BY s.id ORDER BY s.name"
            ).fetchall()
        lines = "".join(
            f"<tr><td>{e(r['name'])}</td><td>{r['n']}</td><td>{e(r['area'] or '-')} / {e(r['project'] or '-')}</td><td>{e(', '.join(r['disciplines']) or 'not said')}</td>"
            f"<td>{e(r['mode'])}{' private' if r['private'] else ''}</td><td>{e((r['seen'] or '')[:16].replace('T', ' '))}</td><td><code>{e((r['synced'] or '')[:7])}</code></td></tr>"
            for r in rows
        )
        table = (
            f"<table><tr><th>Repository<th>Decisions<th>Area / project<th>Disciplines<th>Writes<th>Last change seen<th>Commit</tr>{lines}</table>"
            if rows
            else '<p class="empty">Connect the first one: <code>adr-hub connect &lt;folder&gt;</code></p>'
        )
        return page("Sources", "Repositories whose decisions have a twin here.", table, "/sources")

    @app.get("/activity")
    def activity() -> HTMLResponse:
        with transaction(hub.dsn) as db:
            rows = db.execute("SELECT * FROM event ORDER BY id DESC LIMIT 150").fetchall()
        lines = "".join(
            f"<tr><td>{r['id']}</td><td>{e(r['at'][:19].replace('T', ' '))}</td><td>{e(r['agent'] or '-')}</td><td>{e(r['person'])}</td><td>{e(r['action'])}</td><td>{e(r['subject'])}</td></tr>"
            for r in rows
        )
        return page(
            "Activity",
            "Who did what, and for whom. This history only grows, and each line seals the ones before.",
            f"<table><tr><th>#<th>UTC<th>Agent<th>For<th>What<th>About</tr>{lines}</table>",
            "/activity",
        )

    return app
