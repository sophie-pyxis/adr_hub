"""diagram_pm.py - PM/PO, chart, people and lifecycle kinds for this engine (one SVG each, Docs-safe).

type      spec keys                                                                          use it for
kanban    columns[id,label,hint,kind], cards[id,col,label,sub,tag,kind,due,tip,link]          boards, RAID logs, WIP
gantt     start,end,today, groups[id,label], tasks[id,label,tag,group,start,end,kind,progress], plans with dates
          milestones[label,date,kind], deps[[from,to]]
roadmap   columns[id,label,hint,kind], lanes[id,label], items[id,lane,col,label,sub,tag,kind]   now/next/later, story maps
quadrant  x{label,low,high}, y{...}, grid 2|3, zones{"c|r": g|a|r|kind}, cells{"c|r": label},  2x2, risk matrix 3x3
          points[id,label,x,y | cx,cy,kind,tip]
chart     mode line|area|bar|donut, x[], series[name,values], y{label}, ref[value,label],      burnup, throughput, CFD,
          marks[at,label], unit                                                              status mix
heatmap   rows[], cols[], values[[]], tips[[]], unit                                         capacity, deadline load
sankey    nodes[id,label,col,kind], links[from,to,value], unit                                flows and volumes
progress  items[id,label,tag,sub,done,doing,total,due,rag g|a|r|n], rule                     epic progress + RAG
radial    center{id,label,sub,kind}, nodes[id,label,sub,kind,ring,rel]                        stakeholder / ego network
state     states[id,label,sub,kind,col,row,initial,final], transitions[from,to,label,kind]    lifecycles

Conventions shared with diagram.py / diagram_kinds.py: g.n = node (data-id, data-seq for the entrance stagger),
.e = edge (data-from, data-to), .gf = group, text classes tg/lb/sb/el/gl; data-tip = hover text, data-link = URL.
Charts: dark categorical slots validated on #0f1419, one axis, thin marks, 2px surface gaps,
recessive grid, text in text inks, status colours only for state (with icon + label).
"""
from __future__ import annotations

import datetime as dt
import math

from . import diagram as D

F = lambda v: f"{v:.1f}".rstrip("0").rstrip(".")
E = D._esc
SER = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"]
STATUS = {"g": ("#0aac23", "On track", "No prazo"), "a": ("#fbb315", "Watch", "Atenção"),
          "r": ("#dc3c3d", "At risk", "Em risco"), "n": ("#7d8ca0", "No date", "Sem data")}
GRID, BASE, TRACK = "#26303c", "#4a5566", "#1c2530"
RAMP = ["#17212c", "#0e3d7e", "#0f4a96", "#1757ac", "#1b64be", "#2370cd", "#257de0", "#338ced", "#519ced", "#6aabf1"]
MON = {"pt": ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"],
       "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]}


def _pt(spec):
    return spec.get("lang") == "pt"


def _tx(spec, en, pt):
    return pt if _pt(spec) else en


def _d(s):
    return dt.date.fromisoformat(str(s)[:10])


def _dm(s, spec):
    d = _d(s)
    return f"{d.day:02d}/{d.month:02d}" if _pt(spec) else f"{d.day} {MON['en'][d.month - 1]}"


def _kc(kind, spec):
    _, fill, stroke, _ = D.KINDS.get(kind or "process", D.KINDS["process"])
    return D.kind_label(kind or "process", spec.get("lang")), fill, stroke


def _klab(k, spec):
    return (spec.get("kindLabels") or {}).get(k) or _kc(k, spec)[0]


def _at(it, seq=None):
    a = ""
    if it.get("tip"):
        a += f' data-tip="{E(it["tip"])}"'
    if it.get("link"):
        a += f' data-link="{E(it["link"])}"'
    if seq is not None:
        a += f' data-seq="{seq}"'
    return a


def _top(spec):
    return 74 if spec.get("subtitle") else 58


def _open(W, H, spec):
    o = [f'<svg viewBox="0 0 {F(W)} {F(H)}" role="img" aria-label="{E(spec.get("title", ""))}" font-size="13" '
         f'data-type="{E(spec.get("type", ""))}" style="max-width:100%;height:auto;font-family:Inter,ui-sans-serif,system-ui,sans-serif">',
         '<defs>' + D._marker("ah-k", D.EDGE) + '</defs>',
         f'<text class="ti" x="24" y="26" font-size="16" font-weight="650" fill="{D.INK}">{E(spec.get("title", ""))}</text>']
    if spec.get("subtitle"):
        o.append(f'<text class="st" x="24" y="45" font-size="12.5" fill="{D.INK2}">{E(spec["subtitle"])}</text>')
    return o


def _notes(o, notes, y, x=24):
    for nt in notes or []:
        o.append(f'<text x="{F(x)}" y="{F(y)}" font-size="12" fill="{D.MUTED}">{E(nt)}</text>')
        y += 17
    return y


def _legend(o, items, y, x=24):
    """items: (label, colour, shape) shape = sq | line | dot | dash"""
    for lab, col, shp in items:
        if shp == "line":
            o.append(f'<line x1="{F(x)}" y1="{F(y - 4)}" x2="{F(x + 18)}" y2="{F(y - 4)}" stroke="{col}" stroke-width="2"/>')
            w = 18
        elif shp == "dash":
            o.append(f'<line x1="{F(x)}" y1="{F(y - 4)}" x2="{F(x + 18)}" y2="{F(y - 4)}" stroke="{col}" stroke-width="1.5" stroke-dasharray="6 4"/>')
            w = 18
        elif shp == "dot":
            o.append(f'<circle cx="{F(x + 6)}" cy="{F(y - 4)}" r="5" fill="{col}"/>')
            w = 12
        else:
            o.append(f'<rect x="{F(x)}" y="{F(y - 10)}" width="12" height="12" rx="3" fill="{col}"/>')
            w = 12
        o.append(f'<text x="{F(x + w + 5)}" y="{F(y)}" font-size="12" fill="{D.INK2}">{E(lab)}</text>')
        x += w + 5 + D._tw(lab, 12) + 16
    return x


def _card(o, k, x, y, w, h, lines, spec, seq, cpl, small=False):
    kind = k.get("kind", "process")
    _, fill, stroke = _kc(kind, spec)
    tag = k.get("tag") or k.get("id", "")
    o.append(f'<g class="n k-{kind}" data-id="{E(k.get("id", f"c{seq}"))}"{_at(k, seq)} tabindex="0">'
             f'<rect x="{F(x)}" y="{F(y)}" width="{F(w)}" height="{F(h)}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>'
             f'<rect x="{F(x + 3)}" y="{F(y + 7)}" width="3" height="{F(h - 14)}" rx="1.5" fill="{stroke}"/>')
    if tag:
        o.append(f'<text class="tg" x="{F(x + 12)}" y="{F(y + 16)}" font-size="12" font-weight="700" letter-spacing="0.03em" fill="{D._legible(stroke, fill)}">{E(tag)}</text>')
    if k.get("due"):
        o.append(f'<text class="tg" x="{F(x + w - 9)}" y="{F(y + 16)}" text-anchor="end" font-size="12" fill="{D.INK2}">{E(k["due"])}</text>')
    yy = y + (31 if tag or k.get("due") else 19)
    for ln in lines:
        o.append(f'<text class="lb" x="{F(x + 12)}" y="{F(yy)}" font-size="12" font-weight="600" fill="{D.INK}">{E(ln)}</text>')
        yy += 15
    if k.get("sub"):
        o.append(f'<text class="sb" x="{F(x + 12)}" y="{F(yy)}" font-size="12" fill="{D.INK2}">{E(k["sub"][: cpl + 6])}</text>')
    o.append('</g>')


# ------------------------------------------------------------------ kanban / RAID board
def kanban(spec, W=None):
    cols, cards = spec["columns"], spec.get("cards", [])
    Wn = W or spec.get("width", 1160)
    n, gap = max(1, len(cols)), 12
    cw = (Wn - 48 - gap * (n - 1)) / n
    top = _top(spec)
    hh = 50 if any(c.get("hint") for c in cols) else 38
    cpl = max(10, int((cw - 34) / 6.7))
    maxl = {c["id"]: c.get("lines", spec.get("lines", 2)) for c in cols}
    lines = {id(k): D._wrap(k.get("label", ""), cpl, maxl.get(k.get("col"), 2)) for k in cards}
    ch = lambda k: (31 if (k.get("tag") or k.get("id") or k.get("due")) else 19) + 15 * len(lines[id(k)]) + (15 if k.get("sub") else 0) - 4
    by = {c["id"]: [k for k in cards if k.get("col") == c["id"]] for c in cols}
    body = max([sum(ch(k) + 8 for k in by[c["id"]]) for c in cols] + [56])
    notes = spec.get("notes", [])
    H = top + hh + body + 22 + 17 * len(notes) + 8
    o = _open(Wn, H, spec)
    seq = 0
    for j, c in enumerate(cols):
        x = 24 + j * (cw + gap)
        hc = D.KINDS[c["kind"]][2] if c.get("kind") in D.KINDS else (STATUS[c["kind"]][0] if c.get("kind") in STATUS else D.INK)
        cnt = str(len(by[c["id"]]))
        pw = D._tw(cnt, 12) + 14
        o.append(f'<g class="gf" data-group="{E(c["id"])}"><rect x="{F(x)}" y="{F(top)}" width="{F(cw)}" height="{F(hh + body + 6)}" rx="12" '
                 f'fill="#ffffff" fill-opacity="0.035" stroke="{D.FRAME}"/>'
                 f'<text class="gl" x="{F(x + 12)}" y="{F(top + 22)}" font-size="12.5" font-weight="700" fill="{hc}">{E(c["label"][: int((cw - pw - 30) / 7)])}</text>'
                 f'<rect x="{F(x + cw - 10 - pw)}" y="{F(top + 9)}" width="{F(pw)}" height="18" rx="9" fill="#ffffff" fill-opacity="0.09"/>'
                 f'<text x="{F(x + cw - 10 - pw / 2)}" y="{F(top + 22)}" text-anchor="middle" font-size="12" font-weight="700" fill="{D.INK}">{cnt}</text>'
                 + (f'<text class="sb" x="{F(x + 12)}" y="{F(top + 39)}" font-size="12" fill="{D.MUTED}">{E(c["hint"][: int((cw - 24) / 5.9)])}</text>' if c.get("hint") else "")
                 + '</g>')
        y = top + hh
        for k in by[c["id"]]:
            h = ch(k)
            _card(o, k, x + 8, y, cw - 16, h, lines[id(k)], spec, seq, cpl)
            y += h + 8
            seq += 1
    _notes(o, notes, top + hh + body + 26)
    o.append('</svg>')
    return "".join(o)


# ------------------------------------------------------------------ gantt
def gantt(spec, W=None):
    lang = "pt" if _pt(spec) else "en"
    tasks = spec["tasks"]
    groups = spec.get("groups") or [{"id": None, "label": ""}]
    t0 = _d(spec.get("start") or min(t["start"] for t in tasks))
    t1 = _d(spec.get("end") or max(t["end"] for t in tasks))
    span = max(1, (t1 - t0).days)
    Wn = W or spec.get("width", 1160)
    lw = 300 if Wn >= 900 else 210
    x0, x1 = 24 + lw, Wn - 24 - 46
    X = lambda d: x0 + (x1 - x0) * ((_d(d) - t0).days / span)
    top, ax, rh, gh = _top(spec), 30, 26, 28
    ms = spec.get("milestones", [])
    rows, y = [], top + ax + (rh + 4 + 15 * min(2, max(0, len(ms) - 1)) if ms else 0)
    for g in groups:
        ts = [t for t in tasks if t.get("group") == g["id"]]
        if not ts:
            continue
        if g.get("label"):
            rows.append(("g", g, ts, y))
            y += gh
        for t in ts:
            rows.append(("t", t, None, y))
            y += rh
    yend = y + 4
    notes = spec.get("notes", [])
    kinds = list(dict.fromkeys(t.get("kind", "env") for t in tasks))
    H = yend + 30 + 24 + 17 * len(notes) + 8
    o = _open(Wn, H, spec)
    m = dt.date(t0.year, t0.month, 1)
    while m <= t1:
        if m >= t0:
            xx = X(m.isoformat())
            o.append(f'<line x1="{F(xx)}" y1="{F(top + ax - 14)}" x2="{F(xx)}" y2="{F(yend)}" stroke="{D.FRAME}"/>'
                     f'<text class="tg" x="{F(xx + 4)}" y="{F(top + ax - 4)}" font-size="12" font-weight="600" fill="{D.INK2}">{MON[lang][m.month - 1]} {m.year}</text>')
        m = dt.date(m.year + (m.month == 12), m.month % 12 + 1, 1)
    d = t0 + dt.timedelta(days=(7 - t0.weekday()) % 7)
    wk = (x1 - x0) * 7 / span
    while d <= t1:
        xx = X(d.isoformat())
        o.append(f'<line x1="{F(xx)}" y1="{F(top + ax)}" x2="{F(xx)}" y2="{F(yend)}" stroke="{GRID}"/>')
        if wk > 30 and d.day > 3 and not ms:
            o.append(f'<text x="{F(xx + 3)}" y="{F(top + ax + 10)}" font-size="12" fill="{D.MUTED}">{d.day}</text>')
        d += dt.timedelta(days=7)
    if spec.get("today"):
        xx = X(spec["today"])
        lab = f'{_tx(spec, "today", "hoje")} {_dm(spec["today"], spec)}'
        o.append(f'<line class="ref" x1="{F(xx)}" y1="{F(top + ax - 6)}" x2="{F(xx)}" y2="{F(yend)}" stroke="{D.INK2}" stroke-width="1.5" stroke-dasharray="6 4"/>'
                 f'<text class="tg" x="{F(xx)}" y="{F(yend + 14)}" text-anchor="middle" font-size="12" font-weight="600" fill="{D.INK}">{E(lab)}</text>')
    if ms:
        my = top + ax + 12
        o.append(f'<text class="gl" x="24" y="{F(my + 4)}" font-size="12" font-weight="700" fill="{D.INK2}">{_tx(spec, "Milestones", "Marcos")}</text>')
        used, placed = [], []
        for i, mm in enumerate(sorted(ms, key=lambda z: z["date"])):
            xx = X(mm["date"])
            _, _, st = _kc(mm.get("kind", "decision"), spec)
            lab = mm["label"]
            tw = D._tw(lab, 12, 600) + 8
            right = xx + 12 + tw <= Wn - 24
            ext = (xx - 9, xx + 12 + tw) if right else (xx - 12 - tw, xx + 9)
            lv = 0
            while any(not (ext[1] < a or ext[0] > b) for a, b, k in used if k == lv):
                lv += 1
            used.append((ext[0], ext[1], lv))
            placed.append((i, mm, xx, st, lab, right, my + 15 * lv, lv))
        # stems first, so every label plate sits above every stem
        for i, mm, xx, st, lab, right, yy, lv in placed:
            if lv:
                o.append(f'<line x1="{F(xx)}" y1="{F(my)}" x2="{F(xx)}" y2="{F(yy)}" stroke="{st}" stroke-width="1" stroke-opacity="0.8"/>')
        for i, mm, xx, st, lab, right, yy, lv in placed:
            tx, anc = (xx + 11, "start") if right else (xx - 11, "end")
            o.append(f'<g class="n k-decision" data-id="m{i}"{_at(mm, i)} tabindex="0">'
                     + f'<path d="M{F(xx)} {F(yy - 7)}L{F(xx + 7)} {F(yy)}L{F(xx)} {F(yy + 7)}L{F(xx - 7)} {F(yy)}Z" fill="{st}"/>'
                     + D._ko(tx, yy + 4, lab, 12, anc, 600, op=1)
                     + f'<text class="lb" x="{F(tx)}" y="{F(yy + 4)}" text-anchor="{anc}" font-size="12" font-weight="600" fill="{D.INK}">{E(lab)}</text></g>')
    ypos, seq = {}, 0
    for kind, obj, ts, yy in rows:
        if kind == "g":
            a, b = min(X(t["start"]) for t in ts), max(X(t["end"]) for t in ts)
            o.append(f'<g class="gf" data-group="{E(str(obj["id"]))}"><rect x="12" y="{F(yy + 3)}" width="{F(Wn - 24)}" height="{F(gh - 6)}" rx="6" fill="#ffffff" fill-opacity="0.045"/>'
                     f'<text class="gl" x="24" y="{F(yy + 18)}" font-size="12" font-weight="700" fill="{D.INK}">{E(obj["label"])}</text>'
                     f'<rect x="{F(a)}" y="{F(yy + 12)}" width="{F(max(4, b - a))}" height="4" rx="2" fill="{D.FRAME}"/></g>')
            continue
        t = obj
        tk = t.get("kind", "env")
        _, fill, stroke = _kc(tk, spec)
        xa = X(t["start"])
        xb = max(xa + 6, X(t["end"]))
        tag = t.get("tag") or t.get("id", "")
        cpl = int((lw - 74) / 6.4)
        ypos[t.get("id")] = (yy, xa, xb)
        lab = D._fit(t["label"], lw - 82, 12)
        endl = t.get("endLabel") or _dm(t["end"], spec)
        lx = xb + 6 if xb + 6 + D._tw(endl, 12) <= Wn - 20 else xa - 6
        la = "start" if lx > xa else "end"
        o.append(f'<g class="n k-{tk}" data-id="{E(t.get("id", f"t{seq}"))}"{_at(t, seq)} tabindex="0">'
                 f'<rect x="14" y="{F(yy + 2)}" width="{F(Wn - 28)}" height="{F(rh - 4)}" rx="5" fill="#ffffff" fill-opacity="0"/>'
                 f'<text class="tg" x="24" y="{F(yy + 17)}" font-size="12" font-weight="700" fill="{stroke}">{E(tag)}</text>'
                 f'<text class="lb" x="{F(24 + 70)}" y="{F(yy + 17)}" font-size="12" fill="{D.INK}">{E(lab)}</text>'
                 f'<rect class="grow" x="{F(xa)}" y="{F(yy + 6)}" width="{F(xb - xa)}" height="14" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>')
        if t.get("progress"):
            o.append(f'<rect class="grow" x="{F(xa)}" y="{F(yy + 6)}" width="{F((xb - xa) * min(1, t["progress"]))}" height="14" rx="4" fill="{stroke}" fill-opacity="0.6"/>')
        o.append(D._ko(lx, yy + 17, endl, 10.5, la, op=1) + f'<text class="sb" x="{F(lx)}" y="{F(yy + 17)}" text-anchor="{la}" font-size="12" fill="{D.INK2}">{E(endl)}</text></g>')
        seq += 1
    for a, b in spec.get("deps", []):
        if a in ypos and b in ypos:
            ya, _, xae = ypos[a]
            yb, xbs, _ = ypos[b]
            xm = max(xae + 8, xbs - 10)
            o.append(f'<path class="e e-control" data-from="{E(a)}" data-to="{E(b)}" d="M{F(xae)} {F(ya + 13)}H{F(xm)}V{F(yb + 13)}H{F(xbs - 2)}" '
                     f'fill="none" stroke="{D.EDGES["control"][2]}" stroke-width="1.4" stroke-dasharray="6 5" marker-end="url(#ah-k)"/>')
    _legend(o, [(_klab(k, spec), _kc(k, spec)[2], "sq") for k in kinds], yend + 38)
    _notes(o, notes, yend + 58)
    o.append('</svg>')
    return "".join(o)


# ------------------------------------------------------------------ roadmap / story map
def roadmap(spec, W=None):
    cols, items = spec["columns"], spec["items"]
    lanes = spec.get("lanes") or [{"id": None, "label": ""}]
    Wn = W or spec.get("width", 1160)
    lw = 150 if any(ln.get("label") for ln in lanes) else 0
    n, gap = len(cols), 10
    cw = (Wn - 48 - lw - gap * (n - 1)) / n
    top = _top(spec)
    hh = 54 if any(c.get("hint") for c in cols) else 36
    cpl = max(10, int((cw - 30) / 6.6))
    lines = {id(it): D._wrap(it["label"], cpl, 2) for it in items}
    ch = lambda it: 31 + 15 * len(lines[id(it)]) + (15 if it.get("sub") else 0) - 4
    cell = {(ln["id"], c["id"]): [it for it in items if it.get("lane") == ln["id"] and it.get("col") == c["id"]] for ln in lanes for c in cols}
    lh = {ln["id"]: max([sum(ch(it) + 7 for it in cell[(ln["id"], c["id"])]) for c in cols] + [38]) + 12 for ln in lanes}
    notes = spec.get("notes", [])
    H = top + hh + sum(lh.values()) + 8 * len(lanes) + 18 + 17 * len(notes) + 8 + (22 if spec.get("legend") else 0)
    o = _open(Wn, H, spec)
    for j, c in enumerate(cols):
        x = 24 + lw + j * (cw + gap)
        hc = D.KINDS[c["kind"]][2] if c.get("kind") in D.KINDS else D.INK
        o.append(f'<g class="gf" data-group="{E(c["id"])}"><rect x="{F(x)}" y="{F(top)}" width="{F(cw)}" height="{F(hh - 8)}" rx="10" fill="#ffffff" fill-opacity="0.06"/>'
                 f'<text class="gl" x="{F(x + 12)}" y="{F(top + 20)}" font-size="13" font-weight="700" fill="{hc}">{E(c["label"])}</text>'
                 + (f'<text class="sb" x="{F(x + 12)}" y="{F(top + 37)}" font-size="12" fill="{D.INK2}">{E(c["hint"][: int((cw - 24) / 5.9)])}</text>' if c.get("hint") else "")
                 + '</g>')
    y, seq = top + hh, 0
    for li, ln in enumerate(lanes):
        o.append(f'<rect x="12" y="{F(y)}" width="{F(Wn - 24)}" height="{F(lh[ln["id"]])}" rx="10" fill="#ffffff" fill-opacity="{0.03 if li % 2 == 0 else 0.012}"/>')
        if lw:
            for i, t in enumerate(D._wrap(ln.get("label", ""), int((lw - 16) / 6.8), 3)):
                o.append(f'<text class="gl" x="24" y="{F(y + 22 + 15 * i)}" font-size="12" font-weight="700" fill="{D.INK}">{E(t)}</text>')
        for j, c in enumerate(cols):
            x = 24 + lw + j * (cw + gap)
            yy = y + 7
            for it in cell[(ln["id"], c["id"])]:
                h = ch(it)
                _card(o, it, x, yy, cw, h, lines[id(it)], spec, seq, cpl, small=True)
                yy += h + 7
                seq += 1
        y += lh[ln["id"]] + 8
    if spec.get("legend"):
        _legend(o, [(a, b, "sq") for a, b in spec["legend"]], y + 12)
        y += 22
    _notes(o, notes, y + 14)
    o.append('</svg>')
    return "".join(o)


# ------------------------------------------------------------------ quadrant (2x2) / risk matrix (3x3)
def quadrant(spec, W=None):
    gx = int(spec.get("grid", 2))
    pts = spec.get("points", [])
    Wn = W or spec.get("width", 1160)
    top = _top(spec)
    px0, px1 = 24 + 30 + 74, Wn - 24
    ph = spec.get("height", min(500, (px1 - px0) * 0.5))
    py0 = top + 10
    py1 = py0 + ph
    notes = spec.get("notes", [])
    H = py1 + 50 + 22 + 17 * len(notes) + 8
    o = _open(Wn, H, spec)
    cwid, chei = (px1 - px0) / gx, ph / gx
    zones, cells = spec.get("zones", {}), spec.get("cells", {})
    for c in range(gx):
        for r in range(gx):
            x, y = px0 + c * cwid, py1 - (r + 1) * chei
            z = zones.get(f"{c}|{r}")
            col = STATUS[z][0] if z in STATUS else (D.KINDS[z][2] if z in D.KINDS else None)
            o.append(f'<rect x="{F(x)}" y="{F(y)}" width="{F(cwid)}" height="{F(chei)}" fill="{col or "#ffffff"}" fill-opacity="{0.11 if col else 0.03}" '
                     f'stroke="{D.BG}" stroke-width="2"/>')
            lab = cells.get(f"{c}|{r}")
            if lab:
                for i, t in enumerate(D._wrap(lab, int((cwid - 20) / 6.6), 2)):
                    o.append(f'<text class="gl" x="{F(x + 10)}" y="{F(y + 18 + 14 * i)}" font-size="12" font-weight="700" fill="{D.INK2}">{E(t)}</text>')
    o.append(f'<path d="M{F(px0)} {F(py1)}H{F(px1)}M{F(px0)} {F(py1)}V{F(py0)}" stroke="{BASE}" stroke-width="1.4" fill="none"/>')
    xa, ya = spec.get("x", {}), spec.get("y", {})
    if xa.get("low"):
        o.append(f'<text x="{F(px0 + 4)}" y="{F(py1 + 16)}" font-size="12" fill="{D.INK2}">{E(xa["low"])}</text>')
    if xa.get("high"):
        o.append(f'<text x="{F(px1 - 4)}" y="{F(py1 + 16)}" text-anchor="end" font-size="12" fill="{D.INK2}">{E(xa["high"])}</text>')
    if xa.get("label"):
        o.append(f'<text x="{F((px0 + px1) / 2)}" y="{F(py1 + 34)}" text-anchor="middle" font-size="12" font-weight="650" fill="{D.INK}">{E(xa["label"])} \u2192</text>')
    if ya.get("high"):
        o.append(f'<text x="{F(px0 - 8)}" y="{F(py0 + 12)}" text-anchor="end" font-size="12" fill="{D.INK2}">{E(ya["high"])}</text>')
    if ya.get("low"):
        o.append(f'<text x="{F(px0 - 8)}" y="{F(py1 - 4)}" text-anchor="end" font-size="12" fill="{D.INK2}">{E(ya["low"])}</text>')
    if ya.get("label"):
        cy = (py0 + py1) / 2
        o.append(f'<text x="38" y="{F(cy)}" text-anchor="middle" font-size="12" font-weight="650" fill="{D.INK}" transform="rotate(-90 38 {F(cy)})">{E(ya["label"])} \u2192</text>')
    if gx == 3 and spec.get("ticks"):
        tx, ty = spec["ticks"].get("x", []), spec["ticks"].get("y", [])
        for i, t in enumerate(tx):
            o.append(f'<text x="{F(px0 + cwid * (i + 0.5))}" y="{F(py1 + 16)}" text-anchor="middle" font-size="12" fill="{D.INK2}">{E(t)}</text>')
        for i, t in enumerate(ty):
            o.append(f'<text x="{F(px0 - 8)}" y="{F(py1 - chei * (i + 0.5) + 4)}" text-anchor="end" font-size="12" fill="{D.INK2}">{E(t)}</text>')
    rank, boxes, pos = {}, [], []
    for key, lab in cells.items():
        c_, r_ = (int(v) for v in key.split("|"))
        bx, by = px0 + c_ * cwid + 8, py1 - (r_ + 1) * chei + 4
        boxes.append((bx, by, bx + D._tw(lab, 12, 600) + 6, by + 18))
    for i, p in enumerate(pts):
        if "cx" in p:
            key = (p["cx"], p["cy"])
            k = rank.get(key, 0)
            rank[key] = k + 1
            ang, rad = k * 2.39996, 15 * math.sqrt(k)
            x = px0 + (p["cx"] + 0.5) * cwid + rad * math.cos(ang) * 1.6
            y = py1 - (p["cy"] + 0.5) * chei + rad * math.sin(ang)
        else:
            x, y = px0 + p["x"] * (px1 - px0), py1 - p["y"] * ph
        x, y = min(max(x, px0 + 12), px1 - 12), min(max(y, py0 + 12), py1 - 12)
        pos.append((x, y))
        boxes.append((x - 8, y - 8, x + 8, y + 8))
    seq = 0
    base_boxes = len(boxes) - len(pts)
    for i, p in enumerate(pts):
        x, y = pos[i]
        kind = p.get("kind", "risk")
        _, _, st = _kc(kind, spec)
        col = p.get("color") or st
        lab = p.get("label", "")
        tw = D._tw(lab, 12, 600) + 4
        cand = [(x + 11, y + 4, "start", (x + 10, y - 8, x + 12 + tw, y + 6)), (x - 11, y + 4, "end", (x - 12 - tw, y - 8, x - 10, y + 6)),
                (x, y - 12, "middle", (x - tw / 2, y - 24, x + tw / 2, y - 10)), (x, y + 21, "middle", (x - tw / 2, y + 9, x + tw / 2, y + 23))]
        ci, ri = min(max(0, int((x - px0) / cwid)), gx - 1), min(max(0, int((py1 - y) / chei)), gx - 1)
        cb = (px0 + ci * cwid + 2, py1 - (ri + 1) * chei + 2, px0 + (ci + 1) * cwid - 2, py1 - ri * chei - 2)
        inside = lambda r, b: r[0] >= b[0] and r[2] <= b[2] and r[1] >= b[1] and r[3] <= b[3]
        cand = ([c for c in cand if inside(c[3], cb)] + [c for c in cand if not inside(c[3], cb) and inside(c[3], (px0 + 2, py0, px1 - 4, py1))]) or cand
        pick = next((c for c in cand if not any(not (c[3][2] < b[0] or c[3][0] > b[2] or c[3][3] < b[1] or c[3][1] > b[3]) for j, b in enumerate(boxes) if j != base_boxes + i)), cand[0])
        boxes.append(pick[3])
        o.append(f'<g class="n k-{kind}" data-id="{E(p.get("id", f"p{i}"))}"{_at(p, seq)} tabindex="0"><circle cx="{F(x)}" cy="{F(y)}" r="7" fill="{col}" stroke="{D.BG}" stroke-width="2"/>'
                 f'<text class="lb" x="{F(pick[0])}" y="{F(pick[1])}" text-anchor="{pick[2]}" font-size="12" font-weight="600" fill="{D.INK}">{E(lab)}</text></g>')
        seq += 1
    kinds = list(dict.fromkeys(p.get("kind", "risk") for p in pts if not p.get("color")))
    leg = [(_klab(k, spec), _kc(k, spec)[2], "dot") for k in kinds] + [(lab, col, "dot") for lab, col in spec.get("legend", [])]
    if leg:
        _legend(o, leg, py1 + 56)
    _notes(o, notes, py1 + 76)
    o.append('</svg>')
    return "".join(o)


# ------------------------------------------------------------------ charts (line / area / bar / donut)
def _ticks(vmax, target=5):
    if vmax <= 0:
        return [0, 1]
    raw = vmax / target
    e = 10 ** math.floor(math.log10(raw))
    step = next(m * e for m in (1, 2, 5, 10) if m * e >= raw)
    step = max(1, step) if vmax >= 4 else step
    return [round(i * step, 6) for i in range(int(math.ceil(vmax / step - 1e-9)) + 1)]


def _num(v, spec):
    s = f"{v:,.0f}" if abs(v - round(v)) < 1e-9 else f"{v:,.1f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".") if _pt(spec) else s


def chart(spec, W=None):
    mode = spec.get("mode", "line")
    if mode == "donut":
        return donut(spec, W)
    xs, ss = spec["x"], spec["series"]
    n = len(xs)
    Wn = W or spec.get("width", 1160)
    top = _top(spec)
    endlab = mode == "line" and len(ss) <= 4
    stacked = mode in ("area", "stacked") or (mode == "bar" and len(ss) > 1)
    px0, px1 = 24 + 40, Wn - 24 - (150 if endlab else 10)
    py0 = top + 30
    ph = spec.get("height", 260)
    py1 = py0 + ph
    sums = [sum(s["values"][i] for s in ss) for i in range(n)] if stacked else None
    vmax = max(sums) if stacked else max(max(v for v in s["values"] if v is not None) for s in ss)
    for r in spec.get("ref", []):
        vmax = max(vmax, r["value"])
    tk = _ticks(vmax)
    ytop = tk[-1] or 1
    Y = lambda v: py1 - (v / ytop) * ph
    band = (px1 - px0) / max(1, n)
    Xc = (lambda i: px0 + band * (i + 0.5)) if mode == "bar" else (lambda i: px0 + (px1 - px0) * (i / max(1, n - 1)))
    notes = spec.get("notes", [])
    H = py1 + 34 + 17 * len(notes) + 10
    o = _open(Wn, H, spec)
    if spec.get("y", {}).get("label"):
        o.append(f'<text x="{F(px0 - 40)}" y="{F(py0 - 14)}" font-size="12" fill="{D.INK2}">{E(spec["y"]["label"])}</text>')
    if len(ss) >= 2:
        items = [(s["name"], s.get("color") or SER[s.get("slot", i)], "sq" if mode != "line" else ("dash" if s.get("dash") else "line")) for i, s in enumerate(ss)]
        wl = sum(18 + 5 + D._tw(a, 12) + 16 for a, _, _ in items)
        _legend(o, items, py0 - 14, max(px0 + 140, px1 - wl + 16))
    for t in tk:
        yy = Y(t)
        o.append(f'<line x1="{F(px0)}" y1="{F(yy)}" x2="{F(px1)}" y2="{F(yy)}" stroke="{BASE if t == 0 else GRID}" stroke-width="1"/>'
                 f'<text x="{F(px0 - 8)}" y="{F(yy + 4)}" text-anchor="end" font-size="12" fill="{D.INK2}" style="font-variant-numeric:tabular-nums">{_num(t, spec)}</text>')
    step = max(1, math.ceil(n / max(1, int((px1 - px0) / 62))))
    for i in range(n):
        if i % step == 0 or i == n - 1:
            if i == n - 1 and i % step and (n - 1) % step < step * 0.6 and mode != "bar":
                continue
            o.append(f'<text x="{F(Xc(i))}" y="{F(py1 + 17)}" text-anchor="middle" font-size="12" fill="{D.INK2}">{E(str(xs[i]))}</text>')
    for m in spec.get("marks", []):
        i = m["at"] if isinstance(m["at"], int) else xs.index(m["at"])
        xx = Xc(i)
        o.append(f'<line x1="{F(xx)}" y1="{F(py0)}" x2="{F(xx)}" y2="{F(py1)}" stroke="{D.MUTED}" stroke-width="1" stroke-dasharray="2 4"/>'
                 f'<text x="{F(xx + 4)}" y="{F(py0 + 10)}" font-size="12" fill="{D.MUTED}">{E(m["label"])}</text>')
    base = [0.0] * n
    ends = []
    for si, s in enumerate(ss):
        col = s.get("color") or SER[s.get("slot", si)]
        v = s["values"]
        if mode == "line":
            idx = [i for i in range(n) if v[i] is not None]
            segs, cur = [], []
            for i in range(n):
                if v[i] is None:
                    if cur:
                        segs.append(cur)
                    cur = []
                else:
                    cur.append(f"{F(Xc(i))} {F(Y(v[i]))}")
            if cur:
                segs.append(cur)
            dpath = "".join("M" + "L".join(sg) for sg in segs)
            dash = ' stroke-dasharray="6 5"' if s.get("dash") else ""
            o.append(f'<path class="{"fade" if s.get("dash") else "draw"}" pathLength="1" d="{dpath}" fill="none" stroke="{col}" stroke-width="{1.6 if s.get("dash") else 2}"{dash} stroke-linejoin="round" stroke-linecap="round"/>')
            last = idx[-1]
            if not s.get("dash"):
                o.append(f'<circle class="pop" cx="{F(Xc(last))}" cy="{F(Y(v[last]))}" r="4.5" fill="{col}" stroke="{D.BG}" stroke-width="2"/>')
            ends.append([Y(v[last]) + 4, f'{s["name"]} {_num(v[last], spec)}', col, (Xc(last) + 10) if last < n - 1 else None])
        elif mode in ("area", "stacked"):
            topv = [base[i] + v[i] for i in range(n)]
            up = "L".join(f"{F(Xc(i))} {F(Y(topv[i]))}" for i in range(n))
            dn = "L".join(f"{F(Xc(i))} {F(Y(base[i]))}" for i in reversed(range(n)))
            o.append(f'<path class="fade" d="M{up}L{dn}Z" fill="{col}" fill-opacity="0.88" stroke="{D.BG}" stroke-width="2" stroke-linejoin="round"/>')
            base = topv
        else:
            bw = min(24, band * 0.62)
            for i in range(n):
                if v[i] <= 0:
                    continue
                ya, yb = Y(base[i] + v[i]), Y(base[i])
                last = si == len(ss) - 1 or all(t["values"][i] == 0 for t in ss[si + 1:])
                x = Xc(i) - bw / 2
                r = min(4, (yb - ya) / 2) if last else 0
                yb2 = yb - (2 if si else 0)
                d = (f"M{F(x)} {F(yb2)}V{F(ya + r)}Q{F(x)} {F(ya)} {F(x + r)} {F(ya)}H{F(x + bw - r)}Q{F(x + bw)} {F(ya)} {F(x + bw)} {F(ya + r)}V{F(yb2)}Z")
                o.append(f'<path class="grow-y" d="{d}" fill="{col}"/>')
            base = [base[i] + v[i] for i in range(n)]
    if mode == "bar" and n <= 14:
        for i in range(n):
            tot = base[i]
            o.append(f'<text class="sb" x="{F(Xc(i))}" y="{F(Y(tot) - 6)}" text-anchor="middle" font-size="12" font-weight="600" fill="{D.INK}">{_num(tot, spec)}</text>')
    if endlab:
        ends.sort()
        for k in range(1, len(ends)):
            ends[k][0] = max(ends[k][0], ends[k - 1][0] + 15)
        for yy, lab, col, ex in ends:
            o.append(f'<text class="lb" x="{F(ex if ex is not None else px1 + 10)}" y="{F(yy - (8 if ex is not None else 0))}" font-size="12" font-weight="600" fill="{D.INK}">{E(lab)}</text>')
    for r in spec.get("ref", []):
        yy = Y(r["value"])
        o.append(f'<line class="ref" x1="{F(px0)}" y1="{F(yy)}" x2="{F(px1)}" y2="{F(yy)}" stroke="{D.INK2}" stroke-width="1.5" stroke-dasharray="6 4"/>'
                 f'<text x="{F(px1 - 4)}" y="{F(yy - 6)}" text-anchor="end" font-size="12" fill="{D.INK2}">{E(r["label"])} {_num(r["value"], spec)}</text>')
    for i in range(n):
        a = px0 if i == 0 else (Xc(i - 1) + Xc(i)) / 2
        b = px1 if i == n - 1 else (Xc(i) + Xc(i + 1)) / 2
        tip = f"{xs[i]}: " + " · ".join(f'{s["name"]} {_num(s["values"][i], spec)}' for s in ss if s["values"][i] is not None)
        o.append(f'<rect class="hx" x="{F(a)}" y="{F(py0)}" width="{F(max(1, b - a))}" height="{F(ph)}" fill="#000" fill-opacity="0" data-cx="{F(Xc(i))}" data-tip="{E(tip)}"/>')
    o.append(f'<line class="xh" x1="{F(px0)}" y1="{F(py0)}" x2="{F(px0)}" y2="{F(py1)}" stroke="{D.INK2}" stroke-width="1" opacity="0"/>')
    _notes(o, notes, py1 + 38)
    o.append('</svg>')
    return "".join(o)


def donut(spec, W=None):
    labels, vals = spec["x"], spec["series"][0]["values"]
    cols = spec.get("colors") or SER
    Wn = W or spec.get("width", 560)
    top = _top(spec)
    R, sw = 86, 24
    cx, cy = 24 + R + sw / 2 + 2, top + 18 + R + sw / 2
    total = sum(vals) or 1
    notes = spec.get("notes", [])
    H = max(cy + R + sw / 2 + 18, top + 30 + 24 * len(labels)) + 17 * len(notes) + 12
    o = _open(Wn, H, spec)
    o.append(f'<circle cx="{F(cx)}" cy="{F(cy)}" r="{R}" fill="none" stroke="{TRACK}" stroke-width="{sw}"/>')
    a, gapdeg = -90.0, math.degrees(2.5 / R)
    for i, (lab, v) in enumerate(zip(labels, vals)):
        if v <= 0:
            continue
        frac = v / total
        a0, a1 = a + gapdeg / 2, a + frac * 360 - gapdeg / 2
        if frac >= 0.999:
            a0, a1 = -90, 269.9
        r0, r1 = math.radians(a0), math.radians(a1)
        large = 1 if a1 - a0 > 180 else 0
        d = f"M{F(cx + R * math.cos(r0))} {F(cy + R * math.sin(r0))}A{R} {R} 0 {large} 1 {F(cx + R * math.cos(r1))} {F(cy + R * math.sin(r1))}"
        o.append(f'<path class="sweep" pathLength="1" d="{d}" fill="none" stroke="{cols[i % len(cols)]}" stroke-width="{sw}" '
                 f'data-tip="{E(lab)}: {_num(v, spec)} ({round(100 * frac)}%)" style="--i:{i}"/>')
        a += frac * 360
    o.append(f'<text x="{F(cx)}" y="{F(cy + 6)}" text-anchor="middle" font-size="30" font-weight="700" fill="{D.INK}">{_num(sum(vals), spec)}</text>'
             f'<text x="{F(cx)}" y="{F(cy + 26)}" text-anchor="middle" font-size="12" fill="{D.INK2}">{E(spec.get("unit", ""))}</text>')
    lx, ly = cx + R + sw / 2 + 30, top + 28
    for i, (lab, v) in enumerate(zip(labels, vals)):
        o.append(f'<g class="n" data-id="d{i}" data-seq="{i}" data-tip="{E(lab)}: {_num(v, spec)}"><rect x="{F(lx)}" y="{F(ly - 10)}" width="12" height="12" rx="3" fill="{cols[i % len(cols)]}"/>'
                 f'<text x="{F(lx + 18)}" y="{F(ly)}" font-size="12.5" fill="{D.INK}">{E(lab)}</text>'
                 f'<text x="{F(Wn - 70)}" y="{F(ly)}" text-anchor="end" font-size="12.5" font-weight="650" fill="{D.INK}">{_num(v, spec)}</text>'
                 f'<text x="{F(Wn - 24)}" y="{F(ly)}" text-anchor="end" font-size="12" fill="{D.INK2}">{round(100 * v / total)}%</text></g>')
        ly += 24
    _notes(o, notes, H - 12 - 17 * (len(notes) - 1) if notes else H)
    o.append('</svg>')
    return "".join(o)


# ------------------------------------------------------------------ heatmap
def _rl(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ink_on(fill, opacity=1.0, bg=None):
    """Text colour with the best WCAG contrast on `fill` drawn at `opacity` over the dark page."""
    eff = D._mix(fill, bg or D.BG, opacity) if opacity < 1 else fill
    L = _rl(eff)
    dark, light = (L + 0.05) / (_rl("#0b0d0e") + 0.05), (1.05) / (L + 0.05)
    return "#0b0d0e" if dark >= light else "#ffffff"


def _lum(h):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def heatmap(spec, W=None):
    rows, cols, V = spec["rows"], spec["cols"], spec["values"]
    tips = spec.get("tips")
    Wn = W or spec.get("width", 1160)
    lw = spec.get("labelWidth", 250 if Wn >= 900 else 170)
    cw, ch = (Wn - 48 - lw) / len(cols), 32
    top = _top(spec)
    hh = 26
    vmax = max([max(r) for r in V] + [1])
    notes = spec.get("notes", [])
    H = top + hh + ch * len(rows) + 46 + 17 * len(notes) + 8
    o = _open(Wn, H, spec)
    for j, c in enumerate(cols):
        o.append(f'<text x="{F(24 + lw + cw * (j + 0.5))}" y="{F(top + 16)}" text-anchor="middle" font-size="12" fill="{D.INK2}">{E(str(c))}</text>')
    for i, r in enumerate(rows):
        y = top + hh + ch * i
        rl = r if isinstance(r, str) else r["label"]
        o.append(f'<text class="lb" x="24" y="{F(y + ch / 2 + 4)}" font-size="12" fill="{D.INK}">{E(rl[: int(lw / 6.6)])}</text>')
        for j in range(len(cols)):
            v = V[i][j]
            idx = 0 if v <= 0 else 1 + round((len(RAMP) - 2) * (v / vmax))
            col = RAMP[min(idx, len(RAMP) - 1)]
            tip = tips[i][j] if tips else f"{rl} · {cols[j]}: {_num(v, spec)}"
            x = 24 + lw + cw * j
            o.append(f'<g class="n" data-id="h{i}-{j}" data-seq="{j}" data-tip="{E(tip)}"><rect x="{F(x + 1)}" y="{F(y + 1)}" width="{F(cw - 2)}" height="{F(ch - 2)}" rx="4" fill="{col}"/>'
                     + (f'<text x="{F(x + cw / 2)}" y="{F(y + ch / 2 + 4)}" text-anchor="middle" font-size="12" font-weight="650" '
                        f'fill="{ink_on(col)}">{_num(v, spec)}</text>' if v > 0 else "") + '</g>')
    ly = top + hh + ch * len(rows) + 26
    o.append(f'<text x="24" y="{F(ly)}" font-size="12" fill="{D.INK2}">{_tx(spec, "fewer", "menos")}</text>')
    x = 24 + D._tw(_tx(spec, "fewer", "menos"), 12) + 8
    for col in RAMP:
        o.append(f'<rect x="{F(x)}" y="{F(ly - 10)}" width="18" height="12" rx="2" fill="{col}"/>')
        x += 20
    o.append(f'<text x="{F(x + 6)}" y="{F(ly)}" font-size="12" fill="{D.INK2}">{_tx(spec, "more", "mais")} ({_tx(spec, "max", "máx.")} {_num(vmax, spec)}{(" " + spec["unit"]) if spec.get("unit") else ""})</text>')
    _notes(o, notes, ly + 22)
    o.append('</svg>')
    return "".join(o)


# ------------------------------------------------------------------ sankey
def sankey(spec, W=None):
    """Flows between columns. Clean by default: crossings reduced (barycentre sweeps; columns listed in keepOrder
    stay as given, e.g. months), thin gaps between ribbons, colour with a job: colorBy source | target | highlight
    (nodes with highlight:true keep their colour, the rest go neutral)."""
    nodes, links = spec["nodes"], spec["links"]
    Wn = W or spec.get("width", 1160)
    ncol = max(n.get("col", 0) for n in nodes) + 1
    lm, rm, nw = spec.get("left", 200), spec.get("right", 200), 14
    top = _top(spec) + 8
    ph = spec.get("height", 340)
    inn, out = {}, {}
    for ln in links:
        out.setdefault(ln["from"], []).append(ln)
        inn.setdefault(ln["to"], []).append(ln)
    val = {n["id"]: max(sum(x["value"] for x in out.get(n["id"], [])), sum(x["value"] for x in inn.get(n["id"], []))) for n in nodes}
    colnodes = {c: [n for n in nodes if n.get("col", 0) == c] for c in range(ncol)}
    keep = set(spec.get("keepOrder", []))
    if spec.get("order") != "fixed":
        idx = {}

        def reindex():
            for c in range(ncol):
                for i, n in enumerate(colnodes[c]):
                    idx[n["id"]] = i
        reindex()
        for sweep in range(6):
            fwd = sweep % 2 == 0
            for c in (range(1, ncol) if fwd else range(ncol - 2, -1, -1)):
                if c in keep:
                    continue

                def bary(n, fwd=fwd):
                    ls, other = (inn.get(n["id"], []), "from") if fwd else (out.get(n["id"], []), "to")
                    tot = sum(x["value"] for x in ls)
                    return sum(idx[x[other]] * x["value"] for x in ls) / tot if tot else idx[n["id"]]
                colnodes[c].sort(key=bary)
                reindex()
    pad = 12
    k = min((ph - pad * (len(colnodes[c]) - 1)) / max(1, sum(val[n["id"]] for n in colnodes[c])) for c in range(ncol) if colnodes[c])
    xpos = lambda c: lm + c * ((Wn - lm - rm - nw) / max(1, ncol - 1))
    col_of = {n["id"]: n.get("col", 0) for n in nodes}
    y = {}
    for c in range(ncol):
        tot = sum(val[n["id"]] * k for n in colnodes[c]) + pad * (len(colnodes[c]) - 1)
        yy = top + (ph - tot) / 2
        for n in colnodes[c]:
            y[n["id"]] = yy
            yy += val[n["id"]] * k + pad
    sy, ty = {}, {}
    for nid, ls in out.items():
        off = 0
        for ln in sorted(ls, key=lambda z: y[z["to"]]):
            sy[id(ln)] = y[nid] + off
            off += ln["value"] * k
    for nid, ls in inn.items():
        off = 0
        for ln in sorted(ls, key=lambda z: y[z["from"]]):
            ty[id(ln)] = y[nid] + off
            off += ln["value"] * k
    notes = spec.get("notes", [])
    H = top + ph + 24 + 17 * len(notes) + 10
    o = _open(Wn, H, spec)
    lab = {n["id"]: n.get("label", n["id"]) for n in nodes}
    kind = {n["id"]: n.get("kind", "process") for n in nodes}
    ncolor = {n["id"]: n.get("color") or _kc(n.get("kind", "process"), spec)[2] for n in nodes}
    hl = {n["id"] for n in nodes if n.get("highlight")}
    mode = spec.get("colorBy") or ("highlight" if hl else "source")
    unit = spec.get("unit", "")

    def paint(ln):
        if ln.get("color"):
            return ln["color"], 0.42, 1
        if mode == "target":
            return ncolor[ln["to"]], 0.40, 1
        if mode == "highlight":
            on = ln["to"] if ln["to"] in hl else (ln["from"] if ln["from"] in hl else None)
            return (ncolor[on], 0.50, 2) if on else ("#4a5566", 0.30, 0)
        return ncolor[ln["from"]], 0.32, 1
    for ln in sorted(links, key=lambda z: paint(z)[2]):            # neutral first, highlighted on top
        x0 = xpos(col_of[ln["from"]]) + nw
        x1 = xpos(col_of[ln["to"]])
        h = ln["value"] * k
        y0, y1 = sy[id(ln)], ty[id(ln)]
        xm = (x0 + x1) / 2
        col, op, _ = paint(ln)
        d = (f"M{F(x0)} {F(y0)}C{F(xm)} {F(y0)} {F(xm)} {F(y1)} {F(x1)} {F(y1)}L{F(x1)} {F(y1 + h)}"
             f"C{F(xm)} {F(y1 + h)} {F(xm)} {F(y0 + h)} {F(x0)} {F(y0 + h)}Z")
        o.append(f'<path class="e e-flow" data-from="{E(ln["from"])}" data-to="{E(ln["to"])}" d="{d}" fill="{col}" fill-opacity="{op}" stroke="{D.BG}" stroke-width="1" '
                 f'data-tip="{E(lab[ln["from"]])} \u2192 {E(lab[ln["to"]])}: {_num(ln["value"], spec)} {E(unit)}"/>')
        o.append(f'<path class="fl" data-w="{F(h)}" data-from="{E(ln["from"])}" data-to="{E(ln["to"])}" d="M{F(x0)} {F(y0 + h / 2)}C{F(xm)} {F(y0 + h / 2)} {F(xm)} {F(y1 + h / 2)} {F(x1)} {F(y1 + h / 2)}" fill="none" stroke="none"/>')
    for n in nodes:
        c = n.get("col", 0)
        x, yy, h = xpos(c), y[n["id"]], max(2, val[n["id"]] * k)
        t = f'{n.get("label", n["id"])}'
        v = _num(val[n["id"]], spec)
        if c == 0:
            tx, anc = x - 8, "end"
        else:
            tx, anc = x + nw + 8, "start"
        tw = D._tw(t, 12, 600) + D._tw(" " + v, 12) + 4
        bg = "" if c in (0, ncol - 1) else f'<rect x="{F(tx - 4)}" y="{F(yy + h / 2 - 11)}" width="{F(tw + 8)}" height="18" rx="5" fill="{D.BG}" fill-opacity="0.9"/>'
        o.append(f'<g class="n k-{n.get("kind", "process")}" data-id="{E(n["id"])}" data-seq="{c}" tabindex="0"{_at(n)}>'
                 f'<rect x="{F(x)}" y="{F(yy)}" width="{nw}" height="{F(h)}" rx="3" fill="{ncolor[n["id"]]}"/>{bg}'
                 f'<text class="lb" x="{F(tx)}" y="{F(yy + h / 2 + 4)}" text-anchor="{anc}" font-size="12" font-weight="600" fill="{D.INK}">{E(t)} '
                 f'<tspan font-weight="400" fill="{D.INK2}">{v}</tspan></text></g>')
    _notes(o, notes, top + ph + 22)
    o.append('</svg>')
    return "".join(o)


# ------------------------------------------------------------------ progress + RAG
def _rag_icon(x, y, k):
    col = STATUS[k][0]
    if k == "g":
        return (f'<circle cx="{F(x)}" cy="{F(y)}" r="7" fill="{col}"/><path d="M{F(x - 3.4)} {F(y)}l2.4 2.4l4.4-4.8" fill="none" stroke="#0b0d0e" stroke-width="1.8" '
                f'stroke-linecap="round" stroke-linejoin="round"/>')
    if k == "a":
        return (f'<path d="M{F(x)} {F(y - 7.5)}L{F(x + 7.5)} {F(y + 6)}H{F(x - 7.5)}Z" fill="{col}" stroke-linejoin="round"/>'
                f'<path d="M{F(x)} {F(y - 2.5)}v4" stroke="#0b0d0e" stroke-width="1.8" stroke-linecap="round"/><circle cx="{F(x)}" cy="{F(y + 3.6)}" r="1" fill="#0b0d0e"/>')
    if k == "r":
        p = " ".join(f"{F(x + 7.4 * math.cos(math.radians(22.5 + 45 * i)))},{F(y + 7.4 * math.sin(math.radians(22.5 + 45 * i)))}" for i in range(8))
        return (f'<polygon points="{p}" fill="{col}"/><path d="M{F(x - 2.8)} {F(y - 2.8)}l5.6 5.6M{F(x + 2.8)} {F(y - 2.8)}l-5.6 5.6" stroke="#fff" '
                f'stroke-width="1.8" stroke-linecap="round"/>')
    return f'<circle cx="{F(x)}" cy="{F(y)}" r="6.5" fill="none" stroke="{col}" stroke-width="1.6"/><path d="M{F(x - 3)} {F(y)}h6" stroke="{col}" stroke-width="1.6"/>'


def progress(spec, W=None):
    items = spec["items"]
    pt = _pt(spec)
    Wn = W or spec.get("width", 1160)
    lw = spec.get("labelWidth", 380 if Wn >= 900 else 250)
    rw = 270 if Wn >= 900 else 210
    bx0, bx1 = 24 + lw, Wn - 24 - rw
    top, rh = _top(spec) + 6, 46
    notes = spec.get("notes", [])
    H = top + rh * len(items) + 36 + 17 * (len(notes) + bool(spec.get("rule"))) + 8
    o = _open(Wn, H, spec)
    cpl = int((lw - 80) / 6.5)
    for i, it in enumerate(items):
        y = top + i * rh
        tot = max(1, it.get("total", 1))
        done, doing = it.get("done", 0), it.get("doing", 0)
        rag = it.get("rag", "n")
        lab = it["label"] if len(it["label"]) <= cpl else it["label"][: cpl - 1].rstrip() + "…"
        o.append(f'<g class="n" data-id="{E(it.get("id", f"p{i}"))}"{_at(it, i)} tabindex="0">'
                 f'<rect x="14" y="{F(y)}" width="{F(Wn - 28)}" height="{F(rh - 6)}" rx="8" fill="#ffffff" fill-opacity="{0.035 if i % 2 == 0 else 0.012}"/>'
                 f'<text class="tg" x="24" y="{F(y + 17)}" font-size="12" font-weight="700" fill="{D.INK2}">{E(it.get("tag", ""))}</text>'
                 f'<text class="lb" x="{F(24 + (74 if it.get("tag") else 0))}" y="{F(y + 17)}" font-size="12.5" font-weight="600" fill="{D.INK}">{E(lab)}</text>')
        if it.get("sub"):
            o.append(f'<text class="sb" x="24" y="{F(y + 33)}" font-size="12" fill="{D.INK2}">{E(it["sub"][: int((lw - 20) / 6)])}</text>')
        bw = bx1 - bx0
        o.append(f'<rect x="{F(bx0)}" y="{F(y + 14)}" width="{F(bw)}" height="12" rx="4" fill="{TRACK}"/>')
        segs = [(done, SER[0]), (doing, SER[2])]
        x = bx0
        vis = [(v, c) for v, c in segs if v > 0]
        for j, (v, c) in enumerate(vis):
            w = bw * v / tot - (2 if j < len(vis) - 1 else 0)
            r = 4 if j == len(vis) - 1 else 0
            d = f"M{F(x)} {F(y + 14)}H{F(x + w - r)}Q{F(x + w)} {F(y + 14)} {F(x + w)} {F(y + 14 + r)}V{F(y + 26 - r)}Q{F(x + w)} {F(y + 26)} {F(x + w - r)} {F(y + 26)}H{F(x)}Z"
            o.append(f'<path class="grow" d="{d}" fill="{c}"/>')
            x += w + 2
        cnt = f"{done}/{tot}"
        o.append(f'<text x="{F(bx1 + 14)}" y="{F(y + 24)}" font-size="12.5" font-weight="700" fill="{D.INK}" style="font-variant-numeric:tabular-nums">{cnt}</text>')
        o.append(_rag_icon(bx1 + 80, y + 20, rag))
        o.append(f'<text x="{F(bx1 + 93)}" y="{F(y + 24)}" font-size="12" fill="{D.INK}">{E(STATUS[rag][2 if pt else 1])}</text>')
        if it.get("due"):
            o.append(f'<text x="{F(Wn - 24)}" y="{F(y + 24)}" text-anchor="end" font-size="12" fill="{D.INK2}">{E(it["due"])}</text>')
        o.append('</g>')
    ly = top + rh * len(items) + 22
    x = _legend(o, [(_tx(spec, "done", "feito"), SER[0], "sq"), (_tx(spec, "in progress", "em andamento"), SER[2], "sq")], ly)
    for k in ("g", "a", "r", "n"):
        o.append(_rag_icon(x + 7, ly - 4, k) + f'<text x="{F(x + 18)}" y="{F(ly)}" font-size="12" fill="{D.INK2}">{E(STATUS[k][2 if pt else 1])}</text>')
        x += 18 + D._tw(STATUS[k][2 if pt else 1], 12) + 16
    yy = ly + 20
    if spec.get("rule"):
        yy = _notes(o, [spec["rule"]], yy)
    _notes(o, notes, yy)
    o.append('</svg>')
    return "".join(o)


# ------------------------------------------------------------------ radial (stakeholder / ego network)
def radial(spec, W=None):
    c, nodes = spec["center"], spec["nodes"]
    edges = spec.get("edges") or [{"from": c["id"], "to": n["id"], "label": n.get("rel", ""), "kind": n.get("edge", "data")} for n in nodes]
    Wn = W or spec.get("width", 1160)
    top = _top(spec)
    bw, bh = 188, 54
    rings = sorted({n.get("ring", 1) for n in nodes})
    nr = max(rings)
    RX, RY = (Wn - 48 - bw) / 2, spec.get("ry", 230)
    cx, cy = Wn / 2, top + 16 + RY + bh / 2
    pos = {c["id"]: (cx, cy)}
    for ring in rings:
        mem = [n for n in nodes if n.get("ring", 1) == ring]
        fr = (0.72 if ring == 1 and nr > 1 else 1) if nr > 1 else 0.8
        for i, n in enumerate(mem):
            ang = -math.pi / 2 + 2 * math.pi * i / len(mem) + (math.pi / len(mem) if ring % 2 == 0 else 0)
            pos[n["id"]] = (cx + RX * fr * math.cos(ang), cy + RY * fr * math.sin(ang))
    notes = spec.get("notes", [])
    H = cy + RY + bh / 2 + 22 + 24 + 17 * len(notes) + 8
    o = _open(Wn, H, spec)
    for ring in rings:
        fr = (0.72 if ring == 1 and nr > 1 else 1) if nr > 1 else 0.8
        o.append(f'<ellipse cx="{F(cx)}" cy="{F(cy)}" rx="{F(RX * fr)}" ry="{F(RY * fr)}" fill="none" stroke="{D.FRAME}" stroke-dasharray="3 6"/>')
    labs = []
    for e in edges:
        if e["from"] not in pos or e["to"] not in pos:
            continue
        (x1, y1), (x2, y2) = pos[e["from"]], pos[e["to"]]
        ek = e.get("kind", "data")
        o.append(f'<line class="e e-{ek}" data-from="{E(e["from"])}" data-to="{E(e["to"])}" x1="{F(x1)}" y1="{F(y1)}" x2="{F(x2)}" y2="{F(y2)}" '
                 f'stroke="{D.EDGES.get(ek, D.EDGES["data"])[2]}" stroke-width="1.6"' + (f' stroke-dasharray="{D.EDGES[ek][1]}"' if D.EDGES.get(ek, ("", ""))[1] else "") + '/>')
        if e.get("label"):
            def cut(xa, ya, xb, yb, w, h):
                dx, dy = xb - xa, yb - ya
                t = min((w / 2) / abs(dx) if dx else 1e9, (h / 2) / abs(dy) if dy else 1e9)
                return xa + dx * t, ya + dy * t
            big = e["from"] == c["id"]
            sx, sy = cut(x1, y1, x2, y2, bw + 24 if big else bw, bh + 10 if big else bh)
            ex, ey = cut(x2, y2, x1, y1, bw, bh)
            ln_ = D._wrap(e["label"], 24, 2)
            lw_, lh_ = max(D._tw(t, 12) for t in ln_) + 10, 15 * len(ln_) + 5
            cards = [(pos[k][0] - (bw + 24 if k == c["id"] else bw) / 2 - 3, pos[k][1] - (bh + 10 if k == c["id"] else bh) / 2 - 3,
                      pos[k][0] + (bw + 24 if k == c["id"] else bw) / 2 + 3, pos[k][1] + (bh + 10 if k == c["id"] else bh) / 2 + 3) for k in pos]
            best = None
            for t in (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8):
                lx_, ly_ = sx + (ex - sx) * t, sy + (ey - sy) * t
                bb = (lx_ - lw_ / 2, ly_ - lh_ / 2, lx_ + lw_ / 2, ly_ + lh_ / 2)
                n_hit = sum(1 for q in cards + [z[3] for z in labs] if not (bb[2] < q[0] or bb[0] > q[2] or bb[3] < q[1] or bb[1] > q[3]))
                if best is None or n_hit < best[0]:
                    best = (n_hit, lx_, ly_, bb)
                if n_hit == 0:
                    break
            labs.append((best[1], best[2], e, best[3]))
    for n in [c] + nodes:
        x, y = pos[n["id"]]
        big = n is c
        w, h = (bw + 24, bh + 10) if big else (bw, bh)
        kd = n.get("kind", "person")
        lab, fill, stroke = _kc(kd, spec)
        o.append(f'<g class="n k-{kd}" data-id="{E(n["id"])}" data-seq="{0 if big else n.get("ring", 1)}"{_at(n)} tabindex="0">'
                 f'<rect x="{F(x - w / 2)}" y="{F(y - h / 2)}" width="{F(w)}" height="{F(h)}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="{2.4 if big else 1.3}"/>'
                 f'<text class="lb" x="{F(x)}" y="{F(y - (3 if n.get("sub") else -4))}" text-anchor="middle" font-size="{13.5 if big else 12.5}" font-weight="650" fill="{D.INK}">{E(n.get("label", n["id"]))}</text>'
                 + (f'<text class="sb" x="{F(x)}" y="{F(y + 14)}" text-anchor="middle" font-size="12" fill="{D.INK2}">{E(n["sub"][: int(w / 6.2)])}</text>' if n.get("sub") else "")
                 + '</g>')
    for x, y, e, _bb in labs:
        ln = D._wrap(e["label"], 24, 2)
        w = max(D._tw(t, 12) for t in ln) + 10
        o.append(f'<g class="el" data-from="{E(e["from"])}" data-to="{E(e["to"])}"><rect x="{F(x - w / 2)}" y="{F(y - 10 - 7.5 * (len(ln) - 1))}" width="{F(w)}" '
                 f'height="{F(15 * len(ln) + 5)}" rx="5" fill="{D.BG}" fill-opacity="0.92"/>'
                 + "".join(f'<text x="{F(x)}" y="{F(y + 2 - 7.5 * (len(ln) - 1) + 15 * i)}" text-anchor="middle" font-size="12" fill="{D.INK2}">{E(t)}</text>' for i, t in enumerate(ln))
                 + '</g>')
    kinds = list(dict.fromkeys([c.get("kind", "person")] + [n.get("kind", "person") for n in nodes]))
    _legend(o, [(_klab(k, spec), _kc(k, spec)[2], "sq") for k in kinds], cy + RY + bh / 2 + 30)
    _notes(o, notes, cy + RY + bh / 2 + 50)
    o.append('</svg>')
    return "".join(o)


# ------------------------------------------------------------------ state machine / lifecycle
def state(spec, W=None):
    ss, ts = spec["states"], spec.get("transitions", [])
    Wn = W or spec.get("width", 1160)
    top = _top(spec)
    ncol = max(s.get("col", 0) for s in ss) + 1
    nrow = max(s.get("row", 0) for s in ss) + 1
    mx = 64
    cw = (Wn - 48 - 2 * mx) / ncol
    rg = spec.get("rowGap", 126)
    bw, bh = min(208, cw - 64), 50
    if any(len(t.get("label", "")) > 14 for t in ts) and cw - 150 >= 150:
        bw = min(bw, cw - 150)                      # room between states for a transition label that sits clear of its arrow
    lmax = max(10, int((cw - bw - 22) / 6.7))       # characters of a label line that fit between two neighbouring states
    C = {s["id"]: (24 + mx + cw * (s.get("col", 0) + 0.5), top + 46 + bh / 2 + rg * s.get("row", 0)) for s in ss}
    notes = spec.get("notes", [])
    H = top + 46 + rg * (nrow - 1) + bh + 46 + 22 + 17 * len(notes) + 8
    o = _open(Wn, H, spec)

    def clip(a, b):
        (x1, y1), (x2, y2) = C[a], C[b]
        dx, dy = x2 - x1, y2 - y1
        if not dx and not dy:
            return x1, y1
        t = min((bw / 2) / abs(dx) if dx else 1e9, (bh / 2) / abs(dy) if dy else 1e9)
        return x1 + dx * t, y1 + dy * t
    pairs = {(t["from"], t["to"]) for t in ts}
    labs = []
    for t in ts:
        a, b = t["from"], t["to"]
        ek = t.get("kind", "data")
        colr = D.EDGES.get(ek, D.EDGES["data"])[2]
        dash = D.EDGES.get(ek, ("", ""))[1]
        if a == b:
            x, y = C[a]
            d = f"M{F(x - 22)} {F(y - bh / 2)}C{F(x - 48)} {F(y - bh / 2 - 56)} {F(x + 48)} {F(y - bh / 2 - 56)} {F(x + 22)} {F(y - bh / 2)}"
            lx, ly = x, y - bh / 2 - 48
        else:
            (x1, y1), (x2, y2) = clip(a, b), clip(b, a)
            if (b, a) in pairs:
                nx, ny = -(y2 - y1), x2 - x1
                L = math.hypot(nx, ny) or 1
                nx, ny = nx / L, ny / L
                off = 10
                x1, y1, x2, y2 = x1 + nx * off, y1 + ny * off, x2 + nx * off, y2 + ny * off
                qx, qy = (x1 + x2) / 2 + nx * 22, (y1 + y2) / 2 + ny * 22
                d = f"M{F(x1)} {F(y1)}Q{F(qx)} {F(qy)} {F(x2)} {F(y2)}"
                lw_ = max(D._tw(z, 12) for z in D._wrap(t.get("label", "") or " ", 26, 2)) + 10
                push = 16 + abs(nx) * lw_ / 2 + abs(ny) * 10
                lx, ly = (x1 + x2) / 2 + nx * push, (y1 + y2) / 2 + ny * push
            else:
                d = f"M{F(x1)} {F(y1)}L{F(x2)} {F(y2)}"
                # the label sits beside its arrow, never on it: pushed off the line by half its own size
                ln_ = D._wrap(t.get("label", "") or " ", lmax if abs(y2 - y1) < 4 else 26, 3)
                lw_, lh_ = max(D._tw(z, 12) for z in ln_) + 10, 15 * len(ln_) + 5
                nx, ny = (y2 - y1), -(x2 - x1)
                L = math.hypot(nx, ny) or 1
                nx, ny = nx / L, ny / L
                if ny > 0 or (ny == 0 and nx < 0):
                    nx, ny = -nx, -ny               # above a horizontal arrow, to the right of a vertical one
                push = 6 + abs(nx) * lw_ / 2 + abs(ny) * lh_ / 2
                lx, ly = (x1 + x2) / 2 + nx * push, (y1 + y2) / 2 + ny * push
        o.append(f'<path class="e e-{ek}" data-from="{E(a)}" data-to="{E(b)}" d="{d}" fill="none" stroke="{colr}" stroke-width="1.7"'
                 + (f' stroke-dasharray="{dash}"' if dash else "") + ' marker-end="url(#ah-k)"/>')
        if t.get("label"):
            labs.append((lx, ly, t))
    seq = 0
    for s in ss:
        x, y = C[s["id"]]
        kd = s.get("kind", "process")
        _, fill, stroke = _kc(kd, spec)
        o.append(f'<g class="n k-{kd}" data-id="{E(s["id"])}" data-seq="{s.get("col", 0)}"{_at(s)} tabindex="0">'
                 f'<rect x="{F(x - bw / 2)}" y="{F(y - bh / 2)}" width="{F(bw)}" height="{bh}" rx="{bh / 2}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
                 f'<text class="lb" x="{F(x)}" y="{F(y + (-2 if s.get("sub") else 4.5))}" text-anchor="middle" font-size="12.5" font-weight="650" fill="{D.INK}">{E(s["label"])}</text>'
                 + (f'<text class="sb" x="{F(x)}" y="{F(y + 14)}" text-anchor="middle" font-size="12" fill="{D.INK2}">{E(s["sub"][: int(bw / 6)])}</text>' if s.get("sub") else "")
                 + '</g>')
        if s.get("initial"):
            ix = x - bw / 2 - 40
            o.append(f'<circle cx="{F(ix)}" cy="{F(y)}" r="8" fill="{D.INK}"/><path d="M{F(ix + 9)} {F(y)}H{F(x - bw / 2 - 2)}" stroke="{D.EDGE}" stroke-width="1.7" marker-end="url(#ah-k)"/>')
        if s.get("final"):
            fx = x + bw / 2 + 40
            o.append(f'<path d="M{F(x + bw / 2)} {F(y)}H{F(fx - 12)}" stroke="{D.EDGE}" stroke-width="1.7" marker-end="url(#ah-k)"/>'
                     f'<circle cx="{F(fx)}" cy="{F(y)}" r="10" fill="none" stroke="{D.INK}" stroke-width="1.6"/><circle cx="{F(fx)}" cy="{F(y)}" r="5.5" fill="{D.INK}"/>')
        seq += 1
    for lx, ly, t in labs:                          # (lx, ly) is the centre of the label plate
        a_, b_ = C[t["from"]], C[t["to"]]
        flat = t["from"] != t["to"] and (t["to"], t["from"]) not in pairs and abs(a_[1] - b_[1]) < 4
        ln = D._wrap(t["label"], lmax if flat else 26, 3 if (t["from"], t["to"]) not in pairs or (t["to"], t["from"]) not in pairs else 2)
        w, h = max(D._tw(z, 12) for z in ln) + 10, 15 * len(ln) + 5
        o.append(f'<g class="el" data-from="{E(t["from"])}" data-to="{E(t["to"])}"><rect x="{F(lx - w / 2)}" y="{F(ly - h / 2)}" width="{F(w)}" '
                 f'height="{F(h)}" rx="5" fill="{D.BG}" fill-opacity="0.94"/>'
                 + "".join(f'<text x="{F(lx)}" y="{F(ly - h / 2 + 14 + 15 * i)}" text-anchor="middle" font-size="12" fill="{D.INK}">{E(z)}</text>' for i, z in enumerate(ln))
                 + '</g>')
    ek = list(dict.fromkeys(t.get("kind", "data") for t in ts))
    ly = top + 46 + rg * (nrow - 1) + bh + 40
    _legend(o, [(_klab(k, spec), _kc(k, spec)[2], "sq") for k in dict.fromkeys(s.get("kind", "process") for s in ss)]
            + [(("transição" if _pt(spec) else "transition") if k == "data" else (D.EDGE_PT.get(k, D.EDGES[k][0]) if _pt(spec) else D.EDGES[k][0]), D.EDGES[k][2],
                "dash" if D.EDGES[k][1] else "line") for k in ek if k in D.EDGES], ly)
    _notes(o, notes, ly + 20)
    o.append('</svg>')
    return "".join(o)


KINDS = {"kanban": kanban, "gantt": gantt, "roadmap": roadmap, "quadrant": quadrant, "chart": chart, "heatmap": heatmap,
         "sankey": sankey, "progress": progress, "radial": radial, "state": state}


# ------------------------------------------------------------------ flat nodes/edges for the interactive viewer
def flat_nodes(spec):
    t = spec.get("type")
    pick = lambda it, kind="process": {"id": it.get("id", ""), "label": it.get("label", it.get("id", "")), "sub": it.get("sub", ""),
                                       "kind": it.get("kind", kind), **({"link": it["link"]} if it.get("link") else {})}
    if t == "kanban":
        return [pick(k) for k in spec.get("cards", [])]
    if t == "gantt":
        return [pick(x, "env") for x in spec.get("tasks", [])]
    if t == "roadmap":
        return [pick(x) for x in spec.get("items", [])]
    if t == "quadrant":
        return [pick(p, "risk") for p in spec.get("points", [])]
    if t == "sankey":
        return [pick(n) for n in spec.get("nodes", [])]
    if t == "progress":
        return [pick(x) for x in spec.get("items", [])]
    if t == "radial":
        return [pick(spec["center"], "person")] + [pick(n, "person") for n in spec.get("nodes", [])]
    if t == "state":
        return [pick(s) for s in spec.get("states", [])]
    return []


def flat_edges(spec):
    t = spec.get("type")
    if t == "sankey":
        return [{"from": x["from"], "to": x["to"], "label": str(x["value"])} for x in spec.get("links", [])]
    if t == "radial":
        return [{"from": spec["center"]["id"], "to": n["id"], "label": n.get("rel", "")} for n in spec.get("nodes", [])] + spec.get("edges", [])
    if t == "state":
        return [{"from": x["from"], "to": x["to"], "label": x.get("label", ""), "kind": x.get("kind", "data")} for x in spec.get("transitions", []) if x["from"] != x["to"]]
    if t == "gantt":
        return [{"from": a, "to": b, "kind": "control"} for a, b in spec.get("deps", [])]
    return []


# ------------------------------------------------------------------ Mermaid export for typed specs (second renderer)
def _mq(s):
    return str(s).replace('"', "'").replace("#", "nº").replace(";", ",")


def _mid(s, used=set()):
    return "".join(ch if ch.isalnum() else "_" for ch in str(s))


def mermaid(spec):
    t = spec.get("type")
    title = _mq(spec.get("title", ""))
    if t == "sequence":
        L = ["sequenceDiagram"] + [f'    participant {_mid(p["id"])} as {_mq(p.get("label", p["id"]))}' for p in spec["participants"]]
        frames = {f["first"]: f for f in spec.get("frames", [])}
        ends = {f["last"]: f for f in spec.get("frames", [])}
        for i, m in enumerate(spec["messages"]):
            if i in frames:
                L.append(f'    opt {_mq(frames[i]["label"])}')
            arrow = {"async": "-)", "return": "-->>"}.get(m.get("kind", "sync"), "->>")
            L.append(f'    {_mid(m["from"])}{arrow}{_mid(m["to"])}: {_mq(m.get("label", "")).replace(":", " -")}')
            if i in ends:
                L.append("    end")
        return "\n".join(L)
    if t == "er":
        card = {"1:n": "||--o{", "1:1": "||--||", "0:n": "|o--o{", "n:n": "}o--o{", "1:0n": "||--o{"}
        L = ["erDiagram"]
        for e in spec["entities"]:
            L.append(f'    {_mid(e["id"]).upper()} {{')
            for f in e.get("fields", []):
                L.append(f'        {_mid(f.get("type", "string")) or "string"} {_mid(f["name"])}{" PK" if f.get("pk") else (" FK" if f.get("fk") else "")}')
            L.append("    }")
        for r in spec.get("rels", []):
            L.append(f'    {_mid(r["from"]).upper()} {card.get(r.get("card", "1:n"), "||--o{")} {_mid(r["to"]).upper()} : "{_mq(r.get("label", "has"))}"')
        return "\n".join(L)
    if t == "state":
        L = ["stateDiagram-v2"] + [f'    state "{_mq(s["label"])}" as {_mid(s["id"])}' for s in spec["states"]]
        L += [f'    [*] --> {_mid(s["id"])}' for s in spec["states"] if s.get("initial")]
        L += [f'    {_mid(x["from"])} --> {_mid(x["to"])}' + (f' : {_mq(x["label"]).replace(":", " -")}' if x.get("label") else "") for x in spec.get("transitions", [])]
        L += [f'    {_mid(s["id"])} --> [*]' for s in spec["states"] if s.get("final")]
        return "\n".join(L)
    if t in ("gantt", "timeline"):
        L = ["gantt", f"    title {title}", "    dateFormat YYYY-MM-DD", "    axisFormat %d %b"]
        if t == "gantt":
            groups = spec.get("groups") or [{"id": None, "label": "Plan"}]
            for g in groups:
                ts = [x for x in spec["tasks"] if x.get("group") == g["id"]]
                if not ts:
                    continue
                L.append(f'    section {_mq(g.get("label") or "Plan").replace(":", " -")}')
                for i, x in enumerate(ts):
                    L.append(f'    {_mq((x.get("tag", "") + " " + x["label"]).strip()).replace(":", " -")[:60]} :{_mid(x.get("id", f"t{i}"))}, {x["start"]}, {x["end"]}')
            for i, m in enumerate(spec.get("milestones", [])):
                L.append(f'    {_mq(m["label"]).replace(":", " -")} :milestone, m{i}, {m["date"]}, 0d')
        else:
            for ln in spec["lanes"]:
                L.append(f'    section {_mq(ln["label"]).replace(":", " -")}')
                for i, it in enumerate(x for x in spec["items"] if x["lane"] == ln["id"]):
                    if it.get("milestone") or not it.get("end"):
                        L.append(f'    {_mq(it["label"]).replace(":", " -")} :milestone, {_mid(ln["id"])}{i}, {it["start"]}, 0d')
                    else:
                        L.append(f'    {_mq(it["label"]).replace(":", " -")} :{_mid(ln["id"])}{i}, {it["start"]}, {it["end"]}')
        return "\n".join(L)
    if t == "kanban":
        L = ["kanban"]
        for c in spec["columns"]:
            L.append(f'  {_mid(c["id"])}[{_mq(c["label"])}]')
            for k in [x for x in spec.get("cards", []) if x.get("col") == c["id"]]:
                L.append(f'    {_mid(k.get("id", "c"))}[{_mq((k.get("tag", "") + " " + k.get("label", "")).strip())}]')
        return "\n".join(L)
    if t == "quadrant" and int(spec.get("grid", 2)) == 2:
        xa, ya, cells = spec.get("x", {}), spec.get("y", {}), spec.get("cells", {})
        L = ["quadrantChart", f"    title {title}", f'    x-axis {_mq(xa.get("low", "Low"))} --> {_mq(xa.get("high", "High"))}',
             f'    y-axis {_mq(ya.get("low", "Low"))} --> {_mq(ya.get("high", "High"))}']
        for q, key in (("quadrant-1", "1|1"), ("quadrant-2", "0|1"), ("quadrant-3", "0|0"), ("quadrant-4", "1|0")):
            if cells.get(key):
                L.append(f"    {q} {_mq(cells[key])}")
        for p in spec.get("points", []):
            x = p["x"] if "x" in p else (p["cx"] + 0.5) / 2
            y = p["y"] if "y" in p else (p["cy"] + 0.5) / 2
            L.append(f'    {_mq(p["label"]).replace(":", " -")}: [{min(.98, max(.02, x)):.2f}, {min(.98, max(.02, y)):.2f}]')
        return "\n".join(L)
    if t == "sankey":
        lab = {n["id"]: n.get("label", n["id"]) for n in spec["nodes"]}
        q = lambda s: f'"{_mq(s)}"' if "," in str(s) else _mq(s)
        return "\n".join(["sankey-beta", ""] + [f'{q(lab[x["from"]])},{q(lab[x["to"]])},{x["value"]}' for x in spec["links"]])
    if t == "chart":
        if spec.get("mode") == "donut":
            return "\n".join([f"pie title {title}"] + [f'    "{_mq(a)}" : {v}' for a, v in zip(spec["x"], spec["series"][0]["values"])])
        if any(v is None for s in spec["series"] for v in s["values"]):
            return "%% xychart cannot draw gaps (future values); use target page or svg"
        vals = [v for s in spec["series"] for v in s["values"]]
        L = ["xychart-beta", f'    title "{title}"', "    x-axis [" + ", ".join(f'"{_mq(x)}"' for x in spec["x"]) + "]",
             f'    y-axis "{_mq(spec.get("y", {}).get("label", ""))}" 0 --> {_ticks(max(vals))[-1]}']
        kind = "bar" if spec.get("mode") == "bar" else "line"
        L += [f"    {kind} [" + ", ".join(str(v) for v in s["values"]) + "]" for s in spec["series"]]
        return "\n".join(L)
    if t == "tree":
        L = ["flowchart TD"] + [f'    {_mid(n["id"])}["{_mq(n.get("label", n["id"]))}"]' for n in spec["nodes"]]
        L += [f'    {_mid(n["parent"])} --> {_mid(n["id"])}' for n in spec["nodes"] if n.get("parent")]
        return "\n".join(L)
    if t == "radial":
        c = spec["center"]
        L = ["flowchart LR", f'    {_mid(c["id"])}(["{_mq(c["label"])}"])'] + [f'    {_mid(n["id"])}["{_mq(n["label"])}"]' for n in spec["nodes"]]
        L += [f'    {_mid(c["id"])} -- "{_mq(n.get("rel", ""))}" --> {_mid(n["id"])}' if n.get("rel") else f'    {_mid(c["id"])} --> {_mid(n["id"])}' for n in spec["nodes"]]
        return "\n".join(L)
    from . import diagram_biz as BZ
    if t in BZ.KINDS:
        return BZ.mermaid(spec)
    return f"%% type {t}: no Mermaid equivalent; use target page or svg"
