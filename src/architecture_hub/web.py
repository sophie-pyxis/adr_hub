"""Screens for people. They show, and they change nothing: a decision is made in the conversation with the LLM."""

from __future__ import annotations

import hashlib
import html
import re
import secrets
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import Cookie, FastAPI, Form, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse

from . import brief, views
from .adrfile import parse
from .db import Actor, Db, transaction
from .hub import Refused, twin_state
from .keys import find
from .knowledge import due
from .login import CompanyLogin
from .texts import NAMES, page_text, question, written
from .welcome import ArchitectureHub

e = html.escape
TONGUE: ContextVar[str | None] = ContextVar("tongue", default=None)
STAY = timedelta(hours=8)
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
SCRIPT = "document.addEventListener('click',async v=>{const b=v.target.closest('[data-copy]');if(!b)return;await navigator.clipboard.writeText(b.dataset.copy);const w=b.textContent;b.textContent='✓';setTimeout(()=>b.textContent=w,1500)})"
PAGES = (
    ("/", "Overview"),
    ("/pulse", "Pulse"),
    ("/decisions", "Decisions"),
    ("/knowledge", "Knowledge"),
    ("/sources", "Sources"),
    ("/activity", "Activity"),
)


def t(text: str, **parts: object) -> str:
    """A fixed sentence in the language of the person who looks."""
    return page_text(text, TONGUE.get()).format(**parts) if parts else page_text(text, TONGUE.get())


def chip(text: str) -> str:
    return f'<span class="chip {COLOURS.get(text, "")}">{e(t(text))}</span>'


def say(sentence: str) -> str:
    """In place of a button that changes something: words for the LLM."""
    return f'<div class="say">{e(t("Say to your LLM:"))} <q>{e(sentence)}</q><button type="button" data-copy="{e(sentence)}">{e(t("Copy"))}</button></div>'


def figure(spec: dict[str, Any]) -> str:
    """A figure is never drawn larger than its own size, so a small graph keeps small letters."""
    drawn = views.render(spec, language=TONGUE.get())
    if size := re.search(r'viewBox="0 0 ([\d.]+)', drawn):
        drawn = drawn.replace("<svg ", f'<svg data-own="{size[1]}" ', 1)
        drawn = f'<div style="max-width:{float(size[1]):.0f}px">{drawn}</div>'
    return f'<div class="card fig" tabindex="0" role="region" aria-label="{e(str(spec["title"]))}">{drawn}</div>'


def when(moment: datetime | None) -> str:
    return (
        ""
        if not moment
        else f"{moment:%d/%m/%Y}"
        if written(TONGUE.get()) == "pt-BR"
        else f"{moment.day} {moment:%b %Y}"
    )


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
        return e(t("This decision is replaced by"))
    return e(
        t("A part of this decision is replaced by")
        if part in brief.UNNAMED
        else t("The part “{part}” is replaced by", part=part)
    )


def heads(*names: str) -> str:
    return "<tr>" + "".join(f"<th>{e(t(name))}" for name in names) + "</tr>"


def where_words(decision: dict[str, Any]) -> str:
    named = ", ".join(t(d) for d in decision["disciplines"]) or t("all disciplines")
    return f"{t(decision['scope_where'])}, {named}"


def in_tongue(row: dict[str, Any], field: str) -> str:
    """Knowledge is kept in two languages; the other one is better than nothing."""
    first, second = (f"{field}_pt", field) if written(TONGUE.get()) == "pt-BR" else (field, f"{field}_pt")
    return str(row.get(first) or row.get(second) or "")


def make_app(
    hub: ArchitectureHub, hosts: list[str] | None = None, secure: bool = False, login: CompanyLogin | None = None
) -> FastAPI:
    """`hosts` are the names that this address may be called by; `secure` keeps the cookie on HTTPS."""
    known_hosts = set(hosts or ["127.0.0.1", "localhost", "testserver"])
    app = FastAPI(title="Architecture hub", docs_url=None, redoc_url=None, openapi_url=None)
    Session = Annotated[str | None, Cookie(alias="ah_session")]

    def page(title: str, sub: str, body: str, here: str = "", status: int = 200) -> HTMLResponse:
        nav = "".join(
            f'<a href="{path}"{" aria-current=page" if path == here else ""}>{e(t(name))}</a>' for path, name in PAGES
        )
        nonce = secrets.token_urlsafe(12)
        text = (
            f'<!doctype html><html lang="{written(TONGUE.get())}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{e(title)}</title><style>{CSS}</style></head>'
            f"<body><header><b>{e(t('Architecture hub'))}</b><nav>{nav if here != 'login' else ''}</nav></header><main><h1>{e(title)}</h1><p class=sub>{e(sub)}</p>{body}</main>"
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

    def person_of(cookie: str | None) -> str | None:
        if not cookie:
            return None
        with transaction(hub.dsn) as db:
            row = db.execute(
                "SELECT person FROM session WHERE hash = %s AND until > now()",
                (hashlib.sha256(cookie.encode()).hexdigest(),),
            ).fetchone()
        return str(row["person"]) if row else None

    @app.middleware("http")
    async def only_people(request: Request, call_next: Any) -> Response:
        """No page without a person, and no other host name: a web page elsewhere must not reach this server."""
        host = request.headers.get("host", "").rsplit(":", 1)[0]
        if host not in known_hosts:
            return Response("unknown host", 421)
        # With a company login the token counts at each request, and keys open nothing here.
        person = login.person(request.headers) if login else person_of(request.cookies.get("ah_session"))
        if login and not person:
            return Response("the login of the company is required", 401)
        if request.url.path != "/login" and not person:
            return RedirectResponse("/login", 303)
        profile = hub.profile(person) if person else None
        request.state.person = person
        if login and not profile and request.url.path != "/login":
            return RedirectResponse("/login", 303)
        TONGUE.set(
            profile["language"] if profile else request.headers.get("accept-language", "en").split(",")[0].split(";")[0]
        )
        answer: Response = await call_next(request)
        return answer

    @app.exception_handler(Refused)
    async def refused(_: Request, error: Refused) -> HTMLResponse:
        return page(t("Not found"), str(error), f'<p><a href="/decisions">{e(t("All decisions"))}</a></p>', status=404)

    @app.get("/login")
    def door() -> HTMLResponse:
        near = written(TONGUE.get())
        choices = "".join(
            f'<option value="{tag}"{" selected" if tag == near else ""}>{e(name)}</option>'
            for tag, name in NAMES.items()
        )
        if login:
            return page(
                t("Your language"),
                "",
                f'<form method="post" class="find"><select name="language" aria-label="{e(t("Your language"))}">{choices}</select><button>{e(t("Open"))}</button></form>',
                "login",
            )
        form = (
            f'<form method="post" class="find"><input type="password" name="key" aria-label="{e(t("Your key"))}" placeholder="{e(t("Your key"))}" autofocus required>'
            f'<select name="language" aria-label="{e(t("Your language"))}">{choices}</select><button>{e(t("Open"))}</button></form>'
        )
        return page(
            t("Who are you?"),
            t(
                "Paste your own key; `adr-hub screen-key` makes one. The key of an agent does not open these pages. Choose the language that you want to read."
            ),
            form,
            "login",
        )

    @app.post("/login")
    def enter(request: Request, key: Annotated[str, Form()] = "", language: Annotated[str, Form()] = "") -> Response:
        if login:
            if request.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
                return Response("this form was sent from another place", 403)
            hub.set_language(Actor(request.state.person), language or "en")
            return RedirectResponse("/", 303)
        person = find(hub.dsn, key.strip(), "person")
        if not person:
            return page(
                t("This key does not open the screens"),
                t("Use the key of a person."),
                f'<p><a href="/login">{e(t("Try again"))}</a></p>',
                "login",
                403,
            )
        # The language is the one thing that a person may set here: it changes only what they see.
        if language and language != (hub.profile(person.person) or {}).get("language"):
            hub.set_language(person, language)
        token = secrets.token_urlsafe(32)
        with transaction(hub.dsn) as db:
            db.execute("DELETE FROM session WHERE until < now()")
            db.execute(
                "INSERT INTO session VALUES (%s, %s, %s)",
                (hashlib.sha256(token.encode()).hexdigest(), person.person, datetime.now(UTC) + STAY),
            )
        answer = RedirectResponse("/", 303)
        answer.set_cookie(
            "ah_session", token, httponly=True, samesite="strict", secure=secure, max_age=int(STAY.total_seconds())
        )
        return answer

    @app.get("/")
    def overview() -> HTMLResponse:
        with transaction(hub.dsn) as db:
            body = figure(views.numbers(db, t)) + figure(views.by_scope(db, t))
        return page(
            t("Do our decisions still hold?"),
            t("What is in force, what waits for you, and where reality differs."),
            body + say(t("What does the architecture hub need from me today?")),
            "/",
        )

    @app.get("/pulse")
    def pulse() -> HTMLResponse:
        found = hub.pulse(Actor("screen"))
        cards = []
        for q in found["questions"]:
            memory = (
                f"<p>{e(t('Your memory:'))} {chip(q['memory'])} {e(q['memory_note'] or '')}</p>" if q["memory"] else ""
            )
            proof = f"<pre>{e(str(q['payload']['evidence']))}</pre>" if q["payload"].get("evidence") else ""
            lines = "".join(
                f"<li>{e(str(t))}</li>" for t in q["payload"].get("lines", q["payload"].get("files", []))[:20]
            )
            code = (
                f'<p><a href="/code/{e(q["id"])}">{e(t("Show the one-time code"))}</a></p>'
                if hub.needs_code(q["id"])
                else ""
            )
            cards.append(
                f'<div class="card"><b>{e(question(q["kind"], q["payload"]["facts"], TONGUE.get()))}</b>{memory}{proof}{f"<ul>{lines}</ul>" if lines else ""}{code}{say(t("Bring me question {id} of the architecture hub", id=q["id"]))}</div>'
            )
        left = found["open"] - len(found["questions"])
        body = "".join(cards) or f'<p class="empty">{e(t("Nothing needs you now."))}</p>'
        return page(
            t("{n} questions need a person", n=found["open"]),
            t("The most important first; {n} more come after these.", n=left)
            if left
            else t("The most important first."),
            body,
            "/pulse",
        )

    @app.get("/code/{question}")
    def code(question: str, ah_session: Session = None) -> HTMLResponse:
        if not hub.needs_code(question):
            raise Refused("this question needs no code")
        number = hub.code(person_of(ah_session) or "", question)
        return page(
            t("Tell this code to your LLM"),
            t("It works once, for this question and for you, during ten minutes."),
            f'<div class="card code">{number}</div>',
        )

    @app.get("/decisions")
    def decisions(q: str = "", status: str = "") -> HTMLResponse:
        with transaction(hub.dsn) as db:
            rows = brief.search(db, q, 200)
        rows = [r for r in rows if status in ("", r["status"])]
        lines = "".join(
            f'<tr><td><a href="/decisions/{r["id"]}">{e(r["title"])}</a></td><td>{e(r["source_name"])}:{e(r["number"] or "-")}</td><td>{chip(r["status"])}</td>'
            f"<td>{e(where_words(r))}</td><td>{when(r['born_at'])}</td></tr>"
            for r in rows
        )
        form = f'<form class="find"><input name="q" value="{e(q)}" placeholder="{e(t("Search in English or Portuguese"))}" aria-label="{e(t("Search"))}"><button>{e(t("Search"))}</button></form>'
        table = (
            f"<table>{heads('Decision', 'Where', 'Status', 'Counts in', 'First recorded')}{lines}</table>"
            if rows
            else f'<p class="empty">{e(t("No decision uses these words."))}</p>'
        )
        return page(t("Decisions"), t("{n} shown", n=len(rows)), form + table, "/decisions")

    @app.get("/decisions/{name}")
    def decision(name: str) -> HTMLResponse:
        with transaction(hub.dsn) as db:
            d = hub.decision(db, name)
            source = hub.source(db, d["source"])
            editions = db.execute(
                "SELECT * FROM edition WHERE decision = %s ORDER BY language = 'base' DESC, language", (d["id"],)
            ).fetchall()
            # The edition in the language of the person, when the repository has one.
            near = db.execute(
                "SELECT r.content FROM edition e JOIN revision r ON (r.decision, r.language, r.hash) = (e.decision, e.language, e.hub_revision) WHERE e.decision = %s "
                "ORDER BY starts_with(lower(e.language), %s) DESC, e.language = 'base' DESC LIMIT 1",
                (d["id"], (TONGUE.get() or "en").split("-")[0].lower()),
            ).fetchone()
            assert near
            adr = parse(near["content"])
            sections = "".join(f"<h2>{e(t(k.capitalize()))}</h2>{prose(v)}" for k, v in adr.sections.items())
            replaced = db.execute(
                "SELECT l.part, d.id, d.title FROM link l JOIN decision d ON d.id = l.origin_node WHERE l.target_node = %s AND l.relation = 'supersedes' AND l.valid_to IS NULL AND l.origin = ANY(%s)",
                (d["id"], list(brief.SHOWN)),
            ).fetchall()
            note = "".join(
                f'<div class="card">{_which(r["part"])} <a href="/decisions/{r["id"]}">{e(r["title"])}</a>.</div>'
                for r in replaced
            )
            drawing = figure(views.neighbourhood(db, d["id"], t, TONGUE.get()))
            links = _links(db, d["id"])
            history = db.execute(
                "SELECT * FROM event WHERE subject = %s ORDER BY id DESC LIMIT 20", (d["id"],)
            ).fetchall()
        twins = "".join(
            f"<tr><td>{e(x['path'])}</td><td>{e(x['language'])}</td><td>{chip(twin_state(x))}</td></tr>"
            for x in editions
        )
        events = "".join(
            f"<tr><td>{e(h['at'][:16].replace('T', ' '))}</td><td>{e(t(h['action']))}</td><td>{e(h['agent'] or h['person'])}</td></tr>"
            for h in history
        )
        side = f"<h2>{e(t('Twin'))}</h2><table>{twins}</table><h2>{e(t('Links'))}</h2>{links}<h2>{e(t('History'))}</h2><table>{events}</table>"
        sure = (
            "confirmed"
            if d["confirmed"]
            else "accepted at source, not confirmed"
            if d["status"] == "accepted"
            else "not confirmed"
        )
        scope = f"{where_words(d)} ({t(d['scope_origin'])})"
        top = f"<p>{chip(d['status'])} {chip(sure)} {chip(scope)}</p>{note}"
        ask = say(t("What would change if we replaced {name}?", name=f"{source['name']}:{d['number']}"))
        return page(
            adr.title or d["title"],
            f"{source['name']}:{d['number']} · {d['id']} · {t('first recorded')} {when(d['born_at'])}",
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
                t(r["relation"].replace("_", " "))
                if r["origin_node"] == node
                else t(f"{r['relation'].replace('_', ' ')} this, from")
            )
            out.append(
                f"<tr><td>{e(way)}{' (' + e(r['part']) + ')' if r['part'] else ''}</td><td>{name}</td><td>{chip(r['origin'])}</td></tr>"
            )
        return f"<table>{''.join(out)}</table>" if out else f'<p class="empty">{e(t("No links yet."))}</p>'

    @app.get("/knowledge")
    def knowledge(q: str = "") -> HTMLResponse:
        with transaction(hub.dsn) as db:
            rows = hub.learn(db, q, 30) if q else []
            one = db.execute(
                "SELECT count(*) FILTER (WHERE kind <> 'topic') AS n, count(*) FILTER (WHERE kind = 'rule of law') AS law, count(*) FILTER (WHERE review_by < current_date) AS late, "
                "min(review_by) AS next FROM knowledge WHERE state = 'current'"
            ).fetchone()
            topics = db.execute(
                "SELECT k.title, k.title_pt, count(l.origin) AS n FROM knowledge k JOIN knowledge_link l ON l.target = k.id AND l.relation = 'broader' WHERE k.kind = 'topic' AND k.state = 'current' AND k.key LIKE 'block/%' GROUP BY k.id, k.version, k.title, k.title_pt ORDER BY k.key"
            ).fetchall()
        assert one
        cards = []
        for r in rows:
            sources = "".join(
                f'<li>{chip(s["kind"])} <a href="{e(s["url"])}" rel="noopener noreferrer">{e(s["title"])}</a>{": " + e(s["supports"]) if s["supports"] else ""}</li>'
                for s in r["sources"]
            )
            late = (
                f"<p>{chip('look again before use')} {e(t('Its review was due on {day}.', day=r['review_by']))}</p>"
                if due(r)
                else ""
            )
            law = (
                f'<p class="sub">{e(t("Law as read on that day. This is not legal advice."))}</p>'
                if r["kind"] == "rule of law"
                else ""
            )
            cards.append(
                f'<div class="card"><b>{e(in_tongue(r, "title"))}</b> {chip(r["kind"])} {chip(t("checked {day}", day=r["checked_on"]))} {chip(t("review by {day}", day=r["review_by"]))}<p>{e(in_tongue(r, "says"))}</p>{late}{law}<ul>{sources}</ul></div>'
            )
        form = f'<form class="find"><input name="q" value="{e(q)}" placeholder="{e(t("Search in English or Portuguese"))}" aria-label="{e(t("Search"))}"><button>{e(t("Search"))}</button></form>'
        empty = (
            f'<p class="empty">{e(t("Nothing here yet. Load the common pack:"))} <code>adr-hub knowledge</code></p>'
            if not one["n"]
            else f'<p class="empty">{e(t("No item uses these words."))}</p>'
            if q
            else ""
        )
        listed = (
            ""
            if q
            else "<p>"
            + " ".join(
                f'<a class="chip" href="/knowledge?q={e(in_tongue(k, "title"))}">{e(in_tongue(k, "title"))} {k["n"]}</a>'
                for k in topics
            )
            + "</p>"
        )
        sub = t(
            "{n} items that inform and bind nobody. {law} rest on law, {late} are past their review, and the next review is on {next}.",
            n=one["n"],
            law=one["law"],
            late=one["late"],
            next=one["next"] or "-",
        )
        return page(t("Common knowledge"), sub, form + ("".join(cards) or empty) + listed, "/knowledge")

    @app.get("/sources")
    def sources() -> HTMLResponse:
        with transaction(hub.dsn) as db:
            rows = db.execute(
                "SELECT s.*, count(DISTINCT d.id) AS n, (SELECT max(at) FROM event WHERE subject = s.id AND action IN ('synced', 'repository connected')) AS seen "
                "FROM source s LEFT JOIN decision d ON d.source = s.id GROUP BY s.id ORDER BY s.name"
            ).fetchall()
        lines = "".join(
            f"<tr><td>{e(r['name'])}</td><td>{r['n']}</td><td>{e(r['area'] or '-')} / {e(r['project'] or '-')}</td><td>{e(', '.join(t(d) for d in r['disciplines']) or t('not said'))}</td>"
            f"<td>{e(t(r['mode']))}{' ' + e(t('private')) if r['private'] else ''}</td><td>{e((r['seen'] or '')[:16].replace('T', ' '))}</td><td><code>{e((r['synced'] or '')[:7])}</code></td></tr>"
            for r in rows
        )
        table = (
            f"<table>{heads('Repository', 'Decisions', 'Area / project', 'Disciplines', 'Writes', 'Last change seen', 'Commit')}{lines}</table>"
            if rows
            else f'<p class="empty">{e(t("Connect the first one:"))} <code>adr-hub connect &lt;folder&gt;</code></p>'
        )
        return page(t("Sources"), t("Repositories whose decisions have a twin here."), table, "/sources")

    @app.get("/activity")
    def activity() -> HTMLResponse:
        with transaction(hub.dsn) as db:
            rows = db.execute("SELECT * FROM event ORDER BY id DESC LIMIT 150").fetchall()
        lines = "".join(
            f"<tr><td>{r['id']}</td><td>{e(r['at'][:19].replace('T', ' '))}</td><td>{e(r['agent'] or '-')}</td><td>{e(r['person'])}</td><td>{e(t(r['action']))}</td><td>{e(r['subject'])}</td></tr>"
            for r in rows
        )
        return page(
            t("Activity"),
            t("Who did what, and for whom. This history only grows, and each line seals the ones before."),
            f"<table>{heads('#', 'UTC', 'Agent', 'For', 'What', 'About')}{lines}</table>",
            "/activity",
        )

    return app
