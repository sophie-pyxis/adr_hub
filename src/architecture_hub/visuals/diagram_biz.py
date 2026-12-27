"""diagram_biz.py - business and executive visualizers for this engine (presentation-style, Docs-safe SVG).

type        spec keys                                                                   use it for
kpis        items[label,value,unit,delta,good,spark[],note]                             headline numbers (stat tiles)
bullet      rows[label,value,target,ranges[a,b,c],max,unit,note]                        KPI vs target
waterfall   steps[label,value,total]                                                    bridges: start -> changes -> end
decision    criteria[name,weight], options[name,scores[0..4],note,chosen], scale        decision matrix (Harvey balls / weights)
funnel      stages[label,value,note]                                                    conversion, pipeline drop-off
pyramid     levels[label,sub] (top first)                                               hierarchy, precedence, priorities
cycle       steps[label,sub], center                                                    loops, flywheels, PDCA
chevrons    steps[label,sub,kind]                                                       value chain, high-level process
venn        sets[label,sub] (2-3), overlaps{"ab": text,...}                             overlaps, shared ownership
fishbone    effect, categories[label,causes[]]                                          root cause (Ishikawa)
iceberg     above[], below[], waterline                                                 visible vs hidden work
staircase   steps[label,sub], markers[at,label]                                         maturity, stage gates, "you are here"
compare     columns[title,items[],kind], arrow                                          before/after, as-is/to-be
canvas      layout swot|bmc|grid, cells[title,items[],kind]                             SWOT, business model canvas, 2x2 texts
options     options[title,summary,points[],needs,owner,recommended]                     options side by side for a decision
mindmap     center, branches[label,children[]]                                          topic maps, glossaries, scoping
"""
from __future__ import annotations

import math

from . import diagram as D
from . import diagram_pm as P

F, E, SER, STATUS = P.F, P.E, P.SER, P.STATUS


def _w(spec, W, d=1160):
    return W or spec.get("width", d)


def _txt(o, x, y, s, fs=12, fill=None, w=None, anchor="start", cls="lb", maxc=None, lines=2, lh=None):
    """wrapped text block; returns the y after the last line"""
    fs = max(12, fs)   # our rule: no label under 12 px
    fill = fill or D.INK
    lh = lh or fs * 1.3
    wt = 600 if cls == "lb" else 400
    if w:
        rows = D._wrapw(str(s), w, fs, wt, lines)
    else:
        rows = D._wrapw(str(s), (maxc or 40) * fs * 0.56, fs, wt, lines)
    for i, ln in enumerate(rows):
        o.append(f'<text class="{cls}" x="{F(x)}" y="{F(y + i * lh)}" text-anchor="{anchor}" font-size="{fs}"'
                 + (' font-weight="600"' if cls == "lb" else "") + f' fill="{fill}">{E(ln)}</text>')
    return y + lh * max(1, len(rows))


def _close(o, spec, y):
    P._notes(o, spec.get("notes"), y)
    o.append('</svg>')
    return "".join(o)


def _H(y, spec):
    return y + 17 * len(spec.get("notes", [])) + 12


# ------------------------------------------------------------------ KPI tiles
def kpis(spec, W=None):
    it = spec["items"]
    Wn = _w(spec, W)
    per = min(len(it), spec.get("perRow", 4))
    number = max(D._tw(str(x["value"]), 34, 700) + D._tw(f' {x.get("unit") or ""}', 15, 500) for x in it)
    Wn = max(Wn, 48 + 14 * (per - 1) + per * max(number + 34, 150))
    gap, top = 14, P._top(spec)
    tw = (Wn - 48 - gap * (per - 1)) / per
    th = 128 if any(i.get("spark") for i in it) else 106
    rows = math.ceil(len(it) / per)
    H = _H(top + rows * (th + gap) + 4, spec)
    o = P._open(Wn, H, spec)
    for i, k in enumerate(it):
        x, y = 24 + (i % per) * (tw + gap), top + (i // per) * (th + gap)
        tone = {"good": STATUS["g"][0], "bad": STATUS["r"][0], "watch": STATUS["a"][0]}.get(k.get("tone", ""), None)
        o.append(f'<g class="n" data-id="k{i}" data-seq="{i}"{P._at(k)} tabindex="0"><rect x="{F(x)}" y="{F(y)}" width="{F(tw)}" height="{th}" rx="14" '
                 f'fill="#ffffff" fill-opacity="0.04" stroke="{tone or D.FRAME}" stroke-opacity="{0.9 if tone else 0.7}"/>')
        o.append(f'<text class="sb" x="{F(x + 16)}" y="{F(y + 24)}" font-size="12" fill="{D.INK2}">{E(D._fit(k["label"], tw - 32, 12))}</text>'
                 f'<text x="{F(x + 16)}" y="{F(y + 62)}" font-size="34" font-weight="700" fill="{D.INK}">{E(str(k["value"]))}'
                 + (f'<tspan font-size="15" font-weight="500" fill="{D.INK2}"> {E(k["unit"])}</tspan>' if k.get("unit") else "") + '</text>')
        if k.get("delta"):
            up = str(k["delta"]).strip().startswith(("+", "\u25b2"))
            col = (STATUS["g"][0] if k.get("good", up) else STATUS["r"][0])
            arrow = "\u25b2" if up else "\u25bc"
            delta = str(k["delta"]).lstrip("+-\u25b2\u25bc ")
            o.append(f'<text x="{F(x + 16)}" y="{F(y + 86)}" font-size="12" font-weight="650" fill="{col}">{arrow} {E(delta)}'
                     + (f'<tspan fill="{D.INK2}" font-weight="400"> {E(k.get("note", ""))}</tspan>' if k.get("note") else "") + '</text>')
        elif k.get("note"):
            o.append(f'<text class="sb" x="{F(x + 16)}" y="{F(y + 86)}" font-size="12" fill="{D.INK2}">{E(D._fit(k["note"], tw - 32, 12))}</text>')
        if k.get("spark"):
            v = k["spark"]
            lo, hi = min(v), max(v) or 1
            sx0, sx1, sy0, sy1 = x + 16, x + tw - 16, y + th - 12, y + th - 34
            pts = " ".join(f"{F(sx0 + (sx1 - sx0) * j / max(1, len(v) - 1))},{F(sy0 - (sy0 - sy1) * ((vv - lo) / ((hi - lo) or 1)))}" for j, vv in enumerate(v))
            o.append(f'<polyline class="draw" pathLength="1" points="{pts}" fill="none" stroke="{SER[0]}" stroke-width="2" stroke-linejoin="round"/>')
        o.append('</g>')
    return _close(o, spec, top + rows * (th + gap) + 10)


# ------------------------------------------------------------------ bullet chart (KPI vs target)
def bullet(spec, W=None):
    rows = spec["rows"]
    Wn = _w(spec, W)
    top, rh = P._top(spec) + 6, 54
    lw = spec.get("labelWidth", 300 if Wn >= 900 else 200)
    x0, x1 = 24 + lw, Wn - 24 - 70
    H = _H(top + rh * len(rows) + 30, spec)
    o = P._open(Wn, H, spec)
    for i, r in enumerate(rows):
        y = top + i * rh
        mx = r.get("max") or max([r["value"], r.get("target", 0)] + list(r.get("ranges", []))) * 1.1
        X = lambda v: x0 + (x1 - x0) * min(1, v / mx)
        _txt(o, 24, y + 18, r["label"], 12.5, w=lw - 12, lines=1)
        if r.get("note"):
            _txt(o, 24, y + 34, r["note"], 11, D.INK2, w=lw - 12, cls="sb", lines=1)
        shades = ["#2a3441", "#222b36", "#1a222b"]
        prev = 0
        for j, rr in enumerate(sorted(r.get("ranges", [mx]))):
            o.append(f'<rect x="{F(X(prev))}" y="{F(y + 6)}" width="{F(max(0, X(rr) - X(prev)))}" height="28" fill="{shades[j % 3]}"/>')
            prev = rr
        o.append(f'<g class="n" data-id="b{i}" data-seq="{i}" data-tip="{E(r["label"])}: {P._num(r["value"], spec)}{(" " + r["unit"]) if r.get("unit") else ""}'
                 + (f' · {P._tx(spec, "target", "meta")} {P._num(r["target"], spec)}' if r.get("target") is not None else "") + '">'
                 f'<rect class="grow" x="{F(x0)}" y="{F(y + 14)}" width="{F(X(r["value"]) - x0)}" height="12" rx="2" fill="{SER[0]}"/></g>')
        if r.get("target") is not None:
            tx = X(r["target"])
            o.append(f'<line x1="{F(tx)}" y1="{F(y + 4)}" x2="{F(tx)}" y2="{F(y + 36)}" stroke="{D.INK}" stroke-width="2.5"/>')
        o.append(f'<text x="{F(x1 + 10)}" y="{F(y + 25)}" font-size="13" font-weight="700" fill="{D.INK}">{P._num(r["value"], spec)}'
                 + (f'<tspan font-size="12" font-weight="400" fill="{D.INK2}"> {E(r["unit"])}</tspan>' if r.get("unit") else "") + '</text>')
    ly = top + rh * len(rows) + 14
    P._legend(o, [(P._tx(spec, "actual", "atual"), SER[0], "sq"), (P._tx(spec, "target", "meta"), D.INK, "line"),
                  (P._tx(spec, "bands: poor / ok / good", "faixas: fraco / ok / bom"), "#2a3441", "sq")], ly)
    return _close(o, spec, ly + 20)


# ------------------------------------------------------------------ waterfall (bridge)
def waterfall(spec, W=None):
    st = spec["steps"]
    Wn = _w(spec, W)
    top = P._top(spec) + 12
    ph = spec.get("height", 260)
    px0, px1 = 64, Wn - 24
    n = len(st)
    band = (px1 - px0) / n
    run, bars = 0, []
    for s in st:
        if s.get("total"):
            bars.append((0, s["value"] if s.get("value") is not None else run, s))
            run = bars[-1][1]
        else:
            bars.append((run, run + s["value"], s))
            run += s["value"]
    vmax = max(max(a, b) for a, b, _ in bars)
    tk = P._ticks(vmax)
    Y = lambda v: top + ph - (v / (tk[-1] or 1)) * ph
    H = _H(top + ph + 74, spec)
    o = P._open(Wn, H, spec)
    for t in tk:
        o.append(f'<line x1="{px0}" y1="{F(Y(t))}" x2="{F(px1)}" y2="{F(Y(t))}" stroke="{P.BASE if t == 0 else P.GRID}"/>'
                 f'<text x="{px0 - 8}" y="{F(Y(t) + 4)}" text-anchor="end" font-size="12" fill="{D.INK2}">{P._num(t, spec)}</text>')
    bw = min(44, band * 0.6)
    for i, (a, b, s) in enumerate(bars):
        cx = px0 + band * (i + 0.5)
        col = "#94A3B8" if s.get("total") else (SER[0] if b >= a else SER[1])
        ya, yb = Y(max(a, b)), Y(min(a, b))
        o.append(f'<g class="n" data-id="w{i}" data-seq="{i}" data-tip="{E(s["label"])}: {"" if s.get("total") else ("+" if b >= a else "")}{P._num(b - a if not s.get("total") else b, spec)}">'
                 f'<rect class="grow-y" x="{F(cx - bw / 2)}" y="{F(ya)}" width="{F(bw)}" height="{F(max(1.5, yb - ya))}" rx="3" fill="{col}"/></g>')
        val = (b if s.get("total") else b - a)
        vt = ("" if s.get("total") or val < 0 else "+") + P._num(val, spec)
        o.append(D._ko(cx, ya - 7, vt, 12, "middle", 700, op=1) + f'<text x="{F(cx)}" y="{F(ya - 7)}" text-anchor="middle" font-size="12" font-weight="650" fill="{D.INK}">{vt}</text>')
        _txt(o, cx, top + ph + 18, s["label"], 11, D.INK2, anchor="middle", cls="sb", maxc=max(8, int(band / 6.2)), lines=2, lh=13)
        if i < n - 1:
            nb = bars[i + 1]
            lvl = b if not bars[i + 1][2].get("total") else b
            o.append(f'<line x1="{F(cx + bw / 2)}" y1="{F(Y(lvl))}" x2="{F(cx + band - bw / 2)}" y2="{F(Y(lvl))}" stroke="{D.MUTED}" stroke-dasharray="3 3"/>')
    P._legend(o, [(P._tx(spec, "increase", "aumento"), SER[0], "sq"), (P._tx(spec, "decrease", "redução"), SER[1], "sq"), ("total", "#94A3B8", "sq")], top + ph + 52)
    return _close(o, spec, top + ph + 72)


# ------------------------------------------------------------------ decision matrix (Harvey balls, optional weights)
def _harvey(x, y, q, r=9, col=None):
    col = col or D.INK
    s = [f'<circle cx="{F(x)}" cy="{F(y)}" r="{r}" fill="none" stroke="{col}" stroke-width="1.6"/>']
    if q >= 4:
        s.append(f'<circle cx="{F(x)}" cy="{F(y)}" r="{r}" fill="{col}"/>')
    elif q > 0:
        a = math.radians(-90 + 90 * q)
        large = 1 if q > 2 else 0
        s.append(f'<path d="M{F(x)} {F(y)}L{F(x)} {F(y - r)}A{r} {r} 0 {large} 1 {F(x + r * math.cos(a))} {F(y + r * math.sin(a))}Z" fill="{col}"/>')
    return "".join(s)


def decision(spec, W=None):
    cr, op = spec["criteria"], spec["options"]
    Wn = _w(spec, W)
    Wn = max(Wn, 48 + spec.get("labelWidth", 220) + len(op) * max([110] + [min(D._tw(str(p["name"]), 12.5, 600), 150) + 24 for p in op]))
    top = P._top(spec) + 8
    lw = spec.get("labelWidth", 330 if Wn >= 900 else 220)
    cw = (Wn - 48 - lw) / len(op)
    hh, rh = 58, 40
    weighted = any(c.get("weight") for c in cr)
    H = _H(top + hh + rh * (len(cr) + (1 if weighted else 0)) + 46, spec)
    o = P._open(Wn, H, spec)
    for j, p in enumerate(op):
        x = 24 + lw + cw * j
        chosen = p.get("chosen")
        if chosen:
            o.append(f'<rect x="{F(x + 4)}" y="{F(top)}" width="{F(cw - 8)}" height="{F(hh + rh * (len(cr) + (1 if weighted else 0)) + 4)}" rx="12" '
                     f'fill="{STATUS["g"][0]}" fill-opacity="0.07" stroke="{STATUS["g"][0]}" stroke-width="1.6"/>')
        _txt(o, x + cw / 2, top + 22, p["name"], 12.5, anchor="middle", maxc=int(cw / 7.2), lines=2, lh=15)
        if chosen:
            o.append(f'<text x="{F(x + cw / 2)}" y="{F(top + hh - 6)}" text-anchor="middle" font-size="12" font-weight="700" fill="{STATUS["g"][0]}">'
                     f'{E(chosen if isinstance(chosen, str) else P._tx(spec, "CHOSEN", "ESCOLHIDA"))}</text>')
    for i, c in enumerate(cr):
        y = top + hh + rh * i
        o.append(f'<rect x="14" y="{F(y)}" width="{F(Wn - 28)}" height="{rh}" fill="#ffffff" fill-opacity="{0.035 if i % 2 == 0 else 0}"/>')
        _txt(o, 24, y + 25 - (7 if c.get("why") else 0), c["name"] + (f' (×{c["weight"]})' if c.get("weight") else ""), 12, w=lw - 16, lines=1)
        if c.get("why"):
            _txt(o, 24, y + 31, c["why"], 10.5, D.INK2, w=lw - 16, cls="sb", lines=1)
        for j, p in enumerate(op):
            q = p["scores"][i]
            cx = 24 + lw + cw * (j + 0.5)
            if q is None:
                o.append(f'<text x="{F(cx)}" y="{F(y + 25)}" text-anchor="middle" font-size="12" fill="{D.MUTED}">{P._tx(spec, "n/a", "n/a")}</text>')
                continue
            note = (p.get("notes") or [None] * len(cr))[i]
            o.append(f'<g class="n" data-id="d{i}-{j}" data-seq="{j}" data-tip="{E(p["name"])} · {E(c["name"])}: {q}/4{(" · " + E(note)) if note else ""}">'
                     + _harvey(cx, y + rh / 2, q) + '</g>')
    if weighted:
        y = top + hh + rh * len(cr)
        o.append(f'<line x1="14" y1="{F(y)}" x2="{F(Wn - 14)}" y2="{F(y)}" stroke="{D.FRAME}"/>')
        _txt(o, 24, y + 25, P._tx(spec, "Weighted total", "Total ponderado"), 12.5, w=lw - 16, lines=1)
        tots = [sum((c.get("weight") or 1) * (p["scores"][i] or 0) for i, c in enumerate(cr)) for p in op]
        for j, t in enumerate(tots):
            o.append(f'<text x="{F(24 + lw + cw * (j + 0.5))}" y="{F(y + 26)}" text-anchor="middle" font-size="15" font-weight="700" fill="{D.INK}">{P._num(t, spec)}</text>')
    ly = top + hh + rh * (len(cr) + (1 if weighted else 0)) + 26
    x = 24
    for q, lab in enumerate(spec.get("scale", ["", "", "", "", ""]) if spec.get("scale") else [P._tx(spec, "none", "nada"), "", P._tx(spec, "partly", "em parte"), "", P._tx(spec, "fully", "total")]):
        o.append(_harvey(x + 7, ly - 4, q, 6))
        if lab:
            o.append(f'<text x="{F(x + 17)}" y="{F(ly)}" font-size="12" fill="{D.INK2}">{E(lab)}</text>')
        x += 17 + (D._tw(lab, 12) + 12 if lab else 6)
    return _close(o, spec, ly + 22)


# ------------------------------------------------------------------ funnel
def funnel(spec, W=None):
    st = spec["stages"]
    Wn = _w(spec, W)
    Wn = max(Wn, 560)
    top = P._top(spec) + 8
    sh, gap = 46, 6
    cx = 24 + (Wn - 48) * 0.42
    maxw = (Wn - 48) * 0.74
    vmax = max(s["value"] for s in st) or 1
    H = _H(top + (sh + gap) * len(st) + 16, spec)
    o = P._open(Wn, H, spec)
    for i, s in enumerate(st):
        y = top + i * (sh + gap)
        w1 = max(70, maxw * s["value"] / vmax)
        nxt = st[i + 1]["value"] if i + 1 < len(st) else s["value"] * 0.85
        w2 = max(60, maxw * nxt / vmax) if i + 1 < len(st) else w1 * 0.9
        col = SER[i % len(SER)] if spec.get("colorful") else SER[0]
        op = 0.95 - 0.12 * i
        o.append(f'<g class="n" data-id="f{i}" data-seq="{i}" data-tip="{E(s["label"])}: {P._num(s["value"], spec)}">'
                 f'<path d="M{F(cx - w1 / 2)} {F(y)}H{F(cx + w1 / 2)}L{F(cx + w2 / 2)} {F(y + sh)}H{F(cx - w2 / 2)}Z" fill="{col}" fill-opacity="{max(0.35, op):.2f}"/>'
                 f'<text x="{F(cx)}" y="{F(y + 20)}" text-anchor="middle" font-size="20" font-weight="700" fill="{P.ink_on(col, max(0.35, op))}">{P._num(s["value"], spec)}</text>'
                 f'<text x="{F(cx)}" y="{F(y + 37)}" text-anchor="middle" font-size="12" fill="{P.ink_on(col, max(0.35, op))}">{E(s["label"])}</text></g>')
        tx = cx + maxw / 2 + 22
        if s.get("note"):
            _txt(o, tx, y + 20, s["note"], 11.5, D.INK2, w=Wn - 24 - tx, cls="sb", lines=2, lh=14)
        if i > 0 and st[i - 1]["value"]:
            pct = round(100 * s["value"] / st[i - 1]["value"])
            o.append(f'<text x="{F(cx - maxw / 2 - 18)}" y="{F(y + 6)}" text-anchor="end" font-size="12" font-weight="650" fill="{D.INK2}">{pct}%</text>')
    return _close(o, spec, top + (sh + gap) * len(st) + 14)


# ------------------------------------------------------------------ pyramid
def pyramid(spec, W=None):
    lv = spec["levels"]
    Wn = _w(spec, W)
    top = P._top(spec) + 10
    n = len(lv)
    lh, gap = spec.get("levelHeight", 52), 4
    ph = n * (lh + gap)
    base = min(560, (Wn - 48) * 0.5)
    cx = 24 + base / 2 + 10
    H = _H(top + ph + 10, spec)
    o = P._open(Wn, H, spec)
    for i, l in enumerate(lv):
        y = top + i * (lh + gap)
        wa, wb = base * (i / n), base * ((i + 1) / n)
        col = l.get("color") or (P._kc(l["kind"], spec)[2] if l.get("kind") else SER[0])
        opa = max(0.55, 0.95 - 0.08 * i)
        o.append(f'<g class="n" data-id="p{i}" data-seq="{i}"{P._at(l)} tabindex="0">'
                 f'<path d="M{F(cx - wa / 2)} {F(y)}H{F(cx + wa / 2)}L{F(cx + wb / 2)} {F(y + lh)}H{F(cx - wb / 2)}Z" fill="{col}" fill-opacity="{opa:.2f}"/>'
                 f'<circle cx="{F(cx)}" cy="{F(y + lh / 2)}" r="11" fill="{D.BG}" fill-opacity="0.78"/>'
                 f'<text x="{F(cx)}" y="{F(y + lh / 2 + 4.5)}" text-anchor="middle" font-size="13" font-weight="700" fill="{D.INK}">{i + 1}</text>')
        tx = cx + base / 2 + 30
        o.append(f'<line x1="{F(cx + (wa + wb) / 4 + 4)}" y1="{F(y + lh / 2)}" x2="{F(tx - 8)}" y2="{F(y + lh / 2)}" stroke="{D.FRAME}" stroke-dasharray="2 3"/>')
        yy = _txt(o, tx, y + lh / 2 - (2 if l.get("sub") else -4), l["label"], 13, w=Wn - 24 - tx, lines=1)
        if l.get("sub"):
            _txt(o, tx, y + lh / 2 + 14, l["sub"], 11.5, D.INK2, w=Wn - 24 - tx, cls="sb", lines=1)
        o.append('</g>')
    return _close(o, spec, top + ph + 8)


# ------------------------------------------------------------------ cycle (loop / flywheel)
def cycle(spec, W=None):
    st = spec["steps"]
    Wn = _w(spec, W)
    Wn = max(Wn, 2 * (spec.get("radius", 165) + 196) + 32)
    top = P._top(spec)
    n = len(st)
    R = spec.get("radius", 165)
    bw, bh = 196, 58
    cx, cy = Wn / 2, top + 30 + R + bh
    H = _H(cy + R + bh + 24, spec)
    o = P._open(Wn, H, spec)
    o.append(f'<circle cx="{F(cx)}" cy="{F(cy)}" r="{R}" fill="none" stroke="{D.FRAME}" stroke-width="1.4" stroke-dasharray="3 7"/>')
    if spec.get("center"):
        _txt(o, cx, cy - 2, spec["center"], 15, D.INK, anchor="middle", maxc=22, lines=2, lh=18)
    pos = [(cx + R * 1.55 * math.cos(-math.pi / 2 + 2 * math.pi * i / n), cy + R * math.sin(-math.pi / 2 + 2 * math.pi * i / n)) for i in range(n)]
    for i in range(n):
        a0 = -math.pi / 2 + 2 * math.pi * (i + 0.22) / n
        a1 = -math.pi / 2 + 2 * math.pi * (i + 0.78) / n
        p0 = (cx + R * math.cos(a0), cy + R * math.sin(a0))
        p1 = (cx + R * math.cos(a1), cy + R * math.sin(a1))
        o.append(f'<path class="e e-data" d="M{F(p0[0])} {F(p0[1])}A{R} {R} 0 0 1 {F(p1[0])} {F(p1[1])}" fill="none" stroke="{SER[0]}" stroke-width="2.2" marker-end="url(#ah-k)"/>')
    for i, s in enumerate(st):
        a = -math.pi / 2 + 2 * math.pi * i / n
        x = cx + (R + 0.5 * bw * abs(math.cos(a))) * math.cos(a)
        y = cy + (R + 0.5 * bh * abs(math.sin(a))) * math.sin(a)
        col = P._kc(s.get("kind", "env"), spec)
        o.append(f'<g class="n k-{s.get("kind", "env")}" data-id="c{i}" data-seq="{i}"{P._at(s)} tabindex="0">'
                 f'<rect x="{F(x - bw / 2)}" y="{F(y - bh / 2)}" width="{bw}" height="{bh}" rx="12" fill="{col[1]}" stroke="{col[2]}" stroke-width="1.4"/>'
                 f'<text x="{F(x - bw / 2 + 12)}" y="{F(y - 6)}" font-size="12" font-weight="700" fill="{col[2]}">{i + 1}</text>')
        _txt(o, x - bw / 2 + 28, y - 6, s["label"], 12.5, w=bw - 36, lines=1)
        if s.get("sub"):
            _txt(o, x - bw / 2 + 28, y + 12, s["sub"], 11, D.INK2, w=bw - 36, cls="sb", lines=1)
        o.append('</g>')
    return _close(o, spec, cy + R + bh + 20)


# ------------------------------------------------------------------ chevrons (value chain / phases)
def chevrons(spec, W=None):
    st = spec["steps"]
    Wn = _w(spec, W)
    top = P._top(spec) + 10
    n = len(st)
    ch, tip = 56, 18
    cw = (Wn - 48 + tip * (n - 1) * 0.4) / n
    maxsub = max(len(D._wrap(s.get("sub", ""), int((cw - 10) / 6.2), 4)) for s in st)
    H = _H(top + ch + 18 + 15 * maxsub + 10, spec)
    o = P._open(Wn, H, spec)
    for i, s in enumerate(st):
        x = 24 + i * (cw - tip * 0.4)
        col = P._kc(s.get("kind", "env"), spec)[2] if s.get("kind") else SER[0]
        notch = 0 if i == 0 else tip
        d = f"M{F(x)} {F(top)}H{F(x + cw - tip)}L{F(x + cw)} {F(top + ch / 2)}L{F(x + cw - tip)} {F(top + ch)}H{F(x)}L{F(x + notch)} {F(top + ch / 2)}Z"
        o.append(f'<g class="n" data-id="v{i}" data-seq="{i}"{P._at(s)} tabindex="0"><path d="{d}" fill="{col}" fill-opacity="{0.92 - 0.05 * (i % 2):.2f}" stroke="{D.BG}" stroke-width="2"/>')
        _txt(o, x + notch + (cw - tip - notch) / 2, top + ch / 2 + 5, s["label"], 12.5, P.ink_on(col, 0.92), anchor="middle", maxc=int((cw - tip - notch) / 7), lines=1)
        if s.get("sub"):
            _txt(o, x + notch + 2, top + ch + 20, s["sub"], 11, D.INK2, w=cw - tip, cls="sb", lines=4, lh=15)
        o.append('</g>')
    return _close(o, spec, top + ch + 26 + 15 * maxsub)


# ------------------------------------------------------------------ venn (2-3 sets)
def venn(spec, W=None):
    sets, ov = spec["sets"], spec.get("overlaps", {})
    Wn = _w(spec, W)
    Wn = max(Wn, 620)
    top = P._top(spec)
    r = spec.get("radius", 150)
    cx, cy = Wn / 2, top + 20 + r + (r * 0.5 if len(sets) == 3 else 0)
    if len(sets) == 2:
        c = [(cx - r * 0.55, cy), (cx + r * 0.55, cy)]
    else:
        c = [(cx - r * 0.58, cy - r * 0.33), (cx + r * 0.58, cy - r * 0.33), (cx, cy + r * 0.67)]
    H = _H(max(y for _, y in c) + r + 30, spec)
    o = P._open(Wn, H, spec)
    for i, (s, (x, y)) in enumerate(zip(sets, c)):
        col = s.get("color") or SER[i]
        o.append(f'<g class="n" data-id="s{i}" data-seq="{i}"{P._at(s)}><circle cx="{F(x)}" cy="{F(y)}" r="{r}" fill="{col}" fill-opacity="0.16" stroke="{col}" stroke-width="2"/></g>')
    for i, (s, (x, y)) in enumerate(zip(sets, c)):
        dx, dy = x - cx, y - (sum(p[1] for p in c) / len(c))
        L = math.hypot(dx, dy) or 1
        lx, ly = x + dx / L * r * 0.45, y + dy / L * r * 0.45
        yy = _txt(o, lx, ly - 4, s["label"], 14, anchor="middle", maxc=18, lines=2, lh=17)
        if s.get("sub"):
            _txt(o, lx, yy, s["sub"], 11, D.INK2, anchor="middle", cls="sb", maxc=22, lines=2, lh=13)
    keys = "abc"
    for k, text in ov.items():
        idx = [keys.index(ch) for ch in k]
        mx, my = sum(c[i][0] for i in idx) / len(idx), sum(c[i][1] for i in idx) / len(idx)
        if len(idx) == 2 and len(sets) == 3:
            far = [i for i in range(3) if i not in idx][0]
            mx, my = mx + (mx - c[far][0]) * 0.32, my + (my - c[far][1]) * 0.32
        _txt(o, mx, my, text, 11.5 if len(idx) == 2 else 12, D.INK, anchor="middle", maxc=16 if len(idx) == 2 else 14, lines=3, lh=14)
    return _close(o, spec, max(y for _, y in c) + r + 24)


# ------------------------------------------------------------------ fishbone (Ishikawa)
def fishbone(spec, W=None):
    cats = spec["categories"]
    Wn = _w(spec, W)
    # A figure is never narrower than its words: the page scrolls or scales it, and nothing overlaps.
    half = max(math.ceil(len(cats) / 2), 1)
    word = max([D._tw(str(c["label"]), 12, 700) + 40 for c in cats] + [D._tw(str(x)[:34], 12) + 110 for c in cats for x in c.get("causes", [])] + [164])
    Wn = max(Wn, 34 + 40 + 236 + 40 + half * word)
    top = P._top(spec)
    head_w = 200
    sy = top + 30 + 150
    x0, x1 = 34, Wn - 24 - head_w - 12
    H = _H(sy + 196, spec)
    o = P._open(Wn, H, spec)
    o.append(f'<line x1="{x0}" y1="{F(sy)}" x2="{F(x1 + 6)}" y2="{F(sy)}" stroke="{D.INK2}" stroke-width="3" marker-end="url(#ah-k)"/>')
    o.append(f'<g class="n k-risk" data-id="effect" data-seq="9"><rect x="{F(x1 + 12)}" y="{F(sy - 40)}" width="{head_w}" height="80" rx="12" fill="{P._kc("risk", spec)[1]}" '
             f'stroke="{P._kc("risk", spec)[2]}" stroke-width="1.8"/>')
    _txt(o, x1 + 12 + head_w / 2, sy - 8, spec["effect"], 13, anchor="middle", maxc=24, lines=3, lh=16)
    o.append('</g>')
    k = len(cats)
    per = math.ceil(k / 2)
    span = (x1 - x0 - 40) / per
    for i, c in enumerate(cats):
        up = i % 2 == 0
        j = i // 2
        bx = x0 + 60 + span * (j + 0.6)
        by = sy - 140 if up else sy + 140
        col = SER[i % len(SER)]
        o.append(f'<g class="n" data-id="cat{i}" data-seq="{i}"><line x1="{F(bx)}" y1="{F(by)}" x2="{F(bx + 70)}" y2="{F(sy)}" stroke="{col}" stroke-width="2.2"/>'
                 f'<rect x="{F(bx - 70)}" y="{F(by - (26 if up else -4))}" width="140" height="22" rx="11" fill="{col}" fill-opacity="0.2" stroke="{col}"/>'
                 f'<text x="{F(bx)}" y="{F(by - (11 if up else -19))}" text-anchor="middle" font-size="12" font-weight="700" fill="{D.INK}">{E(c["label"])}</text>')
        for m, cause in enumerate(c.get("causes", [])[:4]):
            t = (m + 1) / (len(c["causes"][:4]) + 1)
            px, py = bx + 70 * t, by + (sy - by) * t
            o.append(f'<line x1="{F(px - 12)}" y1="{F(py)}" x2="{F(px)}" y2="{F(py)}" stroke="{col}" stroke-width="1.2"/>'
                     f'<text class="sb" x="{F(px - 16)}" y="{F(py + 4)}" text-anchor="end" font-size="12" fill="{D.INK2}">{E(cause[:34])}</text>')
        o.append('</g>')
    return _close(o, spec, sy + 190)


# ------------------------------------------------------------------ iceberg
def iceberg(spec, W=None):
    ab, be = spec.get("above", []), spec.get("below", [])
    Wn = _w(spec, W)
    words = [spec.get("aboveTitle", ""), spec.get("belowTitle", ""), "What people see and more", *ab, *be]
    Wn = max(Wn, 540, (254 - 14.4 + 40 + max(D._tw(str(x), 12.5, 700) for x in words)) / 0.7)
    top = P._top(spec)
    wl = top + 40 + 26 * max(2, len(ab))
    bottom = wl + 30 + 24 * max(3, len(be))
    cx = 24 + (Wn - 48) * 0.3
    H = _H(bottom + 20, spec)
    o = P._open(Wn, H, spec)
    o.append(f'<rect x="14" y="{F(wl)}" width="{F(Wn - 28)}" height="{F(bottom - wl + 8)}" rx="10" fill="#0e3d7e" fill-opacity="0.35"/>'
             f'<line x1="14" y1="{F(wl)}" x2="{F(Wn - 14)}" y2="{F(wl)}" stroke="#519ced" stroke-width="1.6" stroke-dasharray="8 6"/>'
             f'<text x="{F(Wn - 24)}" y="{F(wl - 8)}" text-anchor="end" font-size="12" fill="#9dc8f7">{E(spec.get("waterline", P._tx(spec, "waterline", "linha d’água")))}</text>')
    o.append(f'<path d="M{F(cx)} {F(top + 30)}L{F(cx + 90)} {F(wl)}H{F(cx - 80)}Z" fill="#e6edf3" fill-opacity="0.92"/>'
             f'<path d="M{F(cx - 80)} {F(wl)}H{F(cx + 90)}L{F(cx + 190)} {F(wl + (bottom - wl) * 0.55)}L{F(cx + 40)} {F(bottom)}L{F(cx - 150)} {F(wl + (bottom - wl) * 0.6)}Z" fill="#9dc8f7" fill-opacity="0.32" stroke="#9dc8f7" stroke-opacity="0.5"/>')
    tx = cx + 230
    o.append(f'<text class="gl" x="{F(tx)}" y="{F(top + 34)}" font-size="12" font-weight="700" fill="{D.INK}">{E(spec.get("aboveTitle", P._tx(spec, "What people see", "O que se vê")))}</text>')
    for i, a in enumerate(ab):
        o.append(f'<g class="n" data-id="a{i}" data-seq="{i}"><circle cx="{F(tx + 5)}" cy="{F(top + 56 + 26 * i - 4)}" r="3.5" fill="{D.INK}"/>'
                 f'<text x="{F(tx + 16)}" y="{F(top + 56 + 26 * i)}" font-size="12.5" fill="{D.INK}">{E(a)}</text></g>')
    o.append(f'<text class="gl" x="{F(tx)}" y="{F(wl + 28)}" font-size="12" font-weight="700" fill="#9dc8f7">{E(spec.get("belowTitle", P._tx(spec, "What carries it", "O que sustenta")))}</text>')
    for i, b in enumerate(be):
        o.append(f'<g class="n" data-id="b{i}" data-seq="{i + len(ab)}"><circle cx="{F(tx + 5)}" cy="{F(wl + 50 + 24 * i - 4)}" r="3.5" fill="#9dc8f7"/>'
                 f'<text x="{F(tx + 16)}" y="{F(wl + 50 + 24 * i)}" font-size="12.5" fill="{D.INK}">{E(b)}</text></g>')
    return _close(o, spec, bottom + 18)


# ------------------------------------------------------------------ staircase (maturity / stage gates)
def staircase(spec, W=None):
    st, mk = spec["steps"], spec.get("markers", [])
    Wn = _w(spec, W)
    top = P._top(spec) + 14
    n = len(st)
    sw = (Wn - 48) / n
    rise = spec.get("rise", 30)
    lift = max([52 - rise * (n - 1 - m["at"]) for m in mk] + [0])   # room above a step that carries a marker
    base = top + 8 + rise * (n - 1) + lift
    bottom = base + 66                       # every step reaches this line, so even step 1 holds its label
    H = _H(bottom + 50, spec)
    o = P._open(Wn, H, spec)
    for i, s in enumerate(st):
        x, y = 24 + sw * i, base - rise * i
        col = SER[0]
        op = 0.18 + 0.08 * i
        ink = P.ink_on(col, op)
        o.append(f'<g class="n" data-id="st{i}" data-seq="{i}"{P._at(s)} tabindex="0"><rect x="{F(x + 2)}" y="{F(y)}" width="{F(sw - 4)}" height="{F(bottom - y)}" rx="6" '
                 f'fill="{col}" fill-opacity="{op:.2f}" stroke="{col}" stroke-opacity="0.6"/>'
                 f'<text x="{F(x + 12)}" y="{F(y + 20)}" font-size="12" font-weight="700" fill="{ink}">{i + 1}</text>')
        _txt(o, x + 12, y + 40, s["label"], 12, ink, w=sw - 24, lines=2, lh=15)
        if s.get("sub"):
            _txt(o, x + 12, bottom + 18, s["sub"], 10.5, D.INK2, w=sw - 18, cls="sb", lines=2, lh=13)
        o.append('</g>')
    for j, m in enumerate(mk):
        i = m["at"]
        x, y = 24 + sw * (i + 0.5), base - rise * max(0, i) - 14
        tw = D._tw(m["label"], 12, 700)
        o.append(f'<g class="n k-decision" data-id="mk{j}" data-seq="{n + j}"><path d="M{F(x)} {F(y)}l-7 -12h14z" fill="{STATUS["a"][0]}"/>'
                 f'<rect x="{F(x - tw / 2 - 8)}" y="{F(y - 34)}" width="{F(tw + 16)}" height="20" rx="10" fill="{STATUS["a"][0]}"/>'
                 f'<text x="{F(x)}" y="{F(y - 20)}" text-anchor="middle" font-size="12" font-weight="700" fill="#0b0d0e">{E(m["label"])}</text></g>')
    return _close(o, spec, bottom + 46)


# ------------------------------------------------------------------ compare (before / after, as-is / to-be)
def compare(spec, W=None):
    cols = spec["columns"]
    Wn = _w(spec, W)
    top = P._top(spec) + 8
    n = len(cols)
    gap = 64 if spec.get("arrow", True) and n == 2 else 18
    cw = (Wn - 48 - gap * (n - 1)) / n
    rows = max(len(c["items"]) for c in cols)
    ih = 30
    H = _H(top + 50 + ih * rows + 20, spec)
    o = P._open(Wn, H, spec)
    for j, c in enumerate(cols):
        x = 24 + j * (cw + gap)
        col = P._kc(c["kind"], spec)[2] if c.get("kind") else (D.MUTED if j == 0 and n == 2 else SER[2])
        o.append(f'<g class="gf"><rect x="{F(x)}" y="{F(top)}" width="{F(cw)}" height="{F(50 + ih * rows + 10)}" rx="14" fill="{col}" fill-opacity="0.07" stroke="{col}" stroke-width="1.5"/>'
                 f'<text class="gl" x="{F(x + 16)}" y="{F(top + 30)}" font-size="15" font-weight="700" fill="{col}">{E(c["title"])}</text></g>')
        for i, it in enumerate(c["items"]):
            y = top + 50 + ih * i
            o.append(f'<g class="n" data-id="c{j}-{i}" data-seq="{j * rows + i}"><circle cx="{F(x + 20)}" cy="{F(y + 9)}" r="3.5" fill="{col}"/>')
            _txt(o, x + 32, y + 13, it, 12.5, w=cw - 44, lines=1)
            o.append('</g>')
    if spec.get("arrow", True) and n == 2:
        ax = 24 + cw + gap / 2
        ay = top + (50 + ih * rows) / 2
        o.append(f'<path d="M{F(ax - 22)} {F(ay - 14)}H{F(ax + 2)}V{F(ay - 26)}L{F(ax + 24)} {F(ay)}L{F(ax + 2)} {F(ay + 26)}V{F(ay + 14)}H{F(ax - 22)}Z" fill="{SER[2]}"/>')
    return _close(o, spec, top + 50 + ih * rows + 34)


# ------------------------------------------------------------------ canvas (SWOT / business model canvas / grid)
_LAYOUTS = {"swot": [(0, 0, 1, 1), (1, 0, 1, 1), (0, 1, 1, 1), (1, 1, 1, 1)],
            "bmc": [(0, 0, 1, 2), (1, 0, 1, 1), (1, 1, 1, 1), (2, 0, 1, 2), (3, 0, 1, 1), (3, 1, 1, 1), (4, 0, 1, 2), (0, 2, 2.5, 1), (2.5, 2, 2.5, 1)]}


def canvas(spec, W=None):
    cells = spec["cells"]
    lay = spec.get("layout", "swot")
    Wn = _w(spec, W)
    top = P._top(spec) + 6
    grid = _LAYOUTS.get(lay) or [(i % spec.get("cols", 3), i // spec.get("cols", 3), 1, 1) for i in range(len(cells))]
    ncol = max(g[0] + g[2] for g in grid)
    nrow = max(g[1] + g[3] for g in grid)
    gap = 10
    cw = (Wn - 48 - gap * (ncol - 1)) / ncol
    maxi = max(len(c.get("items", [])) for c in cells)
    rh = spec.get("rowHeight", 44 + 22 * maxi)
    H = _H(top + nrow * rh + (nrow - 1) * gap + 10, spec)
    o = P._open(Wn, H, spec)
    defaults = {"swot": ["consumer", "risk", "env", "gold"]}.get(lay, [])
    for i, (c, (gx, gy, gw, gh)) in enumerate(zip(cells, grid)):
        x, y = 24 + gx * (cw + gap), top + gy * (rh + gap)
        w, h = gw * cw + (gw - 1) * gap, gh * rh + (gh - 1) * gap
        kd = c.get("kind") or (defaults[i] if i < len(defaults) else "env")
        _, fill, st = P._kc(kd, spec)
        o.append(f'<g class="n k-{kd}" data-id="cv{i}" data-seq="{i}" tabindex="0"><rect x="{F(x)}" y="{F(y)}" width="{F(w)}" height="{F(h)}" rx="12" fill="{fill}" stroke="{st}" stroke-width="1.4"/>'
                 f'<text class="gl" x="{F(x + 14)}" y="{F(y + 24)}" font-size="13" font-weight="700" fill="{st}">{E(c["title"])}</text>')
        for m, it in enumerate(c.get("items", [])):
            yy = y + 48 + 22 * m
            o.append(f'<circle cx="{F(x + 18)}" cy="{F(yy - 4)}" r="3" fill="{st}"/>')
            _txt(o, x + 28, yy, it, 12, w=w - 40, lines=1)
        o.append('</g>')
    return _close(o, spec, top + nrow * rh + (nrow - 1) * gap + 26)


# ------------------------------------------------------------------ options side by side
def options(spec, W=None):
    op = spec["options"]
    Wn = _w(spec, W)
    tag = max(D._tw(f'{x.get("tag") or "Option A"}  · {x.get("mark") or "RECOMENDADA"}' if x.get("recommended") else str(x.get("tag") or "Option A"), 12, 700) for x in op)
    Wn = max(Wn, 48 + 14 * (len(op) - 1) + len(op) * max(tag + 34, 190))
    top = P._top(spec) + 6
    n = len(op)
    gap = 14
    cw = (Wn - 48 - gap * (n - 1)) / n
    # points wrap to as many lines as they need (a cut bullet hides the trade-off the card is there to show)
    def _rows(x):
        tl = len(D._wrapw(str(x["title"]), cw - 30, 14, 600, 2))
        sl = len(D._wrapw(str(x["summary"]), cw - 30, 12, 400, 2)) if x.get("summary") else 0
        pl = [len(D._wrapw(str(q), cw - 44, 12, 600, 4)) for q in x.get("points", [])]
        return 17 * tl + 15 * sl + sum(16 * k + 6 for k in pl)
    ch = 62 + max(_rows(x) for x in op) + 14 + (40 if any(x.get("needs") or x.get("owner") for x in op) else 0)
    H = _H(top + ch + 10, spec)
    o = P._open(Wn, H, spec)
    for j, x in enumerate(op):
        xx = 24 + j * (cw + gap)
        rec = x.get("recommended")
        col = STATUS["g"][0] if rec else SER[j % len(SER)]
        o.append(f'<g class="n" data-id="o{j}" data-seq="{j}"{P._at(x)} tabindex="0"><rect x="{F(xx)}" y="{F(top)}" width="{F(cw)}" height="{F(ch)}" rx="14" fill="#ffffff" fill-opacity="0.04" '
                 f'stroke="{col}" stroke-width="{2 if rec else 1.3}"/><rect x="{F(xx)}" y="{F(top)}" width="{F(cw)}" height="6" rx="3" fill="{col}"/>'
                 f'<text x="{F(xx + 16)}" y="{F(top + 30)}" font-size="12" font-weight="700" fill="{col}">{E(x.get("tag") or (P._tx(spec, "Option ", "Opção ") + chr(65 + j)))}'
                 + (f'  · {E(str(x.get("mark") or P._tx(spec, "RECOMMENDED", "RECOMENDADA")).upper())}' if rec else "") + '</text>')
        yy = _txt(o, xx + 16, top + 52, x["title"], 14, w=cw - 30, lines=2, lh=17)
        if x.get("summary"):
            yy = _txt(o, xx + 16, yy + 2, x["summary"], 11.5, D.INK2, w=cw - 30, cls="sb", lines=2, lh=14)
        py = yy + 8
        for pnt in x.get("points", []):
            o.append(f'<circle cx="{F(xx + 20)}" cy="{F(py - 4)}" r="3" fill="{col}"/>')
            py = _txt(o, xx + 30, py, pnt, 12, w=cw - 44, lines=4, lh=16) + 6
        if x.get("needs") or x.get("owner"):
            fy = top + ch - 16
            o.append(f'<line x1="{F(xx + 14)}" y1="{F(fy - 20)}" x2="{F(xx + cw - 14)}" y2="{F(fy - 20)}" stroke="{D.FRAME}"/>')
            _txt(o, xx + 16, fy, " · ".join(z for z in (x.get("needs"), x.get("owner")) if z), 11, D.INK2, w=cw - 30, cls="sb", lines=1)
        o.append('</g>')
    return _close(o, spec, top + ch + 24)


# ------------------------------------------------------------------ mind map
def mindmap(spec, W=None):
    br = spec["branches"]
    Wn = _w(spec, W)
    top = P._top(spec)
    n = len(br)
    left, right = br[: n // 2], br[n // 2:]
    rowh = 26
    hl = sum(1 + len(b.get("children", [])) for b in left) * rowh
    hr = sum(1 + len(b.get("children", [])) for b in right) * rowh
    ph = max(hl, hr, 200)
    cx, cy = Wn / 2, top + 20 + ph / 2
    H = _H(top + 30 + ph, spec)
    o = P._open(Wn, H, spec)
    o.append(f'<g class="n" data-id="center" data-seq="0"><rect x="{F(cx - 90)}" y="{F(cy - 26)}" width="180" height="52" rx="26" fill="{SER[0]}" fill-opacity="0.25" stroke="{SER[0]}" stroke-width="2"/>')
    _txt(o, cx, cy + 5, spec["center"], 15, anchor="middle", maxc=20, lines=1)
    o.append('</g>')
    for side, group in ((-1, left), (1, right)):
        total = sum(1 + len(b.get("children", [])) for b in group) * rowh
        y = cy - total / 2
        for bi, b in enumerate(group):
            k = br.index(b)
            col = SER[k % len(SER)]
            nb = 1 + len(b.get("children", []))
            by = y + nb * rowh / 2
            bx = cx + side * 250
            o.append(f'<path class="e e-data" d="M{F(cx + side * 90)} {F(cy)}C{F(cx + side * 170)} {F(cy)} {F(cx + side * 170)} {F(by)} {F(bx - side * 70)} {F(by)}" '
                     f'fill="none" stroke="{col}" stroke-width="2.4"/>')
            o.append(f'<g class="n" data-id="b{k}" data-seq="{k + 1}"><rect x="{F(bx - 70)}" y="{F(by - 15)}" width="140" height="30" rx="15" fill="{col}" fill-opacity="0.2" stroke="{col}" stroke-width="1.6"/>')
            _txt(o, bx, by + 5, b["label"], 12.5, anchor="middle", maxc=19, lines=1)
            o.append('</g>')
            for ci, c in enumerate(b.get("children", [])):
                ly = y + (ci + 0.5) * rowh * nb / max(1, len(b["children"])) if b.get("children") else by
                lx = bx + side * 92
                o.append(f'<path d="M{F(bx + side * 70)} {F(by)}C{F(bx + side * 80)} {F(by)} {F(lx - side * 14)} {F(ly)} {F(lx)} {F(ly)}" fill="none" stroke="{col}" stroke-opacity="0.6" stroke-width="1.3"/>'
                         f'<text class="sb" x="{F(lx + side * 4)}" y="{F(ly + 4)}" text-anchor="{"start" if side > 0 else "end"}" font-size="12" fill="{D.INK}">{E(c[:30])}</text>')
            y += nb * rowh
    return _close(o, spec, top + 30 + ph)


KINDS = {"kpis": kpis, "bullet": bullet, "waterfall": waterfall, "decision": decision, "funnel": funnel, "pyramid": pyramid, "cycle": cycle,
         "chevrons": chevrons, "venn": venn, "fishbone": fishbone, "iceberg": iceberg, "staircase": staircase, "compare": compare,
         "canvas": canvas, "options": options, "mindmap": mindmap}


def mermaid(spec):
    t = spec.get("type")
    q = P._mq
    if t == "mindmap":
        L = ["mindmap", f"  root(({q(spec['center'])}))"]
        for b in spec["branches"]:
            L.append(f"    {q(b['label'])}")
            L += [f"      {q(c)}" for c in b.get("children", [])]
        return "\n".join(L)
    if t in ("chevrons", "cycle"):
        st = spec["steps"]
        L = ["flowchart LR"] + [f'    s{i}["{q(s["label"])}"]' for i, s in enumerate(st)]
        L += [f"    s{i} --> s{i + 1}" for i in range(len(st) - 1)] + ([f"    s{len(st) - 1} --> s0"] if t == "cycle" else [])
        return "\n".join(L)
    if t == "funnel":
        return "\n".join(["xychart-beta", f'    title "{q(spec.get("title", ""))}"', "    x-axis [" + ", ".join(f'"{q(s["label"])}"' for s in spec["stages"]) + "]",
                          "    bar [" + ", ".join(str(s["value"]) for s in spec["stages"]) + "]"])
    if t == "pyramid":
        L = ["flowchart TD"] + [f'    l{i}["{i + 1}. {q(x["label"])}"]' for i, x in enumerate(spec["levels"])]
        return "\n".join(L + [f"    l{i} --> l{i + 1}" for i in range(len(spec["levels"]) - 1)])
    return f"%% type {t}: no Mermaid equivalent; use target page or svg"
