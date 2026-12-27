"""diagram_kinds.py - specialised diagram types for this engine, tuned for Claude surfaces.

type        spec keys                                                        typical use
er          entities[id,label,kind,col,row,fields[name,type,pk,fk]], rels[from,to,card "1:n",label]   ER / data models
sequence    participants[id,label,kind], messages[from,to,label,kind sync|async|return], frames[label,first,last]  process interactions
timeline    lanes[id,label], items[lane,label,start,end,kind,milestone], start, end, today                  roadmaps / Gantt
matrix      rows[], cols[], cells{"row|col": value}, values{value: kind}                                     RACI / ownership / CRUD / capability x app
tree        nodes[id,label,sub,kind,parent]                                                                   org charts / teams / decomposition

Every renderer returns one SVG using the engine's classes (n = node, e = edge, gf = group, tg/lb/sb = texts) so the
interactive page works on it; width W lets the same picture fit an HTML page (natural) or a Claude Doc (760).
"""
from __future__ import annotations

import datetime as dt
import re

from . import diagram as D

F = lambda v: f"{v:.1f}".rstrip("0").rstrip(".")


_LANG = [None]


def _kc(kind):
    _, fill, stroke, _ = D.KINDS.get(kind or "process", D.KINDS["process"])
    return D.kind_label(kind or "process", _LANG[0]), fill, stroke


def _open(W, H, title, sub):
    o = [f'<svg viewBox="0 0 {F(W)} {F(H)}" role="img" aria-label="{D._esc(title)}" font-size="13" '
         f'style="max-width:100%;height:auto;font-family:Inter,ui-sans-serif,system-ui,sans-serif">',
         '<defs>' + D._marker("ah-k", D.EDGE) + D._marker("ah-o", D.EDGE, open_=True) + '</defs>',
         f'<text class="ti" x="24" y="26" font-size="16" font-weight="650" fill="{D.INK}">{D._esc(title)}</text>']
    if sub:
        o.append(f'<text class="st" x="24" y="45" font-size="12.5" fill="{D.INK2}">{D._esc(sub)}</text>')
    return o


def _notes(o, notes, y, x=24):
    for nt in notes or []:
        o.append(f'<text x="{F(x)}" y="{F(y)}" font-size="12" fill="{D.MUTED}">{D._esc(nt)}</text>')
        y += 17
    return y


def _legend(o, items, y, x=24):
    for lab, col in items:
        o.append(f'<rect x="{F(x)}" y="{F(y - 10)}" width="12" height="12" rx="3" fill="{D._mix(col)}" stroke="{col}"/>'
                 f'<text x="{F(x + 17)}" y="{F(y)}" font-size="12" fill="{D.INK2}">{D._esc(lab)}</text>')
        x += 17 + D._tw(lab, 12) + 16


# ------------------------------------------------------------------ ER / data model
def _card_end(x, y, dirx, kind, col):
    """crow's foot end at (x,y) on a box side; dirx = +1 when the line leaves to the right."""
    o, a = [], 12 * dirx
    if kind.endswith("n"):
        o.append(f'<path d="M{F(x + a)} {F(y)}L{F(x)} {F(y - 7)}M{F(x + a)} {F(y)}L{F(x)} {F(y + 7)}" stroke="{col}" stroke-width="1.4" fill="none"/>')
    else:
        o.append(f'<path d="M{F(x + 7 * dirx)} {F(y - 7)}V{F(y + 7)}" stroke="{col}" stroke-width="1.4"/>')
    if kind.startswith("0"):
        o.append(f'<circle cx="{F(x + 19 * dirx)}" cy="{F(y)}" r="4" fill="{D.BG}" stroke="{col}" stroke-width="1.3"/>')
    else:
        o.append(f'<path d="M{F(x + 17 * dirx)} {F(y - 7)}V{F(y + 7)}" stroke="{col}" stroke-width="1.4"/>')
    return "".join(o)


def er(spec, W=None):
    ents, rels = spec["entities"], spec.get("rels", [])
    pos = {e["id"]: (e.get("col", i % 3), e.get("row", i // 3)) for i, e in enumerate(ents)}
    ncols = max(p[0] for p in pos.values()) + 1
    gapx = 96
    cw = 236 if W is None else max(150, (W - 48 - (ncols - 1) * 64) / ncols)
    if W is not None:
        gapx = (W - 48 - ncols * cw) / max(1, ncols - 1)
    hdr, rh = 30, 19
    h = {e["id"]: hdr + rh * max(1, len(e.get("fields", []))) + 10 for e in ents}
    rows = sorted({p[1] for p in pos.values()})
    rmax = {r: max(h[e["id"]] for e in ents if pos[e["id"]][1] == r) for r in rows}
    y, ytop = 74 if spec.get("subtitle") else 58, {}
    for r in rows:
        ytop[r], y = y, y + rmax[r] + 56
    Wn = W or 48 + ncols * cw + (ncols - 1) * gapx
    rect = {e["id"]: (24 + pos[e["id"]][0] * (cw + gapx), ytop[pos[e["id"]][1]], cw, h[e["id"]]) for e in ents}
    H = y + 40 + 18 * len(spec.get("notes", []))
    o = _open(Wn, H, spec.get("title", ""), spec.get("subtitle", ""))
    for r in rels:
        if r["from"] not in rect or r["to"] not in rect:
            continue
        a, b = rect[r["from"]], rect[r["to"]]
        ca, cb = (r.get("card", "1:n").split(":") + ["n"])[:2]
        if b[0] > a[0] + a[2]:
            x1, x2, d1, d2 = a[0] + a[2], b[0], 1, -1
        elif b[0] + b[2] < a[0]:
            x1, x2, d1, d2 = a[0], b[0] + b[2], -1, 1
        else:
            x1, x2, d1, d2 = a[0] + a[2], b[0] + b[2], 1, 1
        y1, y2 = a[1] + hdr / 2, b[1] + hdr / 2
        k = max(40, abs(x2 - x1) / 2)
        c1, c2 = x1 + d1 * k, x2 + d2 * k
        o.append(f'<g class="e nd" data-from="{D._esc(r["from"])}" data-to="{D._esc(r["to"])}"><path d="M{F(x1)} {F(y1)}C{F(c1)} {F(y1)} {F(c2)} {F(y2)} {F(x2)} {F(y2)}" '
                 f'fill="none" stroke="{D.EDGE}" stroke-width="1.4"/>{_card_end(x1, y1, d1, ca, D.EDGE)}{_card_end(x2, y2, d2, cb, D.EDGE)}')
        if r.get("label"):
            # the label sits on the curve itself (Bezier midpoint), on a plate; a straight run too short for it puts it above the boxes
            mx, my = (x1 + 3 * c1 + 3 * c2 + x2) / 8, (y1 + y2) / 2 + 4
            w = D._tw(r["label"], 12) + 10
            if abs(y2 - y1) < 2 and w > abs(x2 - x1) - 12:
                mx, my = (x1 + x2) / 2, min(a[1], b[1]) - 6
            o.append(f'<rect x="{F(mx - w / 2)}" y="{F(my - 10)}" width="{F(w)}" height="14" rx="4" fill="{D.BG}"/>'
                     f'<text class="el" x="{F(mx)}" y="{F(my)}" text-anchor="middle" font-size="12" fill="{D.INK2}">{D._esc(r["label"])}</text>')
        o.append('</g>')
    for e in ents:
        x, yy, w, hh = rect[e["id"]]
        lab, fill, stroke = _kc(e.get("kind", "entity"))
        o.append(f'<g class="n k-{e.get("kind", "entity")}" data-id="{D._esc(e["id"])}" data-col="{pos[e["id"]][0]}" tabindex="0">'
                 f'<rect x="{F(x)}" y="{F(yy)}" width="{F(w)}" height="{F(hh)}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.3"/>'
                 f'<path d="M{F(x)} {F(yy + hdr)}V{F(yy + 8)}Q{F(x)} {F(yy)} {F(x + 8)} {F(yy)}H{F(x + w - 8)}Q{F(x + w)} {F(yy)} {F(x + w)} {F(yy + 8)}V{F(yy + hdr)}Z" fill="{stroke}"/>'
                 f'<text class="lb" x="{F(x + 10)}" y="{F(yy + 20)}" font-weight="700" fill="{D.BG}">{D._esc(e.get("label", e["id"]))}</text>')
        if e.get("tech"):
            o.append(f'<text class="tg" x="{F(x + w - 8)}" y="{F(yy + 20)}" text-anchor="end" font-size="12" fill="{D.BG}">{D._esc(e["tech"])}</text>')
        fy = yy + hdr + 15
        for i, fd in enumerate(e.get("fields", [])):
            if i % 2:
                o.append(f'<rect x="{F(x + 1)}" y="{F(fy - 13)}" width="{F(w - 2)}" height="{rh}" fill="#ffffff" fill-opacity="0.03"/>')
            badge = "PK" if fd.get("pk") else ("FK" if fd.get("fk") else "")
            if badge:
                bc = "#FACC15" if badge == "PK" else "#38BDF8"
                o.append(f'<text class="sb" x="{F(x + 10)}" y="{F(fy)}" font-size="12" font-weight="700" fill="{bc}">{badge}</text>')
            pk_attr = ' font-weight="600"' if fd.get("pk") else ""
            o.append(f'<text class="sb" x="{F(x + 32)}" y="{F(fy)}" font-size="12" fill="{D.INK}"{pk_attr}>{D._esc(fd["name"])}</text>')
            if fd.get("type"):
                o.append(f'<text class="sb" x="{F(x + w - 10)}" y="{F(fy)}" text-anchor="end" font-size="12" fill="{D.SUBTLE}">{D._esc(fd["type"])}</text>')
            fy += rh
        o.append('</g>')
    _legend(o, [(_kc(k)[0], _kc(k)[2]) for k in dict.fromkeys(e.get("kind", "entity") for e in ents)] + [(("pé de galinha = muitos, barra = um, círculo = opcional" if _LANG[0] == "pt" else "crow's foot = many, bar = one, circle = optional"), D.EDGE)], y + 2)
    _notes(o, spec.get("notes"), y + 22)
    o.append('</svg>')
    return "".join(o)


# ------------------------------------------------------------------ sequence
def sequence(spec, W=None):
    ps, ms = spec["participants"], spec["messages"]
    n = len(ps)
    colw = 190 if W is None else (W - 48) / n
    Wn = W or 48 + n * colw
    x = {p["id"]: 24 + colw * (i + 0.5) for i, p in enumerate(ps)}
    top = 70 if spec.get("subtitle") else 56
    bw, bh, rowh = min(colw - 20, 170), 46, 40
    y0 = top + bh + 26
    yend = y0 + rowh * len(ms) + 10
    H = yend + bh + 40 + 18 * len(spec.get("notes", []))
    o = _open(Wn, H, spec.get("title", ""), spec.get("subtitle", ""))
    flabels = []
    for fr in spec.get("frames", []):
        ya, yb = y0 + rowh * fr["first"] - 26, y0 + rowh * fr["last"] + 12
        o.append(f'<g class="gf"><rect x="14" y="{F(ya)}" width="{F(Wn - 28)}" height="{F(yb - ya)}" rx="8" fill="none" stroke="{D.FRAME}" stroke-dasharray="5 4"/></g>')
        t = fr["label"].upper()
        flabels.append(D._ko(24, ya + 15, t, 12, "start", 700, pad=5, op=1)
                       + f'<text class="gl" x="24" y="{F(ya + 15)}" font-size="12" font-weight="700" fill="{D.INK2}">{D._esc(t)}</text>')
    for p in ps:
        lab, fill, stroke = _kc(p.get("kind", "person"))
        cx = x[p["id"]]
        o.append(f'<line x1="{F(cx)}" y1="{F(top + bh)}" x2="{F(cx)}" y2="{F(yend)}" stroke="{D.FRAME}" stroke-width="1.5" stroke-dasharray="4 5"/>')
        for yy in (top, yend):
            o.append(f'<g class="n k-{p.get("kind", "person")}" data-id="{D._esc(p["id"])}" data-col="0" tabindex="0">'
                     f'<rect x="{F(cx - bw / 2)}" y="{F(yy)}" width="{F(bw)}" height="{bh}" rx="9" fill="{fill}" stroke="{stroke}" stroke-width="1.3"/>'
                     f'<text class="tg" x="{F(cx)}" y="{F(yy + 16)}" text-anchor="middle" font-size="12" fill="{D._legible(stroke, fill)}">{D._esc(D._fit(lab.upper(), bw - 16, 12))}</text>'
                     f'<text class="lb" x="{F(cx)}" y="{F(yy + 33)}" text-anchor="middle" font-weight="600" fill="{D.INK}">{D._esc(D._fit(p.get("label", p["id"]), bw - 16, 13, 600))}</text>'
                     + (D._icon(D.auto_icon(p, spec), cx - bw / 2 + 6, yy + 5, 16, stroke, f"s-{re.sub(r'[^A-Za-z0-9]', '', str(p['id']))}-{int(yy)}") if bw >= 150 and D.auto_icon(p, spec) else "")
                     + '</g>')
    o.extend(flabels)
    for i, m in enumerate(ms):
        yy = y0 + rowh * i
        a, b = x[m["from"]], x[m["to"]]
        k = m.get("kind", "sync")
        dash = ' stroke-dasharray="6 4"' if k == "return" else ""
        mk = "ah-o" if k in ("async", "return") else "ah-k"
        col = D.EDGES["control"][2] if k == "return" else D.EDGE
        if a == b:
            d = f"M{F(a)} {F(yy)}h46v16h-42"
            lx, anc = a + 52, "start"
        else:
            d = f"M{F(a)} {F(yy)}L{F(b - 6 if b > a else b + 6)} {F(yy)}"
            lx, anc = (a + b) / 2, "middle"
        t = f'{i + 1}. {m.get("label", "")}'
        o.append(f'<g class="e e-{"control" if k == "return" else "data"}" data-from="{D._esc(m["from"])}" data-to="{D._esc(m["to"])}">'
                 f'<path d="{d}" fill="none" stroke="{col}" stroke-width="1.5"{dash} marker-end="url(#{mk})"/>'
                 + D._ko(lx, yy - 7, t, 11.5, anc, pad=4, op=1)
                 + f'<text class="el" x="{F(lx)}" y="{F(yy - 7)}" text-anchor="{anc}" font-size="12" fill="{D.INK}">{D._esc(t)}</text></g>')
        if m.get("note"):
            nw = D._tw(m["note"], 12) + 10
            o.append(f'<rect x="{F(max(a, b) + 5)}" y="{F(yy + 4)}" width="{F(nw)}" height="14" rx="4" fill="{D.BG}" fill-opacity="1"/>'
                     f'<text class="sb" x="{F(max(a, b) + 10)}" y="{F(yy + 14)}" font-size="12" fill="{D.INK2}">{D._esc(m["note"])}</text>')
    _legend(o, [(_kc(k)[0], _kc(k)[2]) for k in dict.fromkeys(p.get("kind", "person") for p in ps)], yend + bh + 24)
    _notes(o, spec.get("notes"), yend + bh + 44)
    o.append('</svg>')
    return "".join(o)


# ------------------------------------------------------------------ timeline / roadmap
def _d(s):
    return dt.date.fromisoformat(str(s)[:10])


def timeline(spec, W=None):
    lanes, items = spec["lanes"], spec["items"]
    t0 = _d(spec.get("start") or min(i["start"] for i in items))
    t1 = _d(spec.get("end") or max(i.get("end", i["start"]) for i in items))
    Wn = W or 1240
    gx, x1 = 150 if W is None else 118, Wn - 24
    span = max(1, (t1 - t0).days)
    X = lambda d: gx + (x1 - gx) * ((_d(d) - t0).days / span)
    top = 74 if spec.get("subtitle") else 60
    # greedy levels per lane so labels never collide
    lvl, lane_lv = {}, {}
    for i, it in enumerate(items):
        xa = X(it["start"])
        ms = it.get("milestone") or not it.get("end")
        tw = D._tw(it["label"], 12, 600) + 22
        if ms:
            right = xa + 13 + tw > Wn - 24
            ext = (xa - 13 - tw, xa + 10) if right else (xa - 10, xa + 13 + tw)
        else:
            xb = X(it["end"])
            inside = tw + 8 <= xb - xa
            ext = (xa, xb if inside else xb + 8 + tw)
        used = lane_lv.setdefault(it["lane"], [])
        k = 0
        while any(not (ext[1] + 6 < a or ext[0] > b + 6) for (a, b, kk) in used if kk == k):
            k += 1
        used.append((ext[0], ext[1], k))
        lvl[i] = (k, ext)
    lh = {ln["id"]: 50 + 30 * (max([k for (_, _, k) in lane_lv.get(ln["id"], [(0, 0, 0)])]) ) for ln in lanes}
    ly, acc = {}, top + 30
    for ln in lanes:
        ly[ln["id"]], acc = acc, acc + lh[ln["id"]] + 4
    H = acc + 46 + 18 * len(spec.get("notes", []))
    o = _open(Wn, H, spec.get("title", ""), spec.get("subtitle", ""))
    m = dt.date(t0.year, t0.month, 1)
    while m <= t1:
        if m >= t0:
            xx = X(m.isoformat())
            o.append(f'<line x1="{F(xx)}" y1="{F(top + 20)}" x2="{F(xx)}" y2="{F(acc)}" stroke="{D.FRAME}"/>'
                     f'<text class="tg" x="{F(xx + 4)}" y="{F(top + 14)}" font-size="12" fill="{D.INK2}">{(["jan","fev","mar","abr","mai","jun","jul","ago","set","out","nov","dez"][m.month - 1] + m.strftime(" %Y")) if _LANG[0] == "pt" else m.strftime("%b %Y")}</text>')
        m = dt.date(m.year + (m.month == 12), m.month % 12 + 1, 1)
    for li, ln in enumerate(lanes):
        yy = ly[ln["id"]]
        o.append(f'<g class="gf" data-group="{D._esc(ln["id"])}"><rect x="12" y="{F(yy + 2)}" width="{F(Wn - 24)}" height="{F(lh[ln["id"]] - 2)}" rx="8" '
                 f'fill="#ffffff" fill-opacity="{0.035 if li % 2 == 0 else 0.015}"/><text class="gl" x="24" y="{F(yy + 29)}" font-size="12" '
                 f'font-weight="700" fill="{D.INK2}">{D._esc(ln["label"])}</text></g>')
    if spec.get("today"):
        xx = X(spec["today"])
        o.append(f'<line x1="{F(xx)}" y1="{F(top + 20)}" x2="{F(xx)}" y2="{F(acc)}" stroke="#4f9cf9" stroke-width="1.6" stroke-dasharray="5 4"/>'
                 f'<text class="tg" x="{F(xx + 4)}" y="{F(acc + 13)}" font-size="12" fill="#4f9cf9">{"hoje" if _LANG[0] == "pt" else "today"} {D._esc(spec["today"])}</text>')
    lane_bg = {ln["id"]: D._mix("#ffffff", D.BG, 0.035 if li % 2 == 0 else 0.015) for li, ln in enumerate(lanes)}
    for i, it in enumerate(items):
        k, ext = lvl[i]
        yy = ly[it["lane"]] + 30 * k
        pb = lane_bg[it["lane"]]
        lab, fill, stroke = _kc(it.get("kind", "env"))
        xa = X(it["start"])
        nid = it.get("id", f"i{i}")
        li = [ln["id"] for ln in lanes].index(it["lane"])
        if it.get("milestone") or not it.get("end"):
            cy = yy + 25
            right = ext[0] < xa - 11
            tx, anc = (xa - 13, "end") if right else (xa + 13, "start")
            o.append(f'<g class="n k-{it.get("kind", "decision")}" data-id="{D._esc(nid)}" data-col="{li}" tabindex="0">'
                     f'<path d="M{F(xa)} {F(cy - 9)}L{F(xa + 9)} {F(cy)}L{F(xa)} {F(cy + 9)}L{F(xa - 9)} {F(cy)}Z" fill="{stroke}"/>'
                     + D._ko(tx, cy - 2, it["label"], 11.5, anc, 600, pb, op=1) + D._ko(tx, cy + 12, it["start"], 10.5, anc, 400, pb, op=1)
                     + f'<text class="lb" x="{F(tx)}" y="{F(cy - 2)}" text-anchor="{anc}" font-size="12" font-weight="600" fill="{D.INK}">{D._esc(it["label"])}</text>'
                     f'<text class="sb" x="{F(tx)}" y="{F(cy + 12)}" text-anchor="{anc}" font-size="12" fill="{D.INK2}">{D._esc(it["start"])}</text></g>')
        else:
            xb = X(it["end"])
            inside = D._tw(it["label"], 12, 600) + 18 <= xb - xa
            lx2 = xa + 8 if inside else xb + 8
            o.append(f'<g class="n k-{it.get("kind", "env")}" data-id="{D._esc(nid)}" data-col="{li}" tabindex="0">'
                     f'<rect x="{F(xa)}" y="{F(yy + 12)}" width="{F(max(6, xb - xa))}" height="26" rx="7" fill="{fill}" stroke="{stroke}" stroke-width="1.3"/>'
                     + ("" if inside else D._ko(lx2, yy + 29, it["label"], 11.5, "start", 600, pb, op=1))
                     + f'<text class="lb" x="{F(lx2)}" y="{F(yy + 29)}" font-size="12" font-weight="600" fill="{D.INK}">{D._esc(it["label"])}</text></g>')
    _legend(o, [(_kc(k)[0], _kc(k)[2]) for k in dict.fromkeys(i.get("kind", "env") for i in items)], acc + 34)
    _notes(o, spec.get("notes"), acc + 54)
    o.append('</svg>')
    return "".join(o)


# ------------------------------------------------------------------ matrix (RACI / ownership / CRUD)
RACI = {"R": "env", "A": "decision", "C": "app", "I": "external", "Owner": "decision", "Builds": "env", "Reviews": "app",
        "Approves": "gold", "Validates": "consumer", "Helps": "platform", "Escalation": "risk", "Copied": "external",
        "A and R": "gold", "owns and does": "gold", "owns": "decision", "does": "env", "consulted": "app", "informed": "external"}
# A people view says its roles in words: owns = answers for the result, does = does the work. Bare letters read as a
# rendering fault, so a true RACI matrix gets them spelled out in the legend; a CRUD matrix also uses C and R and keeps its letters.
RACI_WORDS = {"A and R": "A and R: answers for it and does it", "A": "A answers for it", "R": "R does it", "C": "C is consulted", "I": "I is informed"}
ROLE_ORDER = ["owns and does", "owns", "does", "consulted", "informed"]
RACI_ORDER = ["A and R", "A", "R", "C", "I"]


def matrix(spec, W=None):
    rows, cols, cells = spec["rows"], spec["cols"], spec.get("cells", {})
    vals = {**RACI, **spec.get("values", {})}
    rl = lambda r: r if isinstance(r, str) else r["label"]
    rid = lambda r: r if isinstance(r, str) else r["id"]
    W = W or spec.get("width")
    lw = spec.get("labelWidth", 260 if W is None else 230)
    # Every pill and every heading must fit in its column.
    word = max([D._tw(str(v), 12, 600) + 30 for v in cells.values() if v] + [D._tw(str(rl(c)), 12, 700) + 14 for c in cols] + [64])
    lw = max(lw, min(max(D._tw(str(rl(r)), 12, 600) for r in rows) + 24, 420))
    cwid = max(118, word) if W is None else max(word, (W - 24 - lw - 24) / len(cols))
    Wn = max(W or 0, 24 + lw + cwid * len(cols) + 24)
    top = 74 if spec.get("subtitle") else 60
    hh, rh = 40, 34
    # the legend first: its words, their order, and how many lines it needs at this width
    present = list(dict.fromkeys((v, vals.get(v, "process")) for r in rows for c in cols for v in [cells.get(f"{rid(r)}|{rid(c)}")] if v))
    vs = {v for v, _ in present}
    raci = vs <= set(RACI_ORDER) and bool(vs & {"A", "I", "A and R"})
    words = {**(RACI_WORDS if raci else {}), **spec.get("legend", {})}
    rank = {v: i for i, v in enumerate(ROLE_ORDER + (RACI_ORDER if raci else []))}
    seen = sorted(present, key=lambda vk: rank.get(vk[0], len(rank)))
    leg, x = [[]], 24
    for v, k in seen:
        w = 17 + D._tw(words.get(v, v), 12) + 16
        if leg[-1] and x + w > Wn - 12:
            leg.append([])
            x = 24
        leg[-1].append((words.get(v, v), _kc(k)[2]))
        x += w
    H = top + hh + rh * len(rows) + 46 + 20 * (len(leg) - 1) + 18 * len(spec.get("notes", []))
    o = _open(Wn, H, spec.get("title", ""), spec.get("subtitle", ""))
    for j, c in enumerate(cols):
        cx = 24 + lw + cwid * (j + 0.5)
        o.append(f'<text class="lb" x="{F(cx)}" y="{F(top + 24)}" text-anchor="middle" font-size="12" font-weight="700" fill="{D.INK}">{D._esc(rl(c))}</text>')
    for i, r in enumerate(rows):
        yy = top + hh + rh * i
        o.append(f'<g class="n k-process" data-id="{D._esc(rid(r))}" data-col="{i}" tabindex="0"><rect x="14" y="{F(yy)}" width="{F(Wn - 28)}" height="{rh}" '
                 f'fill="#ffffff" fill-opacity="{0.035 if i % 2 == 0 else 0}"/><text class="lb" x="24" y="{F(yy + rh / 2 + 4)}" font-size="12" fill="{D.INK}">{D._esc(rl(r))}</text>')
        for j, c in enumerate(cols):
            v = cells.get(f"{rid(r)}|{rid(c)}")
            if not v:
                continue
            k = vals.get(v, "process")
            lab, fill, stroke = _kc(k)
            w = min(cwid - 12, D._tw(v, 12) + 18)
            cx = 24 + lw + cwid * (j + 0.5)
            o.append(f'<rect x="{F(cx - w / 2)}" y="{F(yy + 7)}" width="{F(w)}" height="{rh - 14}" rx="10" fill="{fill}" stroke="{stroke}"/>'
                     f'<text class="sb" x="{F(cx)}" y="{F(yy + rh / 2 + 4)}" text-anchor="middle" font-size="12" font-weight="600" fill="{D.INK}">{D._esc(v)}</text>')
        o.append('</g>')
    yy = top + hh + rh * len(rows) + 28
    for line in leg:
        _legend(o, line, yy)
        yy += 20
    _notes(o, spec.get("notes"), yy)
    o.append('</svg>')
    return "".join(o)


# ------------------------------------------------------------------ tree (org chart / teams / decomposition)
def _tree_rows(spec, nodes, root, per=6, bw=170, gap=18):
    """A one-level tree whose children would not fit one row: children wrap into rows of `per` (even, so the trunk
    runs in the gap between boxes); the last row is centred. Vertical first: the figure stays within about 1160 px."""
    ch = [n for n in nodes if n.get("parent") == root["id"]]
    rows = [ch[i:i + per] for i in range(0, len(ch), per)]
    Wn = 48 + per * bw + (per - 1) * gap
    top = 74 if spec.get("subtitle") else 60
    bh, vg = 62, 46
    tx = Wn / 2
    rowY = lambda r: top + (r + 1) * (bh + vg)
    H = rowY(len(rows)) - vg + 44 + 18 * len(spec.get("notes", []))
    o = _open(Wn, H, spec.get("title", ""), spec.get("subtitle", ""))
    pos = {root["id"]: (tx - bw / 2, top, 0)}
    for r, row in enumerate(rows):
        x0 = (Wn - (len(row) * bw + (len(row) - 1) * gap)) / 2
        for i, n in enumerate(row):
            pos[n["id"]] = (x0 + i * (bw + gap), rowY(r), r + 1)
    for n in ch:
        x, y, r = pos[n["id"]]
        o.append(f'<path class="e e-data" data-from="{D._esc(root["id"])}" data-to="{D._esc(n["id"])}" d="M{F(tx)} {F(top + bh)}V{F(y - 20)}H{F(x + bw / 2)}V{F(y)}" '
                 f'fill="none" stroke="{D.EDGE}" stroke-width="1.3"/>')
    for n in [root] + ch:
        x, yy, r = pos[n["id"]]
        lab, fill, stroke = _kc(n.get("kind", "person"))
        o.append(f'<g class="n k-{n.get("kind", "person")}" data-id="{D._esc(n["id"])}" data-col="{r}" tabindex="0">'
                 f'<rect x="{F(x)}" y="{F(yy)}" width="{F(bw)}" height="{bh}" rx="9" fill="{fill}" stroke="{stroke}" stroke-width="1.3"/>'
                 f'<rect x="{F(x + 3)}" y="{F(yy + 8)}" width="3.5" height="{bh - 16}" rx="1.75" fill="{stroke}"/>'
                 f'<text class="tg" x="{F(x + 12)}" y="{F(yy + 16)}" font-size="12" fill="{D._legible(stroke, fill)}">{D._esc(D._fit(lab.upper(), bw - 20 - (24 if D.auto_icon(n, spec) else 0), 12))}</text>'
                 + (D._icon(D.auto_icon(n, spec), x + bw - 26, yy + 5, 18, stroke, "t-" + re.sub(r"[^A-Za-z0-9]", "", str(n["id"]))) if D.auto_icon(n, spec) else "")
                 + f'<text class="lb" x="{F(x + 12)}" y="{F(yy + 33)}" font-weight="600" fill="{D.INK}">{D._esc(D._fit(n.get("label", n["id"]), bw - 20, 13, 600))}</text>'
                 + (f'<text class="sb" x="{F(x + 12)}" y="{F(yy + 50)}" font-size="12" fill="{D.INK2}">{D._esc(D._fit(n["sub"], bw - 20, 12))}</text>' if n.get("sub") else "")
                 + '</g>')
    _legend(o, [(_kc(k)[0], _kc(k)[2]) for k in dict.fromkeys(n.get("kind", "person") for n in nodes)], H - 14 - 18 * len(spec.get("notes", [])))
    _notes(o, spec.get("notes"), H - 2 - 18 * len(spec.get("notes", [])) + 8)
    o.append('</svg>')
    return "".join(o)


def tree(spec, W=None):
    nodes = spec["nodes"]
    kids = {}
    for n in nodes:
        kids.setdefault(n.get("parent"), []).append(n)
    roots = kids.get(None, [])
    order, depth = [], {}

    def walk(n, d):
        depth[n["id"]] = d
        ch = kids.get(n["id"], [])
        if not ch:
            order.append(n["id"])
            return
        for c in ch:
            walk(c, d + 1)
    for r in roots:
        walk(r, 0)
    leaves = {nid: i for i, nid in enumerate(order)}
    pos = {}

    def place(n):
        ch = kids.get(n["id"], [])
        if not ch:
            pos[n["id"]] = leaves[n["id"]]
        else:
            for c in ch:
                place(c)
            pos[n["id"]] = (pos[ch[0]["id"]] + pos[ch[-1]["id"]]) / 2
    for r in roots:
        place(r)
    nl = max(1, len(order))
    bw = (176 if nl < 7 else 160) if W is None else max(96, (W - 48 - (nl - 1) * 16) / nl)
    gap = (22 if nl < 7 else 18) if W is None else 16
    Wn = W or 48 + nl * bw + (nl - 1) * gap
    if W is None and Wn > 1160 and len(roots) == 1 and all(n.get("parent") in (None, roots[0]["id"]) for n in nodes):
        return _tree_rows(spec, nodes, roots[0])   # one parent, many children: rows of six use the height, not a wide strip
    top = 74 if spec.get("subtitle") else 60
    bh, vg = 62, 54
    X = lambda p: 24 + p * (bw + gap)
    Y = lambda d: top + d * (bh + vg)
    H = Y(max(depth.values()) + 1) + 30 + 18 * len(spec.get("notes", []))
    o = _open(Wn, H, spec.get("title", ""), spec.get("subtitle", ""))
    for n in nodes:
        if n.get("parent"):
            px, py = X(pos[n["parent"]]) + bw / 2, Y(depth[n["parent"]]) + bh
            cx, cy = X(pos[n["id"]]) + bw / 2, Y(depth[n["id"]])
            ym = (py + cy) / 2
            o.append(f'<path class="e e-data" data-from="{D._esc(n["parent"])}" data-to="{D._esc(n["id"])}" d="M{F(px)} {F(py)}V{F(ym)}H{F(cx)}V{F(cy)}" '
                     f'fill="none" stroke="{D.EDGE}" stroke-width="1.3"/>')
    cpl = max(10, int(bw / 7.3))
    for n in nodes:
        x, yy = X(pos[n["id"]]), Y(depth[n["id"]])
        lab, fill, stroke = _kc(n.get("kind", "person"))
        o.append(f'<g class="n k-{n.get("kind", "person")}" data-id="{D._esc(n["id"])}" data-col="{depth[n["id"]]}" tabindex="0">'
                 f'<rect x="{F(x)}" y="{F(yy)}" width="{F(bw)}" height="{bh}" rx="9" fill="{fill}" stroke="{stroke}" stroke-width="1.3"/>'
                 f'<rect x="{F(x + 3)}" y="{F(yy + 8)}" width="3.5" height="{bh - 16}" rx="1.75" fill="{stroke}"/>'
                 f'<text class="tg" x="{F(x + 12)}" y="{F(yy + 16)}" font-size="12" fill="{D._legible(stroke, fill)}">{D._esc(D._fit(lab.upper(), bw - 20 - (24 if D.auto_icon(n, spec) else 0), 12))}</text>'
                 + (D._icon(D.auto_icon(n, spec), x + bw - 26, yy + 5, 18, stroke, "t-" + re.sub(r"[^A-Za-z0-9]", "", str(n["id"]))) if D.auto_icon(n, spec) else "")
                 + f'<text class="lb" x="{F(x + 12)}" y="{F(yy + 33)}" font-weight="600" fill="{D.INK}">{D._esc(D._fit(n.get("label", n["id"]), bw - 20, 13, 600))}</text>'
                 + (f'<text class="sb" x="{F(x + 12)}" y="{F(yy + 50)}" font-size="12" fill="{D.INK2}">{D._esc(D._fit(n["sub"], bw - 20, 12))}</text>' if n.get("sub") else "")
                 + '</g>')
    _legend(o, [(_kc(k)[0], _kc(k)[2]) for k in dict.fromkeys(n.get("kind", "person") for n in nodes)], H - 14 - 18 * len(spec.get("notes", [])))
    _notes(o, spec.get("notes"), H - 2 - 18 * len(spec.get("notes", [])) + 8)
    o.append('</svg>')
    return "".join(o)


_KINDS = {"er": er, "sequence": sequence, "timeline": timeline, "matrix": matrix, "tree": tree}


# Below these widths the words of a figure do not fit. A narrow card scales or scrolls the figure instead of cutting it.
MIN_WIDTH = {"state": 620, "gantt": 820, "roadmap": 760, "kanban": 480, "radial": 720, "progress": 680, "chart": 560, "heatmap": 520, "sankey": 620,
             "quadrant": 560, "bullet": 620, "waterfall": 560, "chevrons": 560, "canvas": 620, "mindmap": 900, "compare": 560, "pyramid": 520,
             "staircase": 560, "timeline": 720, "sequence": 620}


def _wide_enough(spec, W):
    """The width that was asked for, or the smallest one that keeps every word whole."""
    asked = W or spec.get("width")
    if not asked:
        return spec, W
    columns = max(len(spec.get("cols", [])), len(spec.get("columns", [])), len(spec.get("steps", [])))
    title = max(D._tw(str(spec.get("title", "")), 16, 700), D._tw(str(spec.get("subtitle", "")), 12.5)) + 56
    need = max(MIN_WIDTH.get(spec.get("type", ""), 0), 150 * columns + 60 if columns > 3 else 0, title)
    return ({**spec, "width": need}, max(W, need) if W else W) if asked < need else (spec, W)


def _wrap_lang(fn):
    def run(spec, W=None):
        _LANG[0] = spec.get("lang")
        spec, W = _wide_enough(spec, W)
        try:
            return fn(spec, W)
        finally:
            _LANG[0] = None
    return run


from . import diagram_pm as _PM  # noqa: E402  (PM/PO, charts, people, lifecycle)

_KINDS.update(_PM.KINDS)
from . import diagram_biz as _BZ  # noqa: E402  (business / executive visualizers)

_KINDS.update(_BZ.KINDS)
KINDS = {k: _wrap_lang(v) for k, v in _KINDS.items()}


# ------------------------------------------------------------------ SVG -> Claude Docs widget
_CAMEL = ["stroke-width", "stroke-dasharray", "stroke-linecap", "stroke-linejoin", "font-size", "font-weight", "text-anchor",
          "fill-opacity", "stroke-opacity", "marker-end", "letter-spacing", "font-family", "dominant-baseline"]


def svg_to_docs(svg: str) -> str:
    """Engine SVG -> Docs widget module: literal text ids, anchors per node/group, theme tokens, no icons/styles."""
    s = re.sub(r'<svg x="[^"]*" y="[^"]*" width="[^"]*" height="[^"]*" viewBox.*?</svg>', "", svg, flags=re.S)   # nested icons
    s = re.sub(r'<rect [^>]*fill="#eef2f7"/>', "", s)
    vb = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', s)
    w, h = float(vb.group(1)), float(vb.group(2))
    fills = {fill: stroke for _, fill, stroke, _ in D.KINDS.values()}
    s = re.sub(r'fill="(#[0-9a-fA-F]{6})"', lambda m: (f'fill="{fills[m.group(1)]}" fill-opacity="0.12"' if m.group(1) in fills else m.group(0)), s)
    # page-background plates and badges have no Docs token (the widget sits on the doc's own background): drop them
    s = re.sub(r'<(?:rect|circle)\b[^>]*\bfill="' + D.BG + r'"[^>]*/>', '', s)
    tok = {D.INK: "var(--cds-text-primary)", D.INK2: "var(--cds-text-secondary)", D.MUTED: "var(--cds-text-secondary)",
           D.FRAME: "var(--cds-chart-grid)", D.EDGE: "var(--cds-chart-axis)", D.BG: "var(--cds-text-primary)",
           D.KEY_INK: "var(--cds-text-secondary)", D.SUBTLE: "var(--cds-text-secondary)"}
    for k, v in tok.items():
        s = s.replace(f'"{k}"', f'"{v}"')
    s = s.replace('fill="#ffffff"', 'fill="var(--cds-chart-grid)"')
    s = re.sub(r'\sstyle="[^"]*"|\stabindex="[^"]*"|\srole="[^"]*"', "", s)
    s = re.sub(r'<svg viewBox="[^"]*"[^>]*>', f"<svg viewBox='0 0 {F(w)} {F(h)}' role='img' aria-label=\"TITLE\" fontSize='13'>", s, count=1)
    used: set = set()
    s = re.sub(r'<g class="n[^"]*" data-id="([^"]+)"[^>]*>', lambda m: f"<g data-claude-anchor='{D._slug('node-' + m.group(1), used)}'>", s)
    s = re.sub(r'<g class="gf"(?: data-group="([^"]*)")?[^>]*>', lambda m: f"<g data-claude-anchor='{D._slug('group-' + (m.group(1) or 'frame'), used)}'>", s)
    s = re.sub(r'<g class="e[^"]*"[^>]*>', lambda m: f"<g data-claude-anchor='{D._slug('link', used)}'>", s)
    s = re.sub(r'\sclass="[^"]*"|\sdata-(?:id|from|to|col|group|tip|link|seq|cx|type)="[^"]*"', "", s)
    for a in _CAMEL:
        s = s.replace(f" {a}=", " " + re.sub(r"-(\w)", lambda m: m.group(1).upper(), a) + "=")

    def tid(m):
        body = m.group(2)
        words = re.sub(r"<[^>]+>", "", body)
        txt = body.replace("{", "&#123;").replace("}", "&#125;")
        return f"<text data-claude-text-id='{D._slug(words or 't', used)}'{m.group(1)}>{txt}</text>"
    s = re.sub(r"<text([^>]*)>(.*?)</text>", tid, s, flags=re.S)
    title = re.search(r"<text data-claude-text-id='[^']*'[^>]*>(.*?)</text>", s)
    s = s.replace('aria-label="TITLE"', f'aria-label="{(title.group(1) if title else "diagram")}"')
    if abs(w - 760) > 1:
        inner = s[s.index(">") + 1: s.rindex("</svg>")]
        k = 760 / w
        s = f"<svg viewBox='0 0 760 {F(h * k)}' role='img' aria-label=\"{(title.group(1) if title else 'diagram')}\" fontSize='13'><g transform='scale({k:.4f})'>{inner}</g></svg>"
    return "export default () => " + s + ";"
