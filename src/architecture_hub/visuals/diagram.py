"""diagram.py - one compact spec -> the same diagram for every output.

Targets
  svg      inline <figure><svg> for hand-built HTML artifacts (dark palette; no <style>, no script)
  docs     Claude Docs widget module (JSX): literal data-claude-text-id on every text, anchors, --cds tokens
  slides   Slides <section>: boxes = pinned <p>, lines = <x-connector>, labels = pinned <p>, text >= 24px
  mermaid  flowchart for repo docs / Confluence / markdown (classDef per kind)

Spec (JSON)
  {"title": "finding as a sentence", "subtitle": "", "caption": "", "layout": "flow|bands|tiles",
   "nodes":  [{"id","label","sub","tech","kind","col","row","group","focus","was"}],
   "groups": [{"id","label"}],                  # membership: node.group; order = band/column order
   "edges":  [{"from","to","label","kind": "data|control|access|deploy|was"}],
   "legend": true, "notes": ["a short note", ...]}
  flow  = columns left->right (node.col; node.row optional), edges between box edges
  bands = groups are horizontal layers top->bottom (consumers ... sources); nodes left->right inside
  tiles = groups are columns of tiles (capability / BIAN-style service map); edges optional
"""
from __future__ import annotations

import html
import json
import math
import os
import re
import sys
from pathlib import Path

TEMPLATES = Path(__file__).with_name("diagrams")
ICON_KIT = Path(__file__).with_name("icons") / "kit.json"
ICON_CUSTOM = Path(os.environ.get("ADR_HUB_ICONS", "~/.config/adr-hub/icons")).expanduser()   # your own brand files, never part of this repository
_KIT = None


def icons() -> dict:
    """Curated kit (aws/*, logo/*, mono/*, ui/*) + custom/* SVGs from ICON_CUSTOM."""
    global _KIT
    if _KIT is None:
        _KIT = json.loads(ICON_KIT.read_text(encoding="utf-8")) if ICON_KIT.exists() else {}
        if ICON_CUSTOM.is_dir():
            for f in sorted(ICON_CUSTOM.glob("*.svg")):
                _KIT[f"custom/{f.stem.lower()}"] = {"title": f.stem, "src": f"local file {f.name}",
                                                   "license": "brand file supplied by the user; follow the guidelines of its owner",
                                                   "svg": f.read_text(encoding="utf-8")}
    return _KIT


def find_icons(query: str = "", limit: int = 40) -> list[dict]:
    q = [t for t in re.split(r"[\s,/]+", (query or "").lower()) if t]
    out = []
    for k, v in icons().items():
        hay = (k + " " + v.get("title", "")).lower()
        if all(t in hay for t in q):
            out.append({"id": k, "title": v.get("title"), "src": v.get("src"), "license": v.get("license")})
    return out[:limit]


def _icon(icon_id: str, x: float, y: float, size: float, color: str, uid: str) -> str:
    v = icons().get(icon_id)
    if not v:
        return ""
    svg = v["svg"]
    m = re.search(r"<svg\b([^>]*)>(.*)</svg>", svg, re.S)
    if not m:
        return ""
    attrs, inner = m.group(1), m.group(2)
    vb = re.search(r'viewBox="([^"]+)"', attrs)
    vb = vb.group(1) if vb else "0 0 24 24"
    keep = " ".join(re.findall(r'\s((?:fill|stroke|stroke-width|stroke-linecap|stroke-linejoin)="[^"]*")', attrs))
    inner = re.sub(r'id="([^"]+)"', lambda mm: f'id="{uid}-{mm.group(1)}"', inner)
    inner = re.sub(r'url\(#([^)]+)\)', lambda mm: f'url(#{uid}-{mm.group(1)})', inner)
    inner = re.sub(r'href="#([^"]+)"', lambda mm: f'href="#{uid}-{mm.group(1)}"', inner)
    fill, tile = "", ""
    if icon_id.startswith("mono/"):
        hx = (v.get("hex") or "").lstrip("#")
        lum = (0.2126 * int(hx[0:2], 16) + 0.7152 * int(hx[2:4], 16) + 0.0722 * int(hx[4:6], 16)) / 255 if len(hx) == 6 else 0
        fill = f' fill="{("#" + hx) if lum >= 0.45 else INK}"'
    elif icon_id.startswith(("logo/", "custom/")):   # brand colours stay untouched: sit them on a light tile for dark pages
        tile = f'<rect x="{x - 2:.1f}" y="{y - 2:.1f}" width="{size + 4}" height="{size + 4}" rx="6" fill="#eef2f7"/>'
        x, y, size = x + 2, y + 2, size - 4
    return (tile + f'<svg x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" viewBox="{vb}" {keep}{fill} '
            f'style="color:{color}" aria-hidden="true">{inner}</svg>')


# ---------------------------------------------------------------- icons by default
# Every box carries a small icon unless the spec says no: it tells the technology or service at a glance, or that the box is a person.
ICON_RULES = [  # (pattern, icon id), first match wins; a logo only ever names its own product
    (r"secrets manager", "aws/secrets-manager"), (r"\bs3\b", "aws/s3"), (r"\brds\b", "aws/rds"), (r"\baurora\b", "aws/aurora"), (r"\biam\b", "aws/iam"),
    (r"privatelink", "aws/privatelink"), (r"\bvpc\b", "aws/vpc"), (r"cloudwatch", "aws/cloudwatch"), (r"\blambda\b", "aws/lambda"), (r"\bkms\b", "aws/kms"),
    (r"route ?53", "aws/route53"), (r"\bmsk\b", "aws/msk"), (r"opensearch", "aws/opensearch"), (r"\bdms\b", "aws/dms"), (r"\bglue\b", "aws/glue"),
    (r"athena", "aws/athena"), (r"bedrock", "aws/bedrock"), (r"\bsqs\b", "aws/sqs"), (r"\bsns\b", "aws/sns"), (r"eventbridge", "aws/eventbridge"),
    (r"databricks|lakeflow|unity catalog|\bgenie\b|metric views?|\bdelta\b", "logo/databricks"),
    (r"mysql", "logo/mysql"), (r"postgres", "logo/postgresql"), (r"oracle", "logo/oracle"), (r"snowflake", "logo/snowflake"),
    (r"bitbucket", "logo/bitbucket"), (r"github", "logo/github"), (r"\bjira\b", "logo/jira"), (r"confluence", "logo/confluence"),
    (r"salesforce", "logo/salesforce"), (r"\bteams\b", "logo/teams"), (r"\bclaude\b", "logo/claude"), (r"terraform", "logo/terraform"),
    (r"kafka", "logo/kafka"), (r"\bspark\b", "logo/spark"), (r"power ?bi", "logo/power-bi"), (r"tableau", "logo/tableau"), (r"\bdbt\b", "logo/dbt"),
    (r"airflow", "logo/airflow"), (r"\bokta\b", "logo/okta"), (r"wordpress", "logo/wordpress"), (r"python", "logo/python"), (r"\baws\b", "logo/aws")]
ICON_TECH = [  # generic marks, matched on the tech only
    (r"sql ?server|mssql|\bdatabase\b", "ui/database"), (r"ya?ml\b", "ui/file-text"), (r"ci/cd", "ui/git-merge"), (r"\bsql\b", "ui/table"),
    (r"\bapi\b", "ui/api"), (r"e-?mail", "ui/mail"), (r"\bjob\b", "ui/settings"), (r"check", "ui/checklist")]
ICON_KIND = {"source": "ui/database", "ingestion": "ui/arrows-exchange", "bronze": "ui/package", "silver": "ui/filter",
             "entity": "ui/database", "gold": "ui/report", "app": "ui/layout-dashboard", "consumer": "ui/layout-dashboard", "person": "ui/user",
             "platform": "ui/cloud", "product": "ui/cloud", "env": "ui/box", "external": "ui/world", "process": "ui/settings", "step": "ui/settings",
             "decision": "ui/scale", "control": "ui/shield-check", "rule": "ui/shield-check", "risk": "ui/alert-triangle", "note": "ui/file-text",
             "config": "ui/file-text", "ops": "ui/gauge", "sdone": "ui/checklist", "swait": "ui/clock", "snext": "ui/route", "slater": "ui/calendar",
             "inforce": "ui/scale", "waiting": "ui/clock", "closed": "ui/file-text", "code": "ui/file-text", "thing": "ui/box", "known": "ui/report", "sopen": "ui/search", "sdate": "ui/flag"}


def auto_icon(n: dict, spec: dict | None = None) -> str:
    """The icon a box gets when its spec names none: the technology first (tech, then label), then the kind of box.
    spec "icons": false or node "icon": false turns it off."""
    if spec is not None and spec.get("icons") is False:
        return ""
    ic = n.get("icon")
    if ic is False or ic == "none":
        return ""
    kit = icons()
    if ic:
        return ic if ic in kit else ""
    tech, label = str(n.get("tech") or "").lower(), str(n.get("label") or "").lower()
    for rx, iid in ICON_RULES:      # rules run from specific to generic, over the tech and the label together
        if iid in kit and (re.search(rx, tech) or re.search(rx, label)):
            return iid
    for rx, iid in ICON_TECH:
        if tech and iid in kit and re.search(rx, tech):
            return iid
    iid = ICON_KIND.get(n.get("kind") or "process", "")
    return iid if iid in kit else ""


BG = "#0f1419"


def _mix(c: str, bg: str = BG, a: float = 0.2) -> str:
    c, b = c.lstrip("#"), bg.lstrip("#")
    return "#%02x%02x%02x" % tuple(round(int(c[i:i + 2], 16) * a + int(b[i:i + 2], 16) * (1 - a)) for i in (0, 2, 4))


# kind: (legend label, stroke = categorical hue, docs categorical index; 0 = grey, -1 = critical)
# hues spread round the wheel AND in lightness, so kinds stay apart on dark backgrounds and in greyscale
_PAL = {
    "source": ("Source system", "#818CF8", 1), "ingestion": ("Ingestion", "#38BDF8", 1),
    "bronze": ("Bronze", "#E08A3C", 2), "silver": ("Silver", "#CBD5E1", 3),
    "entity": ("Entity", "#CBD5E1", 3), "gold": ("Gold", "#FACC15", 5),
    "app": ("App", "#C084FC", 6), "consumer": ("Consumer", "#34D399", 7), "person": ("Person / role", "#F472B6", 8),
    "platform": ("Platform", "#67E8F9", 4), "env": ("Environment", "#60A5FA", 1),
    "external": ("External system", "#94A3B8", 0), "process": ("Step", "#A1A1AA", 0),
    "decision": ("Decision / gate", "#E879F9", 2), "control": ("Control / rule", "#BEF264", 6),
    "risk": ("Risk", "#F87171", -1), "note": ("Note", "#64748B", 0),
    "inforce": ("Decision in force", "#34D399", 2), "waiting": ("Decision, proposed", "#FACC15", 2), "closed": ("Decision, closed", "#94A3B8", 0),
    "code": ("Code", "#818CF8", 1), "thing": ("Named in the text", "#60A5FA", 0), "known": ("Common knowledge", "#C084FC", 6),
}
KINDS = {k: (lab, _mix(st, BG, 0.2), st, idx) for k, (lab, st, idx) in _PAL.items()}
KIND_PT = {"inforce": "Decisão em vigor", "waiting": "Decisão proposta", "closed": "Decisão encerrada", "code": "Código", "thing": "Citado no texto", "known": "Conhecimento comum", "source": "Fonte", "ingestion": "Ingestão", "bronze": "Bronze", "silver": "Silver",
           "entity": "Entidade", "gold": "Gold", "app": "App", "consumer": "Consumidor",
           "person": "Pessoa / papel", "platform": "Plataforma", "env": "Ambiente", "external": "Sistema externo",
           "process": "Etapa", "decision": "Decisão / marco", "control": "Controle / regra", "risk": "Risco", "note": "Nota"}
EDGE_PT = {"data": "fluxo de dados", "control": "controle / aprovação", "access": "acesso / leitura", "deploy": "deploy / promoção",
           "was": "substituído (antes)"}


def kind_label(k: str, lang: str | None = None) -> str:
    return (KIND_PT.get(k) if lang == "pt" else None) or KINDS.get(k, KINDS["process"])[0]
EDGES = {  # kind: (legend label, dash, color)
    "data": ("data flow", "", "#a9bdd3"),
    "control": ("control / approval", "6 5", "#9aa5ff"),
    "access": ("access / read", "2 5", "#7fb3d5"),
    "deploy": ("deploy / promote", "", "#4cc38a"),
    "was": ("replaced (was)", "6 5", "#5b6470"),
}
INK, INK2, MUTED, EDGE, FRAME = "#e6edf3", "#b3c1d1", "#7d8ca0", "#a9bdd3", "#5a6b82"
SUBTLE = "#a3b3c5"   # secondary text that sits on a box fill (>= 5:1 on every kind fill)
DOCS_GREY = "var(--cds-chart-axis)"


def _docs_color(kind: str) -> str:
    """Docs widgets take theme tokens only (light + dark for free; no hex). Same kind -> same token in every doc."""
    if kind == "decision":
        return "var(--cds-chart-status-warning)"
    idx = KINDS.get(kind, KINDS["process"])[3]
    if idx == -1:
        return "var(--cds-chart-status-critical)"
    return DOCS_GREY if idx == 0 else f"var(--cds-chart-categorical-{idx})"


_DOCS_TOKEN_FOR_HEX = None


def docs_clean(code: str) -> str:
    """Make an engine Docs module pass the Docs widget rules: tokens only (no hex, fallbacks dropped), every typed
    <text> with its own id and no nested <tspan> under an id, type >= 10.5, connectors in the axis token."""
    global _DOCS_TOKEN_FOR_HEX
    if _DOCS_TOKEN_FOR_HEX is None:
        m = {st.lower(): _docs_color(k) for k, (_, _, st, _) in KINDS.items()}
        m.update({f.lower(): _docs_color(k) for k, (_, f, _, _) in KINDS.items()})
        m.update({c.lower(): "var(--cds-chart-axis)" for _, _, c in EDGES.values()})
        m.update({INK.lower(): "var(--cds-text-primary)", INK2.lower(): "var(--cds-text-secondary)",
                  MUTED.lower(): "var(--cds-text-secondary)", SUBTLE.lower(): "var(--cds-text-secondary)",
                  KEY_INK.lower(): "var(--cds-text-secondary)", FRAME.lower(): "var(--cds-chart-grid)",
                  EDGE.lower(): "var(--cds-chart-axis)", BG.lower(): "var(--cds-text-primary)", "#ffffff": "var(--cds-chart-grid)"})
        _DOCS_TOKEN_FOR_HEX = m
    s = re.sub(r"var\((--cds-[a-z0-9-]+)\s*,\s*#[0-9A-Fa-f]{3,8}\)", r"var(\1)", code)
    s = re.sub(r"(['\"])(#[0-9A-Fa-f]{6})\1", lambda m: "'" + _DOCS_TOKEN_FOR_HEX.get(m.group(2).lower(), "var(--cds-chart-axis)") + "'", s)
    # an id on a <text> that holds <tspan>s is refused: keep the words, drop the inner runs
    def flat(m):
        head, body = m.group(1), m.group(2)
        if "<tspan" not in body:
            return m.group(0)
        return head + re.sub(r"</?tspan\b[^>]*>", "", body) + "</text>"
    s = re.sub(r"(<text data-claude-text-id='[^']*'[^>]*>)(.*?)</text>", flat, s, flags=re.S)
    s = re.sub(r"fontSize='(\d+(?:\.\d+)?)'", lambda m: f"fontSize='{max(10.5, float(m.group(1))):g}'", s)
    return s


def _slug(s: str, used: set) -> str:
    b = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48] or "t"
    out, i = b, 2
    while out in used:
        out, i = f"{b}-{i}", i + 1
    used.add(out)
    return out


def _wrap(text: str, maxc: int, maxlines: int = 2) -> list[str]:
    words, lines, cur = (text or "").split(), [], ""
    for w in words:
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= maxc:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > maxlines:
        lines = lines[:maxlines]
        lines[-1] = lines[-1][: max(1, maxc - 1)].rstrip() + "\u2026"
    return lines


_AW_CHARS = ' !"#$%&\'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~\xa0¡¢£¤¥¦§¨©ª«¬\xad®¯°±²³´µ¶·¸¹º»¼½¾¿ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖ×ØÙÚÛÜÝÞßàáâãäåæçèéêëìíîïðñòóôõö÷øùúûüýþÿ–—…→←↔↑↓✓✗×≥≤≠•‘’“”€·'
_AW_400 = bytes.fromhex('23243a4f507a50252d2d3e522439242d4e324c4d504c4d464d4d24255252523f7856515b5a4b495d5c21475446705e5f4f5f5050505d567b55544e2d2d2d3a3928464c474c482e4c491e1e441e6d494b4c4c2f4228494666444645352935522324474c5a44214549723848524b533b3952373728494b242126384864696e3f5656565656567c5b4b4b4b4b212121215b5e5f5f5f5f5f525f5d5d5d5d544f4d4646464646467247484848481e1e1e1e48494b4b4b4b4b524b49494949464c463e7d6c7777a768686e6e5252525246202037375324')  # width/8 in 1/1000 em
_AW_600 = bytes.fromhex('1f284150517d52282e2e4354273a272f52344d4f534e504850502729545454437c5b525c5a4b495d5d22485746735e6050605151525c5b7f5a59512e2f2e3c3a2b474e484e49304e4c20204720704c4c4e4e31442c4c4968474946382c38541f28484e5d4627484c723b4f544b5338395438392b4c4b2729283a4f676c71435b5b5b5b5b5b7e5c4b4b4b4b222222225d5e606060606054605c5c5c5c595250474747474747724849494949202020204a4c4c4c4c4c4c544c4c4c4c4c494e493e7d777777a76e6e6e6e545454543e24243f3e5427')  # width/8 in 1/1000 em
_AW_700 = bytes.fromhex('1d2a4551517f542a2f2f4554293a293054354e50544f51485151292a545454467f5d525c5a4b495d5d23495946745f6051615251535b5d815c5b532f302f3c3b2d484e494e4a314f4d21214821724d4c4e4e32462d4d4b6a484b473a2e3a541d2a494f5f472a494d723c52544b53363954393b2d4e4a292d293c52696e73465d5d5d5d5d5d7f5c4b4b4b4b232323235f5f606060606054605b5b5b5b5b535248484848484871494a4a4a4a212121214a4d4c4c4c4c4c544c4d4d4d4d4b4e4b3e7d7d7777a771716e6e545454543b262643425529')  # width/8 in 1/1000 em
_AW = {w: dict(zip(_AW_CHARS, (b * 8 for b in t))) for w, t in ((400, _AW_400), (600, _AW_600), (700, _AW_700))}


def _tw(text: str, fs: float, weight: int = 400, ls: float = 0.0) -> float:
    """Rendered width of `text` in Inter at `fs` px (weight 400/600/700; letter-spacing `ls` in em)."""
    tb = _AW[700 if weight >= 650 else 600 if weight >= 550 else 400]
    t = text or ""
    return sum(tb.get(c, 620) for c in t) * fs / 1000 + ls * fs * len(t)


def _fit(text: str, maxw: float, fs: float, weight: int = 400, ls: float = 0.0) -> str:
    """Cut `text` with an ellipsis so it fits `maxw`."""
    t = text or ""
    if _tw(t, fs, weight, ls) <= maxw:
        return t
    while t and _tw(t + "\u2026", fs, weight, ls) > maxw:
        t = t[:-1]
    return t.rstrip() + "\u2026"


def _wrapw(text: str, maxw: float, fs: float, weight: int = 400, maxlines: int = 2, ls: float = 0.0) -> list[str]:
    """Greedy word wrap by measured width; a cut text ends with an ellipsis."""
    lines, cur = [], ""
    for w in (text or "").split():
        cand = w if not cur else cur + " " + w
        if not cur or _tw(cand, fs, weight, ls) <= maxw:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    cut = len(lines) > maxlines
    lines = [_fit(ln, maxw, fs, weight, ls) for ln in lines[:maxlines]]
    if cut and lines and not lines[-1].endswith("\u2026"):
        last = lines[-1]
        while last and _tw(last + "\u2026", fs, weight, ls) > maxw:
            last = last[:-1]
        lines[-1] = last.rstrip() + "\u2026"
    return lines


def _lumi(c: str) -> float:
    c = c.lstrip("#")
    v = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def _cr(a: str, b: str) -> float:
    """WCAG contrast ratio of two hex colours."""
    x, y = _lumi(a), _lumi(b)
    return (max(x, y) + 0.05) / (min(x, y) + 0.05)


def _legible(c: str, bg: str, need: float = 4.5) -> str:
    """Lighten colour `c` towards white until it reaches `need` contrast on `bg` (dark theme)."""
    cur, k = c, 0.0
    while _cr(cur, bg) < need and k < 1:
        k += 0.06
        cur = _mix("#ffffff", c, min(1.0, k))
    return cur


def _ko(x: float, y: float, text: str, fs: float, anchor: str = "start", weight: int = 400, fill: str = "", pad: float = 3.5, op: float = 0.94) -> str:
    """Knock-out plate behind a label (baseline y) so grid, lines and lifelines pass under it, never through it."""
    w = _tw(text, fs, weight) + 2 * pad
    x0 = x - pad if anchor == "start" else (x - w + pad if anchor == "end" else x - w / 2)
    return (f'<rect class="ko" x="{x0:.1f}" y="{y - fs * 0.9:.1f}" width="{w:.1f}" height="{fs * 1.22:.1f}" rx="{min(4.0, fs * 0.32):.1f}" '
            f'fill="{fill or BG}" fill-opacity="{op}"/>')


def _esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def _jsx(s: str) -> str:
    return _esc(s).replace("{", "&#123;").replace("}", "&#125;")


def load(spec=None, template: str = "") -> dict:
    if template:
        p = TEMPLATES / f"{template}.json"
        if not p.exists():
            raise ValueError(f"unknown template {template!r}; have: {', '.join(list_templates())}")
        base = json.loads(p.read_text(encoding="utf-8"))
        if spec:
            base.update(spec if isinstance(spec, dict) else json.loads(spec))
        return base
    if isinstance(spec, str):
        spec = json.loads(spec)
    if not spec or not (spec.get("nodes") or spec.get("type") or spec.get("board")):
        raise ValueError("spec needs nodes (or a type, or a board list)")
    return spec


def list_templates() -> list[str]:
    return sorted(p.stem for p in TEMPLATES.glob("*.json"))


# ---------------------------------------------------------------- layout
def _grid(spec: dict) -> tuple[dict, int, int]:
    """Assign abstract (col,row) to every node. Returns pos, ncols, nrows."""
    nodes, layout = spec["nodes"], spec.get("layout", "flow")
    gorder = [g["id"] for g in spec.get("groups", [])]
    pos = {}
    if layout in ("bands", "tiles"):
        buckets = {g: [] for g in gorder}
        for n in nodes:
            buckets.setdefault(n.get("group", "_"), []).append(n)
        keys = [k for k in buckets if buckets[k]]
        width = max(len(v) for v in buckets.values() if v)
        for gi, k in enumerate(keys):
            members = buckets[k]
            for i, n in enumerate(members):
                if layout == "bands":
                    pos[n["id"]] = [i + (width - len(members)) / 2, gi]
                else:
                    pos[n["id"]] = [gi, i]
    else:
        cols = {}
        for n in nodes:
            cols.setdefault(int(n.get("col", 0)), []).append(n)
        depth = max(len(v) for v in cols.values())
        for c, members in cols.items():
            explicit = any("row" in n for n in members)
            for i, n in enumerate(members):
                r = float(n["row"]) if "row" in n else (i if explicit else i + (depth - len(members)) / 2)
                pos[n["id"]] = [c, r]
    nb = {}
    for e in spec.get("edges", []):
        if e.get("from") in pos and e.get("to") in pos:
            nb.setdefault(e["from"], []).append(e["to"])
            nb.setdefault(e["to"], []).append(e["from"])
    if layout in ("flow", "bands") and nb:
        axis, other = (1, 0) if layout == "flow" else (0, 1)      # flow reorders rows inside a column; bands reorder cols inside a band
        lanes = {}
        for n in nodes:
            lanes.setdefault(pos[n["id"]][other], []).append(n)
        for sweep in range(4):
            keys = sorted(lanes) if sweep % 2 == 0 else sorted(lanes, reverse=True)
            for k in keys:
                members = lanes[k]
                if layout == "flow" and any("row" in n for n in members):
                    continue
                def bary(n):
                    vals = [pos[m][axis] for m in nb.get(n["id"], []) if pos[m][other] != k]
                    return sum(vals) / len(vals) if vals else pos[n["id"]][axis]
                slots = sorted(pos[n["id"]][axis] for n in members)
                for n, v in zip(sorted(members, key=bary), slots):
                    pos[n["id"]][axis] = v
    ncols = int(max(p[0] for p in pos.values()) + 1.0001)
    nrows = int(max(p[1] for p in pos.values()) + 1.0001)
    return pos, max(ncols, 1), max(nrows, 1)


class _Geo:
    """Pixel geometry for one target."""

    def __init__(self, spec, target):
        self.spec, self.target = spec, target
        self.pos, self.ncols, self.nrows = _grid(spec)
        self.byid = {n["id"]: n for n in spec["nodes"]}
        layout = spec.get("layout", "flow")
        slides = target == "slides"
        # Vertical-first: flows read top to bottom unless the spec says "direction": "right" or the target is slides.
        self.down = layout == "flow" and not slides and spec.get("direction", "down") == "down"
        if self.down:
            self.pos = {k: [r, c] for k, (c, r) in self.pos.items()}
            self.ncols, self.nrows = self.nrows, self.ncols
        self.fs = 24 if slides else 13
        self.fs_sub = 24 if slides else 12
        self.fs_tag = 0 if slides else 12
        self.lh = self.fs * (1.2 if slides else 1.35)
        has_groups = bool(spec.get("groups"))
        bands = layout == "bands" and has_groups
        self.pad = (20 if slides else 12) if has_groups else 0
        self.pad_top = self.pad if bands else ((48 if slides else 26) if has_groups else 0)
        self.gutter = (250 if slides else 118 if target == "docs" else 150) if bands else 0   # swimlane names live in a left gutter
        elabel = max([_tw(e.get("label", ""), self.fs_sub if not slides else 24) for e in spec.get("edges", [])] + [0])
        if target == "docs":
            self.W = 760
            self.x0 = 24 + self.pad + self.gutter
            gap_need = min(max(40, elabel + 16), 120) if layout != "tiles" else 24
            self.gapX = gap_need
            avail = self.W - self.x0 - 24 - self.pad
            self.bw = (avail - (self.ncols - 1) * self.gapX) / self.ncols
            if self.bw < 104:
                self.gapX = max(28, (avail - 104 * self.ncols) / max(1, self.ncols - 1))
                self.bw = (avail - (self.ncols - 1) * self.gapX) / self.ncols
        elif slides:
            self.W = 1664
            self.x0 = self.pad + self.gutter
            self.gapX = 40 if layout == "tiles" else max(96, min(elabel + 48, 260))
            self.bw = (self.W - self.x0 - self.pad - (self.ncols - 1) * self.gapX) / self.ncols
        else:
            self.x0 = 32 + self.pad + self.gutter
            self.gapX = 32 if layout == "tiles" else max(72, min(elabel + 28, 220))
            self.bw = 196 if self.ncols > 4 else 220
            if self.down:   # keep the figure within ~960 px; labels sit beside vertical lines, so columns can be closer
                self.gapX = max(56, min(elabel + 24, 150))
                self.bw = max(170, min(250, (960 - self.x0 - 32 - self.pad - (self.ncols - 1) * self.gapX) / self.ncols))
            self.W = self.x0 + self.ncols * self.bw + (self.ncols - 1) * self.gapX + 32 + self.pad
        cpl = max(8, int(self.bw / (self.fs * 0.56)) - 2)
        cpl_sub = max(8, int(self.bw / (self.fs_sub * 0.56)) - 2)
        self.lines = {}
        mx = 1
        for n in spec["nodes"]:
            lab = _wrapw(("(was) " if n.get("was") else "") + n.get("label", n["id"]), self.bw - 24, self.fs, 600, 2)
            sub = _wrapw(n.get("sub", ""), self.bw - 24, self.fs_sub, 400, 3 if not slides else 2)
            self.lines[n["id"]] = (lab, sub)
            mx = max(mx, len(lab) + len(sub))
        tag = self.fs_tag * 1.6 if self.fs_tag else 0
        self.bh = (2 * (14 if slides else 9)) + tag + mx * self.lh + (6 if slides else 2)
        self.gapY = max(28 if not slides else 36, (self.pad_top + self.pad + 14) if has_groups else 0)
        if layout == "bands":
            self.gapY = max(2 * self.pad + (12 if not slides else 20), 40 if not slides else 56)
        if self.down:
            self.gapY = max(self.gapY, 48)
        title_h = (0 if slides else 30) + (0 if slides or not spec.get("subtitle") else 18)
        self.y0 = (title_h + 22 if not slides else 0) + self.pad_top + (4 if not slides else 0)
        self.rects = {}
        for nid, (c, r) in self.pos.items():
            x = self.x0 + c * (self.bw + self.gapX)
            y = self.y0 + r * (self.bh + self.gapY)
            self.rects[nid] = (x, y, self.bw, self.bh)
        gl = spec.get("groups", [])
        gpar = {gg["id"]: gg.get("parent") for gg in gl}

        def gdepth(gid, seen=()):
            p = gpar.get(gid)
            return 0 if not p or p in seen else 1 + gdepth(p, seen + (gid,))
        fr = {}
        for gg in sorted(gl, key=lambda q: -gdepth(q["id"])):
            mem = [self.rects[n["id"]] for n in spec["nodes"] if n.get("group") == gg["id"] and n["id"] in self.rects]
            mem += [fr[c["id"]] for c in gl if c.get("parent") == gg["id"] and c["id"] in fr]
            if not mem:
                continue
            x1 = min(r[0] for r in mem) - self.pad
            y1 = min(r[1] for r in mem) - self.pad_top
            x2 = max(r[0] + r[2] for r in mem) + self.pad
            y2 = max(r[1] + r[3] for r in mem) + self.pad
            if layout == "bands" and not gg.get("parent"):
                right = {"docs": 24, "slides": 0}.get(target, 32)
                x1, x2 = self.x0 - self.gutter - self.pad, self.W - right
            fr[gg["id"]] = (x1, y1, x2 - x1, y2 - y1)
        self.frames = [(gg, fr[gg["id"]]) for gg in sorted(gl, key=lambda q: gdepth(q["id"])) if gg["id"] in fr]
        top_frame = min([fv[1] for fv in fr.values()] + [self.y0])
        if top_frame < self.y0 - self.pad_top - 0.5:     # nested headers need more room under the title
            shift = (self.y0 - self.pad_top) - top_frame
            self.rects = {k: (r[0], r[1] + shift, r[2], r[3]) for k, r in self.rects.items()}
            self.frames = [(gg, (b[0], b[1] + shift, b[2], b[3])) for gg, b in self.frames]
        bottom = max([r[1] + r[3] for r in self.rects.values()] + [f[1][1] + f[1][3] for f in self.frames])
        self.back = [e for e in spec.get("edges", []) if self._is_back(e)]
        if self.down:   # upward edges run down the right-hand side, so they never cross the boxes
            self.content_bottom = bottom
            if self.back:
                self.W += 24 + 12 * len(self.back)
        else:
            self.content_bottom = bottom + (24 + 12 * len(self.back) if self.back else 0)

    def _is_back(self, e):
        if e["from"] not in self.rects or e["to"] not in self.rects:
            return False
        s, t = self.rects[e["from"]], self.rects[e["to"]]
        if getattr(self, "down", False):
            return t[1] + t[3] <= s[1]
        return self.spec.get("layout", "flow") == "flow" and t[0] + t[2] <= s[0]

    def _geom(self, e):
        s, t = self.rects[e["from"]], self.rects[e["to"]]
        scx, scy, tcx, tcy = s[0] + s[2] / 2, s[1] + s[3] / 2, t[0] + t[2] / 2, t[1] + t[3] / 2
        horiz = (t[0] >= s[0] + s[2] or t[0] + t[2] <= s[0]) and abs(tcx - scx) >= abs(tcy - scy) * 0.6
        if horiz:
            return ("h", "R", "L") if tcx > scx else ("h", "L", "R")
        return ("v", "B", "T") if tcy > scy else ("v", "T", "B")

    def _assign_ports(self):
        slots = {}
        for e in self.spec.get("edges", []):
            if e["from"] not in self.rects or e["to"] not in self.rects or self._is_back(e):
                continue
            kind, sf, st = self._geom(e)
            s, t = self.rects[e["from"]], self.rects[e["to"]]
            key = (lambda r: r[1] + r[3] / 2) if kind == "h" else (lambda r: r[0] + r[2] / 2)
            slots.setdefault((e["from"], sf), []).append((key(t), id(e), "from"))
            slots.setdefault((e["to"], st), []).append((key(s), id(e), "to"))
        self.ports, self.order = {}, {}
        for (nid, side), lst in slots.items():
            x, y, w, h = self.rects[nid]
            lst.sort()
            k = len(lst)
            for i, (_, eid, end) in enumerate(lst):
                fr = 0.5 if k == 1 else 0.22 + 0.56 * i / (k - 1)
                self.order[(eid, end)] = 0.5 if k == 1 else i / (k - 1)
                self.ports[(eid, end)] = {"R": (x + w, y + h * fr), "L": (x, y + h * fr),
                                          "B": (x + w * fr, y + h), "T": (x + w * fr, y)}[side]

    def route(self, e, i_back=0):
        """-> (kind, points, label_xy, label_anchor). kind: straight|curve-h|curve-v|back."""
        if not hasattr(self, "ports"):
            self._assign_ports()
        s, t = self.rects[e["from"]], self.rects[e["to"]]
        scx, tcx = s[0] + s[2] / 2, t[0] + t[2] / 2
        if self._is_back(e) and self.down:
            xb = max(r[0] + r[2] for r in self.rects.values()) + 18 + 12 * i_back
            scy, tcy = s[1] + s[3] / 2, t[1] + t[3] / 2
            pts = [(s[0] + s[2], scy), (xb, scy), (xb, tcy), (t[0] + t[2], tcy)]
            return "back", pts, (xb, (scy + tcy) / 2), "middle"
        if self._is_back(e):
            yb = max(r[1] + r[3] for r in self.rects.values()) + 18 + 12 * i_back
            pts = [(scx, s[1] + s[3]), (scx, yb), (tcx, yb), (tcx, t[1] + t[3])]
            return "back", pts, ((scx + tcx) / 2, yb - 6), "middle"
        kind = self._geom(e)[0]
        p1, p2 = self.ports[(id(e), "from")], self.ports[(id(e), "to")]
        dx, dy = abs(p1[0] - p2[0]), abs(p1[1] - p2[1])
        f = 0.32 + 0.36 * self.order.get((id(e), "to"), 0.5)
        if kind == "h":
            mid = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
            if dy < 0.5:
                return "straight", [p1, p2], mid, "middle"
            xm = p1[0] + (p2[0] - p1[0]) * f     # orthogonal only: curves read as crossings
            return "elbow", [p1, (xm, p1[1]), (xm, p2[1]), p2], mid, "middle"
        mid = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
        if dx < 0.5:
            return "straight", [p1, p2], mid, "middle"
        ym = p1[1] + (p2[1] - p1[1]) * f
        return "elbow", [p1, (p1[0], ym), (p2[0], ym), p2], mid, "middle"


def _rounded(pts, r=10):
    f = lambda v: f"{v:.1f}".rstrip("0").rstrip(".")
    out = [f"M{f(pts[0][0])} {f(pts[0][1])}"]
    for i in range(1, len(pts) - 1):
        (ax, ay), (bx, by), (cx, cy) = pts[i - 1], pts[i], pts[i + 1]
        la, lc = math.hypot(bx - ax, by - ay) or 1, math.hypot(cx - bx, cy - by) or 1
        rr = min(r, la / 2, lc / 2)
        px, py = bx - (bx - ax) / la * rr, by - (by - ay) / la * rr
        qx, qy = bx + (cx - bx) / lc * rr, by + (cy - by) / lc * rr
        out.append(f"L{f(px)} {f(py)}Q{f(bx)} {f(by)} {f(qx)} {f(qy)}")
    out.append(f"L{f(pts[-1][0])} {f(pts[-1][1])}")
    return "".join(out)


def _path(kind, pts):
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    f = lambda v: f"{v:.1f}".rstrip("0").rstrip(".")
    if kind == "straight":
        return f"M{f(x1)} {f(y1)}L{f(x2)} {f(y2)}"
    if kind == "curve-h":
        k = abs(x2 - x1) / 2
        sx = 1 if x2 > x1 else -1
        return f"M{f(x1)} {f(y1)}C{f(x1 + sx * k)} {f(y1)} {f(x2 - sx * k)} {f(y2)} {f(x2)} {f(y2)}"
    if kind == "curve-v":
        k = abs(y2 - y1) / 2
        sy = 1 if y2 > y1 else -1
        return f"M{f(x1)} {f(y1)}C{f(x1)} {f(y1 + sy * k)} {f(x2)} {f(y2 - sy * k)} {f(x2)} {f(y2)}"
    return _rounded(pts)


def _sample(kind, pts, n=40):
    """Points along the drawn path (for label placement)."""
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    if kind in ("curve-h", "curve-v"):
        if kind == "curve-h":
            k, sx = abs(x2 - x1) / 2, (1 if x2 > x1 else -1)
            c1, c2 = (x1 + sx * k, y1), (x2 - sx * k, y2)
        else:
            k, sy = abs(y2 - y1) / 2, (1 if y2 > y1 else -1)
            c1, c2 = (x1, y1 + sy * k), (x2, y2 - sy * k)
        out = []
        for i in range(n + 1):
            t = i / n
            a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
            out.append((a * x1 + b * c1[0] + c * c2[0] + d * x2, a * y1 + b * c1[1] + c * c2[1] + d * y2))
        return out
    out = []
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        m = max(1, int(math.hypot(bx - ax, by - ay) / 8))
        out += [(ax + (bx - ax) * j / m, ay + (by - ay) * j / m) for j in range(m)]
    return out + [pts[-1]]


LBL_LH = 15.0     # line pitch of an edge label at 12 px


def _place_labels(g, spec, routed, fs=12, maxc=20, extra=()):
    """Edge labels sit BESIDE their line (above a horizontal segment, right or left of a vertical one), never on it,
    so no arrow is hidden by text. Candidates move along the path and switch sides until the label
    clears boxes, labels already placed and every drawn line."""
    indeg, outdeg = {}, {}
    for e, _, _ in routed:
        indeg[e["to"]] = indeg.get(e["to"], 0) + 1
        outdeg[e["from"]] = outdeg.get(e["from"], 0) + 1
    boxes = [(x - 2, y - 2, x + w + 2, y + h + 2) for x, y, w, h in g.rects.values()] + list(extra)   # extra: group titles, which an edge label must not cover
    lines_pts = [_sample(k, p) for _, k, p in routed]
    placed, out = [], []
    hit = lambda b, c: not (b[2] < c[0] or b[0] > c[2] or b[3] < c[1] or b[1] > c[3])
    inside = lambda b, q: b[0] <= q[0] <= b[2] and b[1] <= q[1] <= b[3]
    for e, kind, pts in routed:
        if not e.get("label"):
            continue
        lines = _wrap(e["label"], maxc, 2)
        w = max(_tw(t, fs) for t in lines) + 14
        h = LBL_LH * len(lines) + 6
        pth = _sample(kind, pts)
        acc = [0.0]
        for (ax, ay), (bx, by) in zip(pth, pth[1:]):
            acc.append(acc[-1] + math.hypot(bx - ax, by - ay))
        L = acc[-1] or 1
        t0 = 0.3 if indeg.get(e["to"], 0) >= 2 and outdeg.get(e["from"], 0) <= 1 else (0.7 if outdeg.get(e["from"], 0) >= 2 and indeg.get(e["to"], 0) <= 1 else 0.5)
        best, bscore = None, 1e9
        for dt in (0, .1, -.1, .2, -.2, .3, -.3, .38, -.38):
            t = min(.86, max(.14, t0 + dt))
            i = next((j for j, a in enumerate(acc) if a >= t * L), len(acc) - 1)
            cx, cy = pth[i]
            ax_, ay_ = pth[max(0, i - 1)]
            bx_, by_ = pth[min(len(pth) - 1, i + 1)]
            horiz = abs(bx_ - ax_) >= abs(by_ - ay_)
            sides = ((0, -(h / 2 + 4)), (0, h / 2 + 4)) if horiz else ((w / 2 + 6, 0), (-(w / 2 + 6), 0))
            for si, (ox, oy) in enumerate(sides):
                lx, ly = cx + ox, cy + oy
                b = (lx - w / 2, ly - h / 2, lx + w / 2, ly + h / 2)
                crossing = sum(1 for lp in lines_pts for q in lp if inside(b, q))
                score = (sum(1 for c in boxes if hit(b, c)) * 3 + sum(1 for c in placed if hit((b[0] - 3, b[1] - 3, b[2] + 3, b[3] + 3), c)) * 5
                         + crossing * 4 + abs(dt) + si * 0.05 + (8 if b[0] < 4 or b[2] > g.W - 4 else 0))
                if score < bscore:
                    best, bscore = (lx, ly, b), score
            if bscore < 1:
                break
        placed.append(best[2])
        out.append((best[0], best[1], lines, w, h, e))
    return out


def _marker(mid, col, size=10, open_=False):
    """Slim, fixed-size arrowhead (user space, so it never grows with the stroke); tip lands on the box edge."""
    shape = (f'<path d="M0.6 1.4L9.6 5L0.6 8.6" fill="none" stroke="{col}" stroke-width="1.5" stroke-linejoin="round"/>' if open_
             else f'<path d="M0 1.2L10 5L0 8.8L2.6 5Z" fill="{col}"/>')
    return (f'<marker id="{mid}" viewBox="0 0 10 10" refX="9.6" refY="5" markerWidth="{size}" markerHeight="{size}" markerUnits="userSpaceOnUse" '
            f'orient="auto-start-reverse">{shape}</marker>')


def _legend_items(spec):
    if spec.get("legend") is False:
        return [], []
    kinds = []
    for n in spec["nodes"]:
        k = n.get("kind", "process")
        if k not in kinds:
            kinds.append(k)
    eks = []
    for e in spec.get("edges", []):
        k = e.get("kind", "data")
        if k not in eks:
            eks.append(k)
    if any(n.get("was") for n in spec["nodes"]) and "was" not in eks:
        eks.append("was")
    return kinds, eks


# ---------------------------------------------------------------- svg (HTML artifacts)
def _group_spots(g, routed):
    """Where each group title goes: top-left of its frame unless an arrow would run through it; then top-right,
    then just outside the frame's top corner. Returns {group id: (anchor, x, y, text, box)}; gutter (band) titles are not moved."""
    if g.gutter:
        return {}
    pts = []
    for _, kind, p in routed:
        sp = _sample(kind, p)
        for (ax, ay), (bx, by) in zip(sp, sp[1:]):
            n = max(1, int(math.hypot(bx - ax, by - ay) // 4))
            pts += [(ax + (bx - ax) * i / n, ay + (by - ay) * i / n) for i in range(n + 1)]
    rects = list(g.rects.values())
    hit = lambda b, c: not (b[2] < c[0] or b[0] > c[2] or b[3] < c[1] or b[1] > c[3])
    out, taken = {}, []
    for gr, (x, y, w, h) in g.frames:
        text = _fit(gr["label"].upper(), w - 24, 12, 700, 0.06)
        tw = _tw(text, 12, 700, 0.06)
        cands = [("start", x + 12, y + 20, 0), ("end", x + w - 12, y + 20, 0), ("middle", x + w / 2, y + 20, 0),
                 ("start", x + w + 10, y + 16, 1)]            # just outside the top-right corner: the canvas grows if it must
        if x - 10 - tw >= 8:
            cands.append(("end", x - 10, y + 16, 1))
        best = None
        for rank, (anc, tx, ty, outside) in enumerate(cands):
            x1 = tx if anc == "start" else (tx - tw if anc == "end" else tx - tw / 2)
            bb = (x1 - 3, ty - 13, x1 + tw + 3, ty + 4)
            sc = 10 * sum(1 for px, py in pts if bb[0] <= px <= bb[2] and bb[1] <= py <= bb[3]) + 0.1 * rank
            sc += 2 if bb[2] > g.W - 8 else 0
            sc += 50 * sum(1 for rx, ry, rw, rh in rects if hit(bb, (rx, ry, rx + rw, ry + rh)))
            sc += 50 * sum(1 for t in taken if hit(bb, t))
            if outside:   # outside its frame: no other frame's border may cut the title
                for g2, (fx, fy, fw, fh) in g.frames:
                    fb = (fx, fy, fx + fw, fy + fh)
                    if g2 is not gr and hit(bb, fb) and not (fb[0] <= bb[0] and bb[2] <= fb[2] and fb[1] <= bb[1] and bb[3] <= fb[3]):
                        sc += 30
            if best is None or sc < best[0]:
                best = (sc, anc, tx, ty, text, bb)
        out[gr["id"]] = best[1:]
        taken.append(best[5])
    return out


def to_svg(spec: dict) -> str:
    g = _Geo(spec, "svg")
    o = []
    title, sub = spec.get("title", ""), spec.get("subtitle", "")
    kinds, eks = _legend_items(spec)
    leg_y = g.content_bottom + 26
    f = lambda v: f"{v:.1f}".rstrip("0").rstrip(".")
    bi = 0
    routed, epaths = [], []
    for e in spec.get("edges", []):
        if e["from"] not in g.rects or e["to"] not in g.rects:
            continue
        ek = e.get("kind", "data")
        kind, pts, lxy, anc = g.route(e, bi)
        bi += kind == "back"
        dash = EDGES[ek][1]
        routed.append((e, kind, pts))
        epaths.append(f'<path class="e e-{ek}" data-from="{_esc(e["from"])}" data-to="{_esc(e["to"])}" d="{_path(kind, pts)}" fill="none" stroke="{EDGES[ek][2]}" stroke-width="1.8"'
                      + (f' stroke-dasharray="{dash}"' if dash else '') + ' stroke-linejoin="round"' + f' marker-end="url(#ah-{ek})"/>')
    spots = _group_spots(g, routed)
    left = g.x0 - g.gutter - g.pad
    W = max([g.W, left + 24 + max(_tw(title, 16, 650), _tw(sub, 12.5) if sub else 0)] + [v[4][2] + 8 for v in spots.values()])   # a title is never clipped: the canvas grows instead
    # legend: items wrap to a new row instead of running off the figure
    leg, lx, lrow = [], left, 0
    for typ, k in [("k", k) for k in kinds] + [("e", k) for k in eks]:
        lab = kind_label(k, spec.get("lang")) if typ == "k" else (EDGE_PT.get(k, EDGES[k][0]) if spec.get("lang") == "pt" else EDGES[k][0])
        adv = (17 if typ == "k" else 27) + _tw(lab, 12)
        if leg and lx + adv > W - 24:
            lx, lrow = left, lrow + 1
        leg.append((typ, k, lab, lx, leg_y + 22 * lrow))
        lx += adv + 16
    lrows = lrow + 1 if leg else 0
    notes = [ln for nt in spec.get("notes", []) for ln in _wrapw(nt, W - left - 24, 12, 400, 3)]
    H = leg_y + 22 * lrows + 18 * len(notes) + 12
    o.append(f'<svg viewBox="0 0 {f(W)} {f(H)}" role="img" aria-label="{_esc(title)}" '
             f'style="max-width:100%;height:auto;font-family:Inter,ui-sans-serif,system-ui,sans-serif" font-size="13">')
    o.append('<defs>' + ''.join(_marker(f"ah-{k}", EDGES[k][2]) for k in EDGES) + '</defs>')
    o.append(f'<text x="{f(left)}" y="24" font-size="16" font-weight="650" fill="{INK}">{_esc(title)}</text>')
    if sub:
        o.append(f'<text x="{f(left)}" y="44" font-size="12.5" fill="{INK2}">{_esc(sub)}</text>')
    for gr, (x, y, w, h) in g.frames:
        nested = bool(gr.get("parent"))
        gk = KINDS.get(gr.get("kind", ""), None)
        bstroke = gk[2] if gk else ("#6b7c93" if nested else FRAME)
        bfill, bop = (gk[2], 0.07) if gk else ("#ffffff", 0.035 if nested else 0.05)
        gcol = gk[2] if gk else "#cfd9e5"
        if g.gutter:
            gtxt = "".join(f'<text class="gl" x="{f(x + 12)}" y="{f(y + 20 + i * 15)}" font-size="12" font-weight="700" letter-spacing="0.06em" '
                           f'fill="{gcol}">{_esc(ln)}</text>' for i, ln in enumerate(_wrap(gr["label"].upper(), max(8, int((g.gutter - 20) / 8.2)), 3)))
        else:
            anc, tx, ty, text, _bb = spots[gr["id"]]
            gtxt = (f'<text class="gl" x="{f(tx)}" y="{f(ty)}"' + (f' text-anchor="{anc}"' if anc != "start" else '')
                    + f' font-size="12" font-weight="700" letter-spacing="0.06em" fill="{gcol}">{_esc(text)}</text>')
        o.append(f'<g class="gf" data-group="{_esc(gr["id"])}"><rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="12" fill="{bfill}" fill-opacity="{bop}" '
                 f'stroke="{bstroke}" stroke-width="{1.4 if nested else 1.8}"' + (' stroke-dasharray="6 4"' if nested else '') + '/>' + gtxt + '</g>')
    o.extend(epaths)
    labels = _place_labels(g, spec, routed, extra=[v[4] for v in spots.values()])
    for n in spec["nodes"]:
        x, y, w, h = g.rects[n["id"]]
        k = n.get("kind", "process")
        _, fill, stroke, _ = KINDS.get(k, KINDS["process"])
        was = n.get("was")
        sw = 2.4 if n.get("focus") else 1.3
        o.append(f'<g class="n k-{k}{" was" if was else ""}" data-id="{_esc(n["id"])}" data-col="{int(g.pos[n["id"]][0])}" tabindex="0"><rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="10" '
                 f'fill="{"none" if was else fill}" stroke="{MUTED if was else stroke}" stroke-width="{sw}"'
                 + (' stroke-dasharray="5 4"' if was else '') + '/>')
        if not was:
            o.append(f'<rect x="{f(x + 3)}" y="{f(y + 8)}" width="3.5" height="{f(h - 16)}" rx="1.75" fill="{stroke}"/>')
        ty = y + 9 + g.fs_tag
        tag = kind_label(k, spec.get("lang")).upper() + (f" \u00b7 {n['tech']}" if n.get("tech") else "")
        ic = auto_icon(n, spec)
        tagw = w - 24 - (30 if ic else 0)
        if n.get("tech") and _tw(tag, g.fs_tag, 400, 0.05) > tagw:   # at 12 px kind + tech may not fit: keep the tech, the kind stays in the colour, the legend and the tooltip
            tag = str(n["tech"])
        o.append(f'<text class="tg" x="{f(x + 12)}" y="{f(ty)}" font-size="{g.fs_tag}" letter-spacing="0.05em" '
                 f'fill="{MUTED if was else _legible(stroke, fill)}">{_esc(_fit(tag, tagw, g.fs_tag, 400, 0.05))}</text>')
        if ic:
            o.append(_icon(ic, x + w - 30, y + 7, 22, stroke, "i-" + re.sub(r"[^A-Za-z0-9]", "", n["id"])))
        lab, subl = g.lines[n["id"]]
        cy = ty + g.lh + 1
        for ln in lab:
            o.append(f'<text class="lb" x="{f(x + 12)}" y="{f(cy)}" font-weight="600" fill="{MUTED if was else INK}">{_esc(ln)}</text>')
            cy += g.lh
        for ln in subl:
            o.append(f'<text class="sb" x="{f(x + 12)}" y="{f(cy)}" font-size="{g.fs_sub}" fill="{MUTED if was else INK2}">{_esc(ln)}</text>')
            cy += g.lh
        o.append('</g>')
    for lx, ly, lines, w, h, e in labels:
        col = EDGES[e.get("kind", "data")][2]
        o.append(f'<g class="el" data-from="{_esc(e["from"])}" data-to="{_esc(e["to"])}"><rect x="{f(lx - w / 2)}" y="{f(ly - h / 2)}" width="{f(w)}" height="{f(h)}" rx="7" '
                 f'fill="{BG}" fill-opacity="0.96" stroke="{col}" stroke-opacity="0.55"/>'
                 + "".join(f'<text x="{f(lx)}" y="{f(ly - h / 2 + 14.5 + i * LBL_LH)}" text-anchor="middle" font-size="12" font-weight="500" fill="{INK}">{_esc(ln)}</text>'
                           for i, ln in enumerate(lines)) + '</g>')
    for typ, k, lab, lx, ly in leg:
        if typ == "k":
            _, fill, stroke, _ = KINDS.get(k, KINDS["process"])
            o.append(f'<rect x="{f(lx)}" y="{f(ly - 10)}" width="12" height="12" rx="3" fill="{fill}" stroke="{stroke}"/>'
                     f'<text x="{f(lx + 17)}" y="{f(ly)}" font-size="12" fill="{INK2}">{_esc(lab)}</text>')
        else:
            _, dash, col = EDGES[k]
            o.append(f'<line x1="{f(lx)}" y1="{f(ly - 4)}" x2="{f(lx + 22)}" y2="{f(ly - 4)}" stroke="{col}" stroke-width="1.6"'
                     + (f' stroke-dasharray="{dash}"' if dash else '') + '/>'
                     f'<text x="{f(lx + 27)}" y="{f(ly)}" font-size="12" fill="{INK2}">{_esc(lab)}</text>')
    ny = leg_y + 22 * max(1, lrows)
    for nt in notes:
        o.append(f'<text x="{f(left)}" y="{f(ny)}" font-size="12" fill="{MUTED}">{_esc(nt)}</text>')
        ny += 18
    o.append('</svg>')
    cap = spec.get("caption") or title
    return (f'<figure class="ah-diagram" style="margin:0">' + "".join(o)
            + f'<figcaption style="color:{INK2};font-size:13px;margin-top:6px">{_esc(cap)}</figcaption></figure>')


# ---------------------------------------------------------------- Claude Docs widget (JSX)
def to_docs(spec: dict) -> str:
    g = _Geo(spec, "docs")
    used: set = set()
    ink, quiet, edge = "var(--cds-text-primary)", "var(--cds-text-secondary)", "var(--cds-chart-axis)"
    title, sub = spec.get("title", ""), spec.get("subtitle", "")
    kinds, eks = _legend_items(spec)
    leg_y = g.content_bottom + 24
    notes = spec.get("notes", [])
    H = leg_y + (20 if (kinds or eks) else 0) + 17 * len(notes) + 10
    f = lambda v: f"{v:.1f}".rstrip("0").rstrip(".")
    o = [f"export default () => <svg viewBox='0 0 760 {f(H)}' role='img' aria-label=\"{_esc(title)}\" fontSize='13'>",
         f"<defs><marker id='ah-arrow' viewBox='0 0 10 10' refX='9.6' refY='5' markerWidth='9' markerHeight='9' markerUnits='userSpaceOnUse' "
         f"orient='auto-start-reverse'><path d='M0 1.2L10 5L0 8.8L2.6 5Z' fill='{edge}'/></marker></defs>",
         f"<text data-claude-text-id='{_slug('title', used)}' x='24' y='26' fontSize='15' fontWeight='600' fill='{ink}'>{_jsx(title)}</text>"]
    if sub:
        o.append(f"<text data-claude-text-id='{_slug('subtitle', used)}' x='24' y='44' fontSize='12' fill='{quiet}'>{_jsx(sub)}</text>")
    for gr, (x, y, w, h) in g.frames:
        a = _slug("group-" + gr["id"], used)
        o.append(f"<g data-claude-anchor='{a}'><rect x='{f(x)}' y='{f(y)}' width='{f(w)}' height='{f(h)}' rx='10' fill='none' "
                 f"stroke='var(--cds-chart-grid)' strokeDasharray='5 4'/>"
                 + "".join(f"<text data-claude-text-id='{_slug('g-' + gr['id'] + ('' if i == 0 else f'-{i + 1}'), used)}' x='{f(x + 10)}' "
                           f"y='{f(y + 16 + i * 13)}' fontSize='12' fontWeight='600' fill='{quiet}'>{_jsx(ln)}</text>"
                           for i, ln in enumerate(_wrap(gr["label"], max(8, int((g.gutter - 16) / 6.2)), 3) if g.gutter else [gr["label"]]))
                 + "</g>")
    bi, labels, paths = 0, [], []
    for e in spec.get("edges", []):
        if e["from"] not in g.rects or e["to"] not in g.rects:
            continue
        ek = e.get("kind", "data")
        kind, pts, lxy, anc = g.route(e, bi)
        bi += kind == "back"
        dash = EDGES[ek][1]
        paths.append(f"<path d='{_path(kind, pts)}' markerEnd='url(#ah-arrow)'" + (f" strokeDasharray='{dash}'" if dash else "") + "/>")
        labels.append((e, kind, pts))
    if paths:
        o.append(f"<g data-claude-anchor='connectors' fill='none' stroke='{edge}' strokeWidth='1.25'>" + "".join(paths) + "</g>")
    for n in spec["nodes"]:
        x, y, w, h = g.rects[n["id"]]
        k = n.get("kind", "process")
        col = _docs_color(k)
        was = n.get("was")
        a = _slug("node-" + n["id"], used)
        sw = "2" if n.get("focus") else "1.25"
        fill = "none" if was or col == DOCS_GREY else col
        parts = [f"<g data-claude-anchor='{a}'><rect x='{f(x)}' y='{f(y)}' width='{f(w)}' height='{f(h)}' rx='8' fill='{fill}' "
                 f"fillOpacity='0.12' stroke='{DOCS_GREY if was else col}' strokeWidth='{sw}'" + (" strokeDasharray='4 3'" if was else "") + "/>"]
        ty = y + 9 + g.fs_tag
        tag = KINDS.get(k, KINDS["process"])[0].upper() + (f" \u00b7 {n['tech']}" if n.get("tech") else "")
        parts.append(f"<text data-claude-text-id='{_slug(n['id'] + '-kind', used)}' x='{f(x + 8)}' y='{f(ty)}' fontSize='12' "
                     f"fill='{quiet}'>{_jsx(tag[: int(w / 5.3)])}</text>")
        lab, subl = g.lines[n["id"]]
        cy = ty + g.lh + 1
        for i, ln in enumerate(lab):
            parts.append(f"<text data-claude-text-id='{_slug(n['id'] + ('' if i == 0 else f'-l{i + 1}'), used)}' x='{f(x + 8)}' "
                         f"y='{f(cy)}' fontWeight='600' fill='{quiet if was else ink}'>{_jsx(ln)}</text>")
            cy += g.lh
        for i, ln in enumerate(subl):
            parts.append(f"<text data-claude-text-id='{_slug(n['id'] + f'-sub{i + 1}', used)}' x='{f(x + 8)}' y='{f(cy)}' "
                         f"fontSize='12' fill='{quiet}'>{_jsx(ln)}</text>")
            cy += g.lh
        o.append("".join(parts) + "</g>")
    for lx, ly, lines, w, h, e in _place_labels(g, spec, labels, fs=12, maxc=22):
        base = f"edge-{e['from']}-{e['to']}"
        for i, ln in enumerate(lines):
            o.append(f"<text data-claude-text-id='{_slug(base + (f'-{i + 1}' if i else ''), used)}' x='{f(lx)}' y='{f(ly - h / 2 + 14.5 + i * LBL_LH)}' "
                     f"textAnchor='middle' fontSize='12' fill='{quiet}'>{_jsx(ln)}</text>")
    x = 24
    for k in kinds:
        lab = KINDS.get(k, KINDS["process"])[0]
        col = _docs_color(k)
        o.append(f"<g data-claude-anchor='{_slug('legend-' + k, used)}'><rect x='{f(x)}' y='{f(leg_y - 9)}' width='10' height='10' rx='2' "
                 f"fill='{col}' fillOpacity='{0.35 if col != DOCS_GREY else 0}' stroke='{col}'/><text data-claude-text-id='{_slug('key-' + k, used)}' "
                 f"x='{f(x + 14)}' y='{f(leg_y)}' fontSize='12' fill='{quiet}'>{_jsx(lab)}</text></g>")
        x += 14 + _tw(lab, 12) + 14
    for k in eks:
        lab, dash, _ = EDGES[k]
        o.append(f"<g data-claude-anchor='{_slug('legend-edge-' + k, used)}'><line x1='{f(x)}' y1='{f(leg_y - 4)}' x2='{f(x + 20)}' "
                 f"y2='{f(leg_y - 4)}' stroke='{edge}' strokeWidth='1.25'" + (f" strokeDasharray='{dash}'" if dash else "")
                 + f"/><text data-claude-text-id='{_slug('key-edge-' + k, used)}' x='{f(x + 24)}' y='{f(leg_y)}' fontSize='12' "
                 f"fill='{quiet}'>{_jsx(lab)}</text></g>")
        x += 24 + _tw(lab, 12) + 14
    ny = leg_y + 20
    for i, nt in enumerate(notes):
        o.append(f"<text data-claude-text-id='{_slug(f'note-{i + 1}', used)}' x='24' y='{f(ny)}' fontSize='12' fill='{quiet}'>{_jsx(nt)}</text>")
        ny += 17
    o.append("</svg>;")
    return "".join(o)


# ---------------------------------------------------------------- Slides section
SLIDES_CSS = ("@keyframes ah-rise{from{opacity:0;transform:translateY(14px)}}.ah-rise{animation:ah-rise .38s ease-out both}"
              "@keyframes ah-fade{from{opacity:0}}.ah-fade{animation:ah-fade .35s ease-out both}")


def to_slides(spec: dict, slide_id: str = "diagram") -> str:
    g = _Geo(spec, "slides")
    anim = bool(spec.get("animate"))
    axis = 1 if spec.get("layout") == "bands" else 0
    dn = {nid: 90 + int(round(p[axis])) * 110 for nid, p in g.pos.items()}
    A = (lambda cls, ms: f' class="{cls}"') if anim else (lambda cls, ms: "")
    D = (lambda ms: f"animation-delay:{ms}ms;") if anim else (lambda ms: "")
    title, sub = spec.get("title", ""), spec.get("subtitle", "")
    top0 = 128 + 70 + (44 if sub else 0) + 36
    budget = 920 - top0
    scale = min(1.0, budget / max(1.0, g.content_bottom))
    L = lambda v: round(128 + v)
    T = lambda v: round(top0 + v * scale)
    o = [f'<section id="{_esc(slide_id)}" style="padding:128px 128px 160px;background:{BG}">',
         f'<h2 style="margin:0;font-size:56px;line-height:1.1;color:{INK}">{_esc(title)}</h2>']
    if sub:
        o.append(f'<p style="margin:8px 0 0;font-size:28px;color:{INK2}">{_esc(sub)}</p>')
    for gr, (x, y, w, h) in g.frames:
        o.append(f'<div{A("ah-fade", 0)} style="{D(0)}position:absolute;left:{L(x)}px;top:{T(y)}px;width:{round(w)}px;height:{round(h * scale)}px;'
                 f'box-sizing:border-box;border:2px dashed {FRAME};border-radius:16px;background:#161c24"></div>')
    for gr, (x, y, w, h) in g.frames:
        gw = round((g.gutter - 36) if g.gutter else (w - 36))
        o.append(f'<p{A("ah-fade", 0)} style="{D(0)}position:absolute;left:{L(x + 18)}px;top:{T(y) + 8}px;width:{gw}px;margin:0;font-size:24px;'
                 f'line-height:1.2;{"" if g.gutter else "white-space:nowrap;"}color:{INK2}">{_esc(gr["label"])}</p>')
    for n in spec["nodes"]:
        x, y, w, h = g.rects[n["id"]]
        k = n.get("kind", "process")
        _, fill, stroke, _ = KINDS.get(k, KINDS["process"])
        was = n.get("was")
        lab, subl = g.lines[n["id"]]
        body = "<br>".join(f"<b>{_esc(ln)}</b>" for ln in lab)
        if subl:
            body += "<br>" + "<br>".join(f'<span style="color:{MUTED if was else INK2}">{_esc(ln)}</span>' for ln in subl)
        o.append(f'<p{A("ah-rise", 0)} style="{D(dn[n["id"]])}position:absolute;left:{L(x)}px;top:{T(y)}px;width:{round(w)}px;height:{round(h * scale)}px;'
                 f'box-sizing:border-box;margin:0;padding:12px 16px 12px 22px;border:{4 if n.get("focus") else 3}px {"dashed" if was else "solid"} '
                 f'{MUTED if was else stroke};border-left-width:{3 if was else 12}px;border-radius:14px;background:{BG if was else fill};color:{MUTED if was else INK};'
                 f'font-size:24px;line-height:1.2">{body}</p>')
    bi, labels = 0, []
    for e in spec.get("edges", []):
        if e["from"] not in g.rects or e["to"] not in g.rects:
            continue
        ek = e.get("kind", "data")
        kind, pts, lxy, anc = g.route(e, bi)
        bi += kind == "back"
        col = EDGES[ek][2]
        ed = max(dn.get(e["from"], 0), dn.get(e["to"], 0)) + 140
        dash = ("border-style:dashed;" if EDGES[ek][1] else "") + D(ed)
        (x1, y1), (x2, y2) = pts[0], pts[-1]
        if kind == "straight":
            o.append(f'<x-connector{A("ah-fade", 0)} x1="{L(x1)}" y1="{T(y1)}" x2="{L(x2)}" y2="{T(y2)}" style="{dash}color:{col};border-width:3px"></x-connector>')
        elif kind in ("back", "elbow"):
            segs = list(zip(pts, pts[1:]))
            for i, (a, b) in enumerate(segs):
                hd = "end" if i == len(segs) - 1 else "none"
                o.append(f'<x-connector{A("ah-fade", 0)} x1="{L(a[0])}" y1="{T(a[1])}" x2="{L(b[0])}" y2="{T(b[1])}" head="{hd}" '
                         f'style="{dash}color:{col};border-width:3px"></x-connector>')
        elif kind == "curve-h":
            xm = x1 + (24 if x2 > x1 else -24)
            for a, b, hd in (((x1, y1), (xm, y1), "none"), ((xm, y1), (xm, y2), "none"), ((xm, y2), (x2, y2), "end")):
                o.append(f'<x-connector{A("ah-fade", 0)} x1="{L(a[0])}" y1="{T(a[1])}" x2="{L(b[0])}" y2="{T(b[1])}" head="{hd}" '
                         f'style="{dash}color:{col};border-width:3px"></x-connector>')
            lxy = ((xm + x2) / 2, y2 - 6)
        else:  # curve-v
            ym = (y1 + y2) / 2
            for a, b, hd in (((x1, y1), (x1, ym), "none"), ((x1, ym), (x2, ym), "none"), ((x2, ym), (x2, y2), "end")):
                o.append(f'<x-connector{A("ah-fade", 0)} x1="{L(a[0])}" y1="{T(a[1])}" x2="{L(b[0])}" y2="{T(b[1])}" head="{hd}" '
                         f'style="{dash}color:{col};border-width:3px"></x-connector>')
            lxy = (max(x1, x2) + 12, ym - 34)
            anc = "start"
        if e.get("label"):
            labels.append((lxy, anc, e["label"], ed))
    for (lx, ly), anc, text, ed in labels:
        w = round(_tw(text, 24) + 12)
        left = L(lx - w / 2) if anc == "middle" else L(lx)
        o.append(f'<p{A("ah-fade", 0)} style="{D(ed)}position:absolute;left:{left}px;top:{T(ly) - 30}px;width:{w}px;margin:0;font-size:24px;line-height:1.2;'
                 f'white-space:nowrap;text-align:{"center" if anc == "middle" else "left"};color:{INK2}">{_esc(text)}</p>')
    kinds, eks = _legend_items(spec)
    x = 128
    for k in kinds[:6]:
        lab, fill, stroke, _ = KINDS.get(k, KINDS["process"])
        o.append(f'<x-shape kind="rounded" style="position:absolute;left:{x}px;top:{1080 - 64 - 26}px;width:24px;height:24px;background:{stroke}"></x-shape>')
        o.append(f'<p style="position:absolute;left:{x + 34}px;top:{1080 - 64 - 30}px;width:{round(_tw(lab, 24) + 8)}px;margin:0;'
                 f'font-size:24px;line-height:1.2;white-space:nowrap;color:{INK2}">{_esc(lab)}</p>')
        x += 34 + round(_tw(lab, 24)) + 40
    notes = spec.get("notes", [])
    aside = " ".join([key_text(spec)] + notes + ([f"Edges: {', '.join(EDGES[k][0] + (' (dashed)' if EDGES[k][1] else '') for k in eks)}."] if eks else []))
    if aside:
        o.append(f"<aside>{_esc(aside)[:3900]}</aside>")
    o.append("</section>")
    if anim:
        o.insert(0, f"<!-- add once to project/deck.css: {SLIDES_CSS} -->")
    count = sum(s.count("<p") + s.count("<x-") + s.count("<div") for s in o)
    if count > 190:
        o.insert(0, f"<!-- warning: {count} elements; Slides allows 200: split the diagram -->")
    return "\n".join(o)


# ---------------------------------------------------------------- Mermaid
def to_mermaid(spec: dict) -> str:
    ids = {n["id"]: re.sub(r"[^A-Za-z0-9_]", "_", n["id"]) for n in spec["nodes"]}
    q = lambda s: (s or "").replace('"', "#quot;")
    o = ["%%{init: {'theme':'base','themeVariables':{'darkMode':true,'background':'%s','primaryColor':'#18202a',"
         "'primaryTextColor':'%s','lineColor':'%s','fontFamily':'Inter, sans-serif'}}}%%" % (BG, INK, EDGE),
         f"%% {spec.get('title', '')}",
         "flowchart " + ("TB" if spec.get("layout") == "bands" else "LR")]
    members = {}
    for n in spec["nodes"]:
        members.setdefault(n.get("group"), []).append(n)
    def node_line(n):
        lab = f"<b>{q(n.get('label', n['id']))}</b>" + (f"<br/><small>{q(n['sub'])}</small>" if n.get("sub") else "")
        return f'    {ids[n["id"]]}["{lab}"]'
    for gr in spec.get("groups", []):
        if members.get(gr["id"]):
            o.append(f'  subgraph {re.sub(r"[^A-Za-z0-9_]", "_", gr["id"])}["{q(gr["label"])}"]')
            o += [node_line(n) for n in members[gr["id"]]]
            o.append("  end")
    o += [node_line(n) for n in members.get(None, [])]
    dashed = []
    for i, e in enumerate(spec.get("edges", [])):
        arrow = "-.->" if EDGES.get(e.get("kind", "data"), EDGES["data"])[1] else "-->"
        lab = f'|"{q(e["label"])}"|' if e.get("label") else ""
        o.append(f"  {ids[e['from']]} {arrow}{lab} {ids[e['to']]}")
    for k, (_, fill, stroke, _) in KINDS.items():
        if any(n.get("kind", "process") == k for n in spec["nodes"]):
            o.append(f"  classDef {k} fill:{fill},stroke:{stroke},color:{INK}")
            o.append(f"  class {','.join(ids[n['id']] for n in spec['nodes'] if n.get('kind', 'process') == k)} {k}")
    return "\n".join(o)


# ---------------------------------------------------------------- views: overview first, then one view per group
def views(spec: dict, max_nodes: int = 12) -> list[dict]:
    """Big diagram -> [overview with top-level groups collapsed into one box each] + [one view per group with its
    1-hop context]. Small or ungrouped diagrams -> [spec]. Used for Docs (one widget each) and Slides (one slide each)."""
    groups = spec.get("groups") or []
    tops = [gg for gg in groups if not gg.get("parent")]
    if spec.get("type") or len(spec["nodes"]) <= max_nodes or len(tops) < 2:
        return [spec]
    par = {gg["id"]: gg.get("parent") for gg in groups}

    def topg(gid):
        seen = set()
        while gid and par.get(gid) and gid not in seen:
            seen.add(gid)
            gid = par[gid]
        return gid
    owner = {n["id"]: topg(n.get("group")) for n in spec["nodes"]}
    pos, _, _ = _grid(spec)
    axis = 1 if spec.get("layout") == "bands" else 0
    ov = []
    for i, gg in enumerate(tops):
        mem = [n for n in spec["nodes"] if owner[n["id"]] == gg["id"]]
        if not mem:
            continue
        ks = [n.get("kind", "process") for n in mem]
        ov.append({"id": gg["id"], "label": gg["label"], "kind": max(set(ks), key=ks.count),
                   "sub": f"{len(mem)}: " + ", ".join(n.get("label", n["id"]) for n in mem[:3]) + (" ..." if len(mem) > 3 else ""),
                   "col": round(sum(pos[n["id"]][axis] for n in mem) / len(mem))})
    for n in spec["nodes"]:
        if not owner[n["id"]]:
            ov.append({**n, "col": int(pos[n["id"]][axis])})
    agg = {}
    for e in spec.get("edges", []):
        a, b = owner.get(e["from"]) or e["from"], owner.get(e["to"]) or e["to"]
        if a != b:
            agg.setdefault((a, b), []).append(e)
    ovs = {"title": spec.get("title", ""), "subtitle": "Overview: " + (spec.get("subtitle") or f"{len(spec['nodes'])} elements in {len(tops)} groups"),
           "layout": "flow", "nodes": ov, "notes": spec.get("notes", []),
           "edges": [{"from": a, "to": b, "kind": es[0].get("kind", "data"),
                      "label": (es[0].get("label") or "") + (f" +{len(es) - 1}" if len(es) > 1 else "")} for (a, b), es in agg.items()]}
    out = [ovs]
    for gg in tops:
        ids = {n["id"] for n in spec["nodes"] if owner[n["id"]] == gg["id"]}
        if not ids:
            continue
        ctx = {}
        for e in spec.get("edges", []):
            if (e["from"] in ids) != (e["to"] in ids):
                other = e["to"] if e["from"] in ids else e["from"]
                ctx[other] = "out" if e["from"] in ids else "in"
        cols = [int(pos[i][axis]) for i in ids]
        c0, c1 = min(cols), max(cols)
        nodes = [{**n, "col": int(pos[n["id"]][axis]) - c0 + 1, "group": n.get("group") if n.get("group") in [gg["id"]] + [x["id"] for x in groups if topg(x["id"]) == gg["id"]] else None}
                 for n in spec["nodes"] if n["id"] in ids]
        for k in nodes:
            k.pop("row", None)
        for oid, d in ctx.items():
            on = next(n for n in spec["nodes"] if n["id"] == oid)
            nodes.append({"id": oid, "label": on.get("label", oid), "sub": "context", "kind": "external", "col": 0 if d == "in" else c1 - c0 + 2})
        keep = ids | set(ctx)
        out.append({"title": f"{gg['label']}: zoom", "subtitle": spec.get("title", ""), "layout": "flow",
                    "groups": [x for x in groups if x["id"] == gg["id"] or topg(x["id"]) == gg["id"]], "nodes": nodes,
                    "edges": [e for e in spec.get("edges", []) if e["from"] in keep and e["to"] in keep and (e["from"] in ids or e["to"] in ids)],
                    "notes": spec.get("notes", [])})
    return out


def _flat_nodes(spec):
    t = spec.get("type")
    from . import diagram_pm as PM
    from . import diagram_biz as BZ
    if t in PM.KINDS:
        return PM.flat_nodes(spec)
    if t in BZ.KINDS:
        return []
    if t == "er":
        return [{"id": e["id"], "label": e.get("label", e["id"]), "kind": e.get("kind", "entity"), "sub": ", ".join(f["name"] for f in e.get("fields", [])[:6])} for e in spec["entities"]]
    if t == "sequence":
        return [{"id": p["id"], "label": p.get("label", p["id"]), "kind": p.get("kind", "person")} for p in spec["participants"]]
    if t == "timeline":
        return [{"id": it.get("id", f"i{i}"), "label": it["label"], "kind": it.get("kind", "env"), "sub": f"{it['start']} -> {it.get('end', '')}"} for i, it in enumerate(spec["items"])]
    if t == "matrix":
        return [{"id": r if isinstance(r, str) else r["id"], "label": r if isinstance(r, str) else r["label"], "kind": "process"} for r in spec["rows"]]
    return [{k: n[k] for k in ("id", "label", "sub", "tech", "kind", "detail", "refs", "link", "was") if k in n} for n in spec.get("nodes", [])]


def _flat_edges(spec):
    t = spec.get("type")
    from . import diagram_pm as PM
    from . import diagram_biz as BZ
    if t in PM.KINDS:
        return PM.flat_edges(spec)
    if t in BZ.KINDS:
        return []
    if t == "er":
        return [{"from": r["from"], "to": r["to"], "label": r.get("label", r.get("card", ""))} for r in spec.get("rels", [])]
    if t == "sequence":
        return [{"from": m["from"], "to": m["to"], "label": m.get("label", "")} for m in spec["messages"] if m["from"] != m["to"]]
    if t == "tree":
        return [{"from": n["parent"], "to": n["id"]} for n in spec["nodes"] if n.get("parent")]
    return [{k: e[k] for k in ("from", "to", "label", "kind") if k in e} for e in spec.get("edges", [])]


_ANIM_CSS = """.ah-anim:not(.ah-play) .n,.ah-anim:not(.ah-play) .e,.ah-anim:not(.ah-play) .el,.ah-anim:not(.ah-play) .draw,.ah-anim:not(.ah-play) .sweep,.ah-anim:not(.ah-play) .fade,.ah-anim:not(.ah-play) .pop{opacity:0}
.ah-play .n{animation:ah-rise .55s cubic-bezier(.2,.7,.2,1) var(--d,0ms) both,ah-wave 5.2s ease-in-out calc(var(--d,0ms)*3 + 2s) infinite}.ah-play .e,.ah-play .el{animation:ah-fade .6s ease-out .35s both}
.ah-play .grow{transform-box:fill-box;transform-origin:0 50%;animation:ah-gx .7s cubic-bezier(.2,.7,.2,1) var(--d,0ms) both,ah-breathe 3.6s ease-in-out 1.6s infinite}
.ah-play .grow-y{transform-box:fill-box;transform-origin:50% 100%;animation:ah-gy .6s cubic-bezier(.2,.7,.2,1) both,ah-breathe 3.6s ease-in-out 1.6s infinite}
.ah-play .draw{stroke-dasharray:1 1;animation:ah-draw 1.3s ease-out .2s both,ah-breathe 3.6s ease-in-out 2s infinite}.ah-play .sweep{stroke-dasharray:1 1;animation:ah-draw .9s ease-out calc(var(--i,0)*140ms) both,ah-breathe 3.6s ease-in-out 2s infinite}
.ah-play .fade{animation:ah-fade .8s ease-out both,ah-breathe 3.6s ease-in-out 2s infinite}.ah-play .pop{transform-box:fill-box;transform-origin:50% 50%;animation:ah-fade .35s ease-out 1.3s both,ah-beat 2.4s ease-in-out 2s infinite}
@keyframes ah-rise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}@keyframes ah-fade{from{opacity:0}to{opacity:1}}
@keyframes ah-gx{from{transform:scaleX(0)}to{transform:none}}@keyframes ah-gy{from{transform:scaleY(0)}to{transform:none}}
@keyframes ah-draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}
/* motion never stops. After its entrance every moving mark keeps a quiet loop; the still state stays readable, the motion switch and reduced-motion stop it. */
@keyframes ah-wave{0%,70%,100%{opacity:1}35%{opacity:.78}}@keyframes ah-breathe{0%,100%{opacity:1}50%{opacity:.72}}@keyframes ah-beat{0%,100%{transform:scale(1)}50%{transform:scale(1.18)}}
.pulse{fill:none;stroke-linecap:round;opacity:0;pointer-events:none;transition:opacity .5s}svg.flow .pulse{opacity:.95;animation:ah-pulse 2.6s linear infinite}svg.flow .pulse.wide{opacity:.6}svg.focus .pulse:not(.on){opacity:.06}@keyframes ah-pulse{from{stroke-dashoffset:0}to{stroke-dashoffset:-1.6}}
.n,.e,.el,.sb,.tg{transition:opacity .25s}svg.focus .n:not(.on),svg.focus .e:not(.on),svg.focus .el:not(.on){opacity:.14}
.n[data-link],.n[tabindex]{cursor:pointer}.n:focus{outline:none}.n:focus-visible>rect:first-of-type{stroke:#fff;stroke-width:2.4}.n.sel>rect:first-of-type{stroke:#fff;stroke-width:2.6}
svg.lod-mid .sb{opacity:0}svg.lod-far .sb,svg.lod-far .tg,svg.lod-far .el{opacity:0}.hide{display:none}
html.ah-still svg *{animation:none!important;transition:none!important}
@media(prefers-reduced-motion:reduce){svg *{animation:none!important;transition:none!important}}"""

_BOARD_CSS = """figure.ah-fig{margin:18px 0;background:#0f1419;border:1px solid #2a3441;border-radius:14px;padding:12px 14px 12px}
.ah-fh{display:flex;flex-wrap:wrap;gap:6px 8px;align-items:center;margin:0 0 8px}
.ah-chip{font:600 12px/1.4 Inter,system-ui,sans-serif;padding:2px 9px;border-radius:999px;border:1px solid #2f3a48;color:#b3c1d1;white-space:nowrap}
.ah-chip.a{color:#8fd3ff;border-color:#2d5a73}.ah-chip.i{color:#b8f5d0;border-color:#2f6b4c}.ah-chip.s{color:#cdd6e0}.ah-chip.t{color:#f6c177;border-color:#6b5426}
.ah-why{font-size:13px;color:#b3c1d1;flex:1 1 260px;min-width:0}
.ah-open{margin-left:auto;font:600 13px Inter,system-ui,sans-serif;min-height:36px;border-radius:9px;border:1px solid #2f6b4c;background:#13241c;color:#b8f5d0;padding:6px 12px;cursor:pointer}
.ah-open:focus-visible{outline:3px solid #b8f5d0;outline-offset:2px}
.ah-sv{overflow-x:auto;overscroll-behavior-x:contain}.ah-sv svg{display:block;margin:0 auto}.ah-chip.w{display:none;color:#f6c177;border-color:#6b5426}.ah-wide .ah-chip.w{display:inline-flex}figure.ah-fig.wide{--fw:min(calc(var(--vbw) * 1px + 30px),calc(100vw - 48px));width:var(--fw);max-width:none;margin-left:calc((100% - var(--fw)) / 2)}
figure.ah-fig>figcaption{color:#e6edf3;font-size:15px;line-height:1.5;margin-top:8px}figure.ah-fig>figcaption b{color:#b8f5d0}
.ah-tip{position:fixed;z-index:70;max-width:340px;background:#0b1016;border:1px solid #3a4656;color:#e6edf3;font:13px/1.45 Inter,system-ui,sans-serif;
padding:7px 10px;border-radius:8px;pointer-events:none;display:none;box-shadow:0 8px 28px #000a}
.ah-x{position:fixed;inset:0;z-index:60;background:#0b0f14;display:flex;flex-direction:column;color:#e6edf3;font:14px/1.45 Inter,system-ui,sans-serif}
.ah-x[hidden]{display:none}.ah-x .bar{display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:8px 14px;border-bottom:1px solid #2c3644}
.ah-x .xt{font-size:15px;margin-right:8px}.ah-x .bar button,.ah-x .bar input{background:#161c24;color:#e6edf3;border:1px solid #2c3644;border-radius:8px;padding:6px 10px;font:inherit;min-height:38px}
.ah-x .bar button{cursor:pointer}.ah-x .bar button[aria-pressed=false]{color:#7d8ca0}.ah-x .bar input{width:180px}.ah-x .bar .x{margin-left:auto;border-color:#6b5426;color:#f6c177}
.ah-x .cap{flex-basis:100%;color:#a9b7c6;font-size:13px;min-height:1.3em}.ah-x .cap b{color:#e6edf3}
.ah-x main{flex:1;display:grid;grid-template-columns:minmax(0,1fr) 300px;min-height:0}@media(max-width:900px){.ah-x main{grid-template-columns:1fr}.ah-x aside{display:none}}
.ah-x .stage{position:relative;overflow:hidden;cursor:grab;touch-action:none}.ah-x .stage:active{cursor:grabbing}.ah-x .stage>svg{width:100%;height:100%;max-width:none}
.ah-x .mm{position:absolute;right:12px;bottom:12px;width:210px;height:140px;background:#0b1016e6;border:1px solid #2c3644;border-radius:10px;overflow:hidden}
.ah-x .mm .vp{fill:#4f9cf922;stroke:#4f9cf9;stroke-width:3;vector-effect:non-scaling-stroke}
.ah-x aside{border-left:1px solid #2c3644;padding:16px;background:#161c24;overflow:auto}.ah-x aside .k{font-size:11px;letter-spacing:.05em;text-transform:uppercase;color:#8fd3ff}
.ah-x aside h2{margin:4px 0 8px;font-size:17px}.ah-x aside ul{padding-left:18px}.ah-x aside .hint{color:#7d8ca0}.ah-x aside a{color:#b8f5d0}
html.ah-lock{overflow:hidden}"""

_PAGE_CSS = """:root{color-scheme:dark;--bg:#0f1419;--panel:#161c24;--line:#2c3644;--ink:#e6edf3;--ink2:#a9b7c6;--mute:#6b7a8c;--acc:#4f9cf9}
*{box-sizing:border-box}html,body{height:100%}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 Inter,ui-sans-serif,system-ui,sans-serif;display:flex;flex-direction:column}
header{padding:16px 22px 6px}header h1{margin:0;font-size:19px;font-weight:650}header p{margin:3px 0 0;color:var(--ink2)}
.bar{display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:8px 22px;border-bottom:1px solid var(--line)}
.bar button,.bar input{background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:8px;padding:5px 10px;font:inherit;min-height:34px}
.bar button{cursor:pointer}.bar button[aria-pressed=false]{color:var(--mute);text-decoration:line-through}.bar input{width:170px}
.cap{flex-basis:100%;color:var(--ink2);min-height:1.4em;font-size:13px}.cap b{color:var(--ink)}
main{flex:1;display:grid;grid-template-columns:1fr 310px;min-height:0}@media(max-width:900px){main{grid-template-columns:1fr}aside{display:none}}
.stage{position:relative;overflow:hidden;cursor:grab;min-height:62vh;touch-action:none}.stage:active{cursor:grabbing}.stage>svg{width:100%;height:100%;max-width:none}
.mm{position:absolute;right:12px;bottom:12px;width:220px;height:150px;background:#0b1016e6;border:1px solid var(--line);border-radius:10px;overflow:hidden}
.mm .vp{fill:#4f9cf922;stroke:#4f9cf9;stroke-width:3;vector-effect:non-scaling-stroke}
aside{border-left:1px solid var(--line);padding:18px;background:var(--panel);overflow:auto}aside .k{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--acc)}
aside h2{margin:4px 0 8px;font-size:17px}aside ul{padding-left:18px;margin:6px 0}aside .refs,aside .hint{color:var(--mute);font-size:12px}aside a{color:#b8f5d0}"""

_AHV_JS = r"""(()=>{if(window.AHV)return;const RM=matchMedia('(prefers-reduced-motion: reduce)'),NS='http://www.w3.org/2000/svg';
const still=()=>RM.matches||document.documentElement.classList.contains('ah-still');
const TX={en:{play:'Play tour',pause:'Pause',prev:'Prev',next:'Next',fit:'Fit',copy:'Copy SVG',copied:'SVG copied',nocopy:'Copy was refused here',close:'Close (Esc)',search:'Search (/)',flow:'Flow',
hint:'Scroll to zoom, drag to pan, double-click a group to enter it. Hover a box to see where it comes from and goes; click to pin it. Tour: Play.',up:'Upstream',down:'Downstream',nomatch:'No match: ',overview:'Overview',open:'Open'},
pt:{play:'Tour guiado',pause:'Pausar',prev:'Anterior',next:'Próximo',fit:'Ajustar',copy:'Copiar SVG',copied:'SVG copiado',nocopy:'A cópia foi recusada aqui',close:'Fechar (Esc)',search:'Buscar (/)',flow:'Fluxo',
hint:'Role para dar zoom, arraste para mover, duplo clique num grupo para entrar nele. Passe o mouse numa caixa para ver de onde vem e para onde vai; clique para fixar. Tour: setas.',up:'Vem de',down:'Vai para',nomatch:'Nada encontrado: ',overview:'Visão geral',open:'Abrir'}};
const T=D=>TX[D&&D.lang==='pt'?'pt':'en'],mk=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
function graph(D){const out={},inn={};(D.edges||[]).forEach(e=>{(out[e.from]=out[e.from]||[]).push(e.to);(inn[e.to]=inn[e.to]||[]).push(e.from)});return{out,inn}}
const reach=(id,adj)=>{const s=new Set([id]),q=[id];while(q.length){const x=q.shift();(adj[x]||[]).forEach(y=>{if(!s.has(y)){s.add(y);q.push(y)}})}return s};
function lighter(svg,G){return ids=>{if(!ids){svg.classList.remove('focus');return}ids=[].concat(ids);const up=new Set(),dn=new Set();
ids.forEach(id=>{reach(id,G.inn).forEach(x=>up.add(x));reach(id,G.out).forEach(x=>dn.add(x))});const on=new Set([...up,...dn]);svg.classList.add('focus');
svg.querySelectorAll('.n').forEach(g=>g.classList.toggle('on',on.has(g.dataset.id)));
svg.querySelectorAll('.e,.el,.pulse').forEach(p=>{const a=p.dataset.from,b=p.dataset.to;p.classList.toggle('on',!a||(up.has(a)&&up.has(b))||(dn.has(a)&&dn.has(b)))})}}
let tipEl=null;function showTip(t,x,y){if(!tipEl){tipEl=mk('div','ah-tip');tipEl.setAttribute('role','tooltip');document.body.append(tipEl)}tipEl.textContent=t;tipEl.style.display='block';
const r=tipEl.getBoundingClientRect();let L=x+14,P=y+16;if(L+r.width>innerWidth-8)L=x-r.width-14;if(P+r.height>innerHeight-8)P=y-r.height-12;tipEl.style.left=Math.max(4,L)+'px';tipEl.style.top=Math.max(4,P)+'px'}
function hideTip(){if(tipEl)tipEl.style.display='none'}
function stagger(svg){svg.querySelectorAll('.n').forEach((g,i)=>{const s=g.dataset.seq!=null?+g.dataset.seq*70:(g.dataset.col!=null?+g.dataset.col*110:i*40);g.style.setProperty('--d',Math.min(1400,s)+'ms')})}
function links(svg){svg.querySelectorAll('[data-link]').forEach(g=>{if(g.parentNode.nodeName==='a')return;const a=document.createElementNS(NS,'a');a.setAttribute('href',g.dataset.link);
a.setAttribute('target','_blank');a.setAttribute('rel','noopener');g.parentNode.insertBefore(a,g);a.append(g)})}
const geo=e=>{const n=e.nodeName.toLowerCase();if(n==='path')return e.getAttribute('d');if(n==='line')return'M'+e.getAttribute('x1')+' '+e.getAttribute('y1')+'L'+e.getAttribute('x2')+' '+e.getAttribute('y2');
if(n==='polyline'){const p=(e.getAttribute('points')||'').trim().split(/[\s,]+/);let d='';for(let k=0;k+1<p.length;k+=2)d+=(k?'L':'M')+p[k]+' '+p[k+1];return d}return null};
const tint=c=>{const m=(c||'').match(/\d+(\.\d+)?/g);return m&&m.length>2?'rgb('+m.slice(0,3).map(v=>Math.round(+v+(255-v)*.5)).join(',')+')':'#e6edf3'};
function pulses(svg){if(svg.dataset.pz)return;svg.dataset.pz='1';let i=0;const seen=new Set();
const add=(src,ref,o)=>{if(!src||seen.has(src))return;seen.add(src);const d=geo(src);if(!d)return;const p=document.createElementNS(NS,'path');
p.setAttribute('d',d);p.setAttribute('pathLength','1');p.setAttribute('class','pulse'+(o.wide?' wide':''));p.setAttribute('aria-hidden','true');
if(ref&&ref.dataset){if(ref.dataset.from)p.dataset.from=ref.dataset.from;if(ref.dataset.to)p.dataset.to=ref.dataset.to}
let len=0;try{len=src.getTotalLength()}catch(e){}if(!len)len=100;
const cs=getComputedStyle(src),sw=parseFloat(cs.strokeWidth)||1.6,D=Math.min(.34,Math.max(.035,(o.wide?16:24)/len)),T=Math.min(6,Math.max(1.6,1.6*len/200));
p.setAttribute('stroke',o.wide?'#ffffff':tint(cs.stroke));p.setAttribute('stroke-width',String(o.wide?Math.min(4,Math.max(2,o.w*.2)):Math.max(3,sw+1.6)));
p.style.strokeDasharray=D.toFixed(4)+' '+(1.6-D).toFixed(4);p.style.animationDuration=T.toFixed(2)+'s';p.style.animationDelay=(-((i++*0.53)%T)).toFixed(2)+'s';src.after(p)};
svg.querySelectorAll('.e').forEach(e=>{if(e.matches('.nd,.e-was,.e-flow'))return;add(/^(path|line|polyline)$/i.test(e.nodeName)?e:(e.querySelector('[marker-end]')||e.querySelector('path,line,polyline')),e,{})});
svg.querySelectorAll('[marker-end]').forEach(m=>{if(m.closest('defs,marker,.nd,.e-was')||m.classList.contains('pulse'))return;add(m,m.closest('.e'),{})});
svg.querySelectorAll('.fl').forEach(f=>add(f,f,{wide:1,w:parseFloat(f.dataset.w)||8}))}
const live=svg=>svg.classList.toggle('flow',!still()&&svg.dataset.flow!=='0'&&svg.dataset.vis==='1');
function wide(fig){const sv=fig.querySelector('.ah-sv');if(!sv)return;const chk=()=>fig.classList.toggle('ah-wide',sv.scrollWidth>sv.clientWidth+4);chk();if(window.ResizeObserver)new ResizeObserver(chk).observe(sv)}
function hover(svg,D){const G=graph(D),light=lighter(svg,G),has=(D.edges||[]).length>0,xh=svg.querySelector('.xh');
svg.addEventListener('pointerover',ev=>{const t=ev.target.closest('[data-tip]'),n=ev.target.closest('.n');if(t)showTip(t.dataset.tip,ev.clientX,ev.clientY);else hideTip();if(has)light(n?n.dataset.id:null)});
svg.addEventListener('pointermove',ev=>{const t=ev.target.closest('[data-tip]');if(t)showTip(t.dataset.tip,ev.clientX,ev.clientY);const h=ev.target.closest('.hx');
if(h&&xh){xh.setAttribute('x1',h.dataset.cx);xh.setAttribute('x2',h.dataset.cx);xh.setAttribute('opacity','.6')}});
svg.addEventListener('pointerleave',()=>{hideTip();if(has)light(null);if(xh)xh.setAttribute('opacity','0')});
svg.addEventListener('focusin',ev=>{const n=ev.target.closest('.n');if(!n)return;if(has)light(n.dataset.id);const t=n.dataset.tip?n:n.querySelector('[data-tip]');
if(t){const r=n.getBoundingClientRect();showTip(t.dataset.tip,r.right,r.top)}});svg.addEventListener('focusout',()=>{hideTip();if(has)light(null)})}
function enhance(fig){const svg=fig.querySelector('svg');if(!svg||svg.dataset.ah)return;svg.dataset.ah='1';let D={};const s=fig.querySelector('script.ah-fd');
if(s)try{D=JSON.parse(s.textContent)}catch(e){}stagger(svg);links(svg);hover(svg,D);pulses(svg);svg.dataset.flow=D.flow===false?'0':'1';wide(fig);
if(!still())svg.classList.add('ah-anim');
const io=new IntersectionObserver(es=>es.forEach(e=>{svg.dataset.vis=e.isIntersecting?'1':'0';if(!e.isIntersecting){svg.classList.remove('flow');return}
if(svg.classList.contains('ah-play'))live(svg);else{svg.classList.add('ah-play');setTimeout(()=>live(svg),still()?0:950)}}),{threshold:0,rootMargin:'0px 0px -6% 0px'});io.observe(svg)
const b=fig.querySelector('.ah-open');if(b)b.addEventListener('click',()=>explore(fig,D,b))}
function mount(root,D){const L=T(D),stage=root.querySelector('.stage'),svg=stage.querySelector('svg'),A=root.querySelector('aside'),cap=root.querySelector('.cap'),
B=s=>root.querySelector('[data-act="'+s+'"]')||{},offs=[],on=(el,ev,fn,o)=>{el.addEventListener(ev,fn,o);offs.push(()=>el.removeEventListener(ev,fn,o))};
const vb0=svg.viewBox.baseVal,V0={x:vb0.x,y:vb0.y,w:vb0.width,h:vb0.height};let V={...V0};svg.setAttribute('preserveAspectRatio','xMidYMid meet');svg.removeAttribute('style');pulses(svg);
const N=new Map((D.nodes||[]).map(n=>[n.id,n])),G=graph(D),light=lighter(svg,G),mm=root.querySelector('.mm'),mini=svg.cloneNode(true);
mini.querySelectorAll('text,.pulse').forEach(t=>t.remove());mini.style.cssText='width:100%;height:100%';const vp=document.createElementNS(NS,'rect');vp.setAttribute('class','vp');mini.append(vp);if(mm)mm.replaceChildren(mini);
function lod(){const k=svg.clientWidth/V.w;svg.classList.toggle('lod-far',k<0.55);svg.classList.toggle('lod-mid',k>=0.55&&k<0.85)}
function apply(){svg.setAttribute('viewBox',[V.x,V.y,V.w,V.h].join(' '));vp.setAttribute('x',V.x);vp.setAttribute('y',V.y);vp.setAttribute('width',V.w);vp.setAttribute('height',V.h);lod()}
let anim=null,timer=null,pinned=null,ti=-1;
function go(Tg,ms=550){if(anim)cancelAnimationFrame(anim);if(still())ms=0;const S={...V},t0=performance.now(),ease=t=>t<.5?4*t*t*t:1-Math.pow(-2*t+2,3)/2;
const step=now=>{const t=ms?Math.min(1,(now-t0)/ms):1,k=ease(t);for(const p of['x','y','w','h'])V[p]=S[p]+(Tg[p]-S[p])*k;apply();if(t<1)anim=requestAnimationFrame(step)};anim=requestAnimationFrame(step)}
function fitBox(b,pad=40){const r=(svg.clientWidth/svg.clientHeight)||1.6;let w=b.width+pad*2,h=b.height+pad*2;if(w/h<r)w=h*r;else h=w/r;return{x:b.x+b.width/2-w/2,y:b.y+b.height/2-h/2,w,h}}
function boxOf(ids){let x1=1e9,y1=1e9,x2=-1e9,y2=-1e9;ids.forEach(id=>{const g=svg.querySelector('.n[data-id="'+CSS.escape(id)+'"]');if(!g)return;const b=g.getBBox();
x1=Math.min(x1,b.x);y1=Math.min(y1,b.y);x2=Math.max(x2,b.x+b.width);y2=Math.max(y2,b.y+b.height)});return x1<1e9?{x:x1,y:y1,width:x2-x1,height:y2-y1}:null}
const pt=ev=>{const r=svg.getBoundingClientRect(),s=Math.max(V.w/r.width,V.h/r.height),ox=(r.width-V.w/s)/2,oy=(r.height-V.h/s)/2;return{x:V.x+(ev.clientX-r.left-ox)*s,y:V.y+(ev.clientY-r.top-oy)*s,s}};
on(stage,'wheel',ev=>{ev.preventDefault();const p=pt(ev),f=Math.exp(ev.deltaY*0.0015),w=Math.min(V0.w*1.3,Math.max(V0.w/14,V.w*f)),k=w/V.w;V={x:p.x-(p.x-V.x)*k,y:p.y-(p.y-V.y)*k,w,h:V.h*k};apply()},{passive:false});
let drag=null;on(stage,'pointerdown',ev=>{if(ev.target.closest('.n,.mm'))return;drag={x:ev.clientX,y:ev.clientY,V:{...V},s:pt(ev).s};stage.setPointerCapture(ev.pointerId)});
on(stage,'pointermove',ev=>{if(!drag)return;V={...drag.V,x:drag.V.x-(ev.clientX-drag.x)*drag.s,y:drag.V.y-(ev.clientY-drag.y)*drag.s};apply()});on(stage,'pointerup',()=>drag=null);
if(mm)on(mm,'click',ev=>{const r=mini.getBoundingClientRect(),s=Math.max(V0.w/r.width,V0.h/r.height),ox=(r.width-V0.w/s)/2,oy=(r.height-V0.h/s)/2;
go({...V,x:V0.x+(ev.clientX-r.left-ox)*s-V.w/2,y:V0.y+(ev.clientY-r.top-oy)*s-V.h/2},350)});
svg.querySelectorAll('.gf').forEach(g=>on(g,'dblclick',()=>go(fitBox(g.getBBox(),24))));
function show(id){if(!A)return;A.replaceChildren();const n=N.get(id);if(!n){A.append(mk('p','hint',L.hint));return}
A.append(mk('div','k',(D.kinds&&D.kinds[n.kind])||n.kind||''),mk('h2','',n.label));if(n.sub)A.append(mk('p','',n.sub));if(n.detail)A.append(mk('p','',n.detail));
const list=(h,ids)=>{if(!ids||!ids.length)return;A.append(mk('div','k',h));const u=mk('ul');ids.forEach(i=>{const e=(D.edges||[]).find(x=>(x.from===i&&x.to===id)||(x.from===id&&x.to===i));
u.append(mk('li','',(N.get(i)||{label:i}).label+(e&&e.label?' \u2014 '+e.label:'')))});A.append(u)};list(L.up,G.inn[id]);list(L.down,G.out[id]);
if(n.link){const a=mk('a','',L.open+' \u2197');a.href=n.link;a.target='_blank';a.rel='noopener';A.append(a)}}
function focusNode(id,zoom){const g=svg.querySelector('.n[data-id="'+CSS.escape(id)+'"]');if(!g)return;svg.querySelectorAll('.n.sel').forEach(x=>x.classList.remove('sel'));
g.classList.add('sel');pinned=id;light(id);show(id);if(zoom)go(fitBox(g.getBBox(),160));if(D.deeplink)try{history.replaceState(null,'','#'+encodeURIComponent(id))}catch(e){}}
svg.querySelectorAll('.n').forEach(g=>{const id=g.dataset.id;on(g,'mouseenter',()=>{if(!pinned){light(id);show(id)}});on(g,'mouseleave',()=>{if(!pinned){light(null);show(null)}});
const pin=()=>{if(pinned===id){pinned=null;g.classList.remove('sel');light(null);show(null);return}focusNode(id,false)};on(g,'click',pin);
on(g,'keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();pin()}})});
const tour=D.tour&&D.tour.length?D.tour:[{title:L.overview,text:D.subtitle||'',focus:[]}].concat([...svg.querySelectorAll('.gf')].map(g=>({title:(g.querySelector('.gl')||{}).textContent||'',
group:g.dataset.group,focus:(D.nodes||[]).filter(n=>n.group===g.dataset.group).map(n=>n.id)})));
function stepTo(i){ti=(i+tour.length)%tour.length;const s=tour[ti];pinned=null;svg.querySelectorAll('.n.sel').forEach(x=>x.classList.remove('sel'));
const gq=s.group?svg.querySelector('.gf[data-group="'+CSS.escape(s.group)+'"]'):null,b=s.focus&&s.focus.length?boxOf(s.focus):(gq?gq.getBBox():null);
light(s.focus&&s.focus.length?s.focus:null);go(b?fitBox(b,60):V0,650);if(cap)cap.replaceChildren(mk('b','',(ti+1)+'/'+tour.length+'  '+s.title),document.createTextNode(s.text?'  '+s.text:''))}
B('prev').onclick=()=>stepTo(ti-1);B('next').onclick=()=>stepTo(ti+1);
B('play').onclick=e=>{if(timer){clearInterval(timer);timer=null;e.target.textContent=L.play;return}e.target.textContent=L.pause;stepTo(ti+1);timer=setInterval(()=>stepTo(ti+1),3600)};
B('fit').onclick=()=>{if(timer){clearInterval(timer);timer=null;B('play').textContent=L.play}ti=-1;pinned=null;if(cap)cap.textContent='';light(null);show(null);go(V0)};
B('zin').onclick=()=>go({x:V.x+V.w*.15,y:V.y+V.h*.15,w:V.w*.7,h:V.h*.7},300);B('zout').onclick=()=>go({x:V.x-V.w*.2,y:V.y-V.h*.2,w:V.w*1.4,h:V.h*1.4},300);
const q=root.querySelector('input[type=search]');if(q){q.value='';q.placeholder=L.search;q.onkeydown=e=>{if(e.key!=='Enter')return;const t=q.value.trim().toLowerCase();if(!t)return;
const n=(D.nodes||[]).find(n=>(n.label+' '+(n.sub||'')+' '+n.id).toLowerCase().includes(t));if(n)focusNode(n.id,true);else if(cap)cap.textContent=L.nomatch+q.value}}
const tog=(b,fn)=>{if(!b.setAttribute)return;b.onclick=()=>{const v=b.getAttribute('aria-pressed')!=='true';b.setAttribute('aria-pressed',v);fn(v)}};
tog(B('flow'),v=>svg.classList.toggle('flow',v));if(B('flow').setAttribute){B('flow').setAttribute('aria-pressed',String(!still()));svg.classList.toggle('flow',!still())}
tog(B('was'),v=>svg.querySelectorAll('.n.was,.e-was').forEach(x=>x.classList.toggle('hide',!v)));
root.querySelectorAll('[data-kind]').forEach(b=>tog(b,v=>svg.querySelectorAll('.n.k-'+b.dataset.kind).forEach(g=>{g.classList.toggle('hide',!v);
svg.querySelectorAll('[data-from="'+g.dataset.id+'"],[data-to="'+g.dataset.id+'"]').forEach(x=>x.classList.toggle('hide',!v))})));
B('copy').onclick=async()=>{const c=svg.cloneNode(true);c.querySelectorAll('.pulse').forEach(p=>p.remove());c.setAttribute('viewBox',[V0.x,V0.y,V0.w,V0.h].join(' '));c.setAttribute('xmlns',NS);
try{await navigator.clipboard.writeText(c.outerHTML);if(cap)cap.textContent=L.copied}catch(e){if(cap)cap.textContent=L.nocopy}};
const onKey=e=>{if(e.target===q)return;if(e.key==='+'||e.key==='=')B('zin').click();if(e.key==='-')B('zout').click();if(e.key==='0')B('fit').click();
if(e.key==='/'){e.preventDefault();if(q)q.focus()}if(e.key==='ArrowRight')stepTo(ti+1);if(e.key==='ArrowLeft')stepTo(ti-1)};document.addEventListener('keydown',onKey);
if(!still()){svg.classList.add('ah-anim','ah-play');stagger(svg)}apply();show(null);
if(D.deeplink){const h=decodeURIComponent(location.hash.slice(1));if(h&&N.has(h))setTimeout(()=>focusNode(h,true),300)}
return()=>{document.removeEventListener('keydown',onKey);offs.forEach(f=>f());if(timer)clearInterval(timer);if(anim)cancelAnimationFrame(anim)}}
let X=null,un=null,back=null;
function explorer(){if(X)return X;X=mk('div','ah-x');X.hidden=true;X.setAttribute('role','dialog');X.setAttribute('aria-modal','true');
X.innerHTML='<div class="bar"><b class="xt"></b><button data-act="play"></button><button data-act="prev"></button><button data-act="next"></button><button data-act="fit"></button>'+
'<button data-act="zin" aria-label="zoom in">+</button><button data-act="zout" aria-label="zoom out">\u2212</button><input type="search"><button data-act="flow" aria-pressed="true"></button>'+
'<button data-act="copy"></button><button data-act="close" class="x"></button><span class="cap" aria-live="polite"></span></div>'+
'<main><div class="stage"><div class="mm" aria-hidden="true"></div></div><aside aria-live="polite"></aside></main>';
document.body.append(X);X.querySelector('[data-act="close"]').addEventListener('click',close);return X}
function explore(fig,D,btn){const x=explorer(),L=T(D);back=btn;if(un)un();x.querySelector('.xt').textContent=D.title||'';
for(const k of['play','prev','next','fit','copy','close','flow']){x.querySelector('[data-act="'+k+'"]').textContent=L[k]}x.setAttribute('aria-label',D.title||'');
const stage=x.querySelector('.stage'),old=stage.querySelector('svg');if(old)old.remove();x.querySelector('.cap').textContent='';
const s=fig.querySelector('svg').cloneNode(true);s.classList.remove('ah-anim','ah-play','focus','flow');delete s.dataset.ah;s.querySelectorAll('.on,.sel').forEach(e=>e.classList.remove('on','sel'));
s.querySelectorAll('a').forEach(a=>a.replaceWith(...a.childNodes));stage.prepend(s);x.hidden=false;document.documentElement.classList.add('ah-lock');
un=mount(x,{...D,deeplink:false});x.querySelector('[data-act="close"]').focus()}
function close(){if(!X||X.hidden)return;if(un)un();un=null;X.hidden=true;document.documentElement.classList.remove('ah-lock');hideTip();if(back)back.focus()}
function initBoard(){const t=document.getElementById('ah-motion');if(t){let v=false;try{v=localStorage.getItem('ah-still')==='1'}catch(e){}
const set=v=>{document.documentElement.classList.toggle('ah-still',v);t.setAttribute('aria-pressed',String(!v));t.textContent=v?t.dataset.off:t.dataset.on;
document.querySelectorAll('svg[data-ah]').forEach(s=>{if(v)s.classList.add('ah-play');live(s)});
try{localStorage.setItem('ah-still',v?'1':'0')}catch(e){}};set(v);t.addEventListener('click',()=>set(!document.documentElement.classList.contains('ah-still')))}
document.querySelectorAll('figure.ah-fig').forEach(enhance);document.addEventListener('keydown',e=>{if(e.key==='Escape')close()})}
window.AHV={mount,enhance,explore,close,initBoard}})();"""


def _scope_ids(svg: str, prefix: str) -> str:
    """Prefix every id (and its url(#)/href refs) so many figures can share one page."""
    ids = set(re.findall(r'\sid="([^"]+)"', svg))
    if not ids:
        return svg
    pat = re.compile(r'(\sid="|url\(#|href="#)(' + "|".join(re.escape(i) for i in sorted(ids, key=len, reverse=True)) + r')(?=["\)])')
    return pat.sub(lambda m: m.group(1) + prefix + m.group(2), svg)


def fig_data(spec: dict) -> dict:
    nodes = _flat_nodes(spec)
    for n in nodes:
        src = next((x for x in spec.get("nodes", []) if isinstance(x, dict) and x.get("id") == n["id"]), {})
        if src.get("group"):
            n["group"] = src["group"]
    lang = spec.get("lang")
    return {"title": spec.get("title", ""), "subtitle": spec.get("subtitle", ""), "nodes": nodes, "edges": _flat_edges(spec),
            "tour": spec.get("tour", []), "kinds": {k: kind_label(k, lang) for k in KINDS}, "lang": lang or "en"}


KEY_TX = {"en": ("How to read", "Shows", "A pulse running along an arrow shows its direction.", "The light running along a band shows its direction."),
          "pt": ("Como ler", "Representa", "O pulso que corre na seta mostra o sentido.", "O brilho que corre na faixa mostra o sentido.")}
KEY_INK = "#9aa8ba"   # smaller secondary text on the page background (7:1)


def key_rows(spec: dict, width: float, fs: float, motion: bool = False, arrows: str = "") -> list[tuple[str, int]]:
    """The reading key as wrapped rows: (text, length of the bold lead-in on that row).
    arrows: "" (none), "arrow" or "band": adds the sentence that explains the moving cue."""
    from . import diagram_catalog as CAT
    lang, name, read, rep = CAT.key_parts(spec)
    L = KEY_TX[lang]
    stop = lambda t: t if not t or t[-1] in ".!?" else t + "."
    cue = (L[3] if arrows == "band" else L[2]) if motion and arrows else ""
    rows = []
    for lead, body in ((f"{L[0]} \u00b7 {name}:", (stop(read) + " " + cue).strip()), (f"{L[1]}:", stop(rep))):
        if not body:
            continue
        for i, ln in enumerate(_wrapw(f"{lead} {body}", width - 16, fs, 400, 4)):
            rows.append((ln, len(lead) if i == 0 else 0))
    return rows


def add_key(svg: str, spec: dict, fs: float = 12.0, motion: bool = False) -> str:
    """Append the reading key (smaller text: what kind of visual this is, how to read it, what it represents)
    under any engine SVG, growing its viewBox. Every figure carries one; spec key:false turns it off."""
    if spec.get("key") is False or 'class="key"' in svg:
        return svg
    m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    if not m:
        return svg
    W, H = float(m.group(1)), float(m.group(2))
    arrows = "band" if 'class="fl"' in svg else ("arrow" if ("marker-end" in svg or 'class="e ' in svg) and 'class="e nd"' not in svg else "")
    rows = key_rows(spec, W - 48, fs, motion, arrows)
    if not rows:
        return svg
    lh, y0 = fs * 1.4, H + 4
    out = [f'<g class="key"><line x1="24" y1="{y0:.1f}" x2="{W - 24:.1f}" y2="{y0:.1f}" stroke="{FRAME}" stroke-opacity="0.6"/>']
    y = y0 + 8 + fs
    for ln, b in rows:
        body = (f'<tspan font-weight="700" fill="{INK2}">{_esc(ln[:b])}</tspan>{_esc(ln[b:])}' if b else _esc(ln))
        out.append(f'<text class="ky" x="24" y="{y:.1f}" font-size="{fs:g}" fill="{KEY_INK}">{body}</text>')
        y += lh
    out.append("</g>")
    H2 = y - lh + fs * 0.45 + 12
    svg = svg.replace(m.group(0), f'viewBox="0 0 {m.group(1)} {H2:.0f}"', 1)
    i = svg.rfind("</svg>")
    return svg[:i] + "".join(out) + svg[i:]


def docs_key(jsx: str, spec: dict, fs: float = 12.0) -> str:
    """The reading key for the Docs (JSX) diagram."""
    if spec.get("key") is False or "data-claude-anchor='reading-key'" in jsx:
        return jsx
    m = re.search(r"viewBox='0 0 ([\d.]+) ([\d.]+)'", jsx)
    if not m:
        return jsx
    W, H = float(m.group(1)), float(m.group(2))
    rows = key_rows(spec, W - 48, fs)
    lh, y0 = fs * 1.4, H + 4
    quiet = "var(--cds-text-secondary)"
    out = [f"<g data-claude-anchor='reading-key'><line x1='24' y1='{y0:.1f}' x2='{W - 24:.1f}' y2='{y0:.1f}' stroke='var(--cds-chart-axis)' strokeOpacity='0.6'/>"]
    y = y0 + 8 + fs
    for i, (ln, b) in enumerate(rows):
        body = (f"<tspan fontWeight='700'>{_jsx(ln[:b])}</tspan>{_jsx(ln[b:])}" if b else _jsx(ln))
        out.append(f"<text data-claude-text-id='reading-key-{i + 1}' x='24' y='{y:.1f}' fontSize='{fs:g}' fill='{quiet}'>{body}</text>")
        y += lh
    out.append("</g>")
    H2 = y - lh + fs * 0.45 + 12
    jsx = jsx.replace(m.group(0), f"viewBox='0 0 {m.group(1)} {H2:.0f}'", 1)
    i = jsx.rfind("</svg>")
    return jsx[:i] + "".join(out) + jsx[i:]


def key_text(spec: dict) -> str:
    """The reading key as plain text (speaker notes, Mermaid comments, alt text)."""
    return " ".join(r for r, _ in key_rows(spec, 10_000, 11))


def figure_svg(spec: dict) -> str:
    from . import diagram_kinds as DK
    t = spec.get("type")
    s = DK.KINDS[t](spec) if t in DK.KINDS else to_svg(spec)
    s = re.sub(r'<figcaption.*?</figcaption>', '', s, flags=re.S).replace('<figure class="ah-diagram" style="margin:0">', '').replace('</figure>', '')
    return add_key(s, spec, motion=True)


BEHAVIOUR = {"en": {"a": "animated", "i": "interactive", "s": "static", "t": "full screen", "open": "Explore full screen", "why": "Why this visual",
                    "w": "\u2194 scroll sideways or open full screen"},
             "pt": {"a": "animado", "i": "interativo", "s": "estático", "t": "tela cheia", "open": "Explorar em tela cheia", "why": "Por que este visual",
                    "w": "\u2194 role para o lado ou abra em tela cheia"}}
MIN_PX = 12.0     # smallest rendered label size we accept on a board (px): our rule, nothing under 12 px
MAX_GROW = 1.15   # small figures are not blown up more than this


def figure_block(spec: dict, fid: str, takeaway: str = "", why: str = "", modes: str = "ait", explore: bool = True) -> str:
    """One figure for a board/dashboard page: behaviour chips, 'why this visual', the SVG (ids scoped), takeaway, data for the viewer."""
    lang = "pt" if spec.get("lang") == "pt" else "en"
    L = BEHAVIOUR[lang]
    svg = _scope_ids(figure_svg(spec), f"{fid}-")
    # size: never shrink labels below MIN_PX (the figure scrolls or breaks out wider instead), never blow small charts up
    m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    vbw = float(m.group(1)) if m else 1160.0
    sizes = [float(x) for x in re.findall(r'font-size="([\d.]+)"', svg)] or [13.0]
    minw = max(620, min(vbw, vbw * MIN_PX / min(sizes)))
    svg = re.sub(r'style="max-width:100%;height:auto;', f'style="width:100%;min-width:{minw:.0f}px;max-width:{vbw * MAX_GROW:.0f}px;height:auto;', svg, count=1)
    wide = vbw > 1200
    chips = "".join(f'<span class="ah-chip {m}">{L[m]}</span>' for m in modes if m in "aist") + f'<span class="ah-chip w">{L["w"]}</span>'
    why_h = f'<span class="ah-why"><b>{L["why"]}:</b> {_esc(why)}</span>' if why else '<span class="ah-why"></span>'
    btn = f'<button class="ah-open" type="button">{L["open"]}</button>' if explore else ""
    data = json.dumps({**fig_data(spec), "flow": "a" in modes}, ensure_ascii=False).replace("</", "<\\/")
    cap = f"<figcaption>{takeaway}</figcaption>" if takeaway else ""
    return (f'<figure class="ah-fig{" wide" if wide else ""}" id="fig-{_esc(fid)}" style="--vbw:{vbw:.0f}" data-type="{_esc(spec.get("type") or spec.get("layout", "flow"))}">'
            f'<div class="ah-fh">{chips}{why_h}{btn}</div><div class="ah-sv">{svg}</div>{cap}'
            f'<script type="application/json" class="ah-fd">{data}</script></figure>')


def to_board(spec: dict) -> str:
    """Many diagrams on one dark page: each animated on view, hover tips + lineage, full-screen explorer, motion toggle."""
    from . import diagram_catalog as CAT
    lang = "pt" if spec.get("lang") == "pt" else "en"
    figs = []
    for i, s in enumerate(spec["board"]):
        s = {**s, "lang": s.get("lang", spec.get("lang"))}
        why = s.get("why") or CAT.why(s)
        figs.append(figure_block(s, s.get("fid", f"f{i + 1}"), s.get("takeaway", ""), why, s.get("modes", "ait")))
    on, off = ("Animações: ligadas", "Animações: pausadas") if lang == "pt" else ("Motion: on", "Motion: paused")
    return ("<!DOCTYPE html><html lang=\"" + ("pt-BR" if lang == "pt" else "en-GB") + "\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>{_esc(spec.get('title', 'Diagrams'))}</title><style>:root{{color-scheme:dark}}body{{margin:0;background:#0b0d0e;color:#e6edf3;font:16px/1.55 Inter,system-ui,sans-serif}}"
            f"main.b{{max-width:1240px;margin:0 auto;padding:24px 20px}}h1{{font-size:30px;margin:0 0 6px}}.lead{{color:#b3c1d1;max-width:70ch}}"
            f"#ah-motion{{min-height:40px;border-radius:9px;border:1px solid #2c3644;background:#161c24;color:#e6edf3;padding:6px 12px;font:inherit;cursor:pointer}}"
            f"{_BOARD_CSS}{_ANIM_CSS}</style></head><body><main class=\"b\"><h1>{_esc(spec.get('title', ''))}</h1>"
            + (f'<p class="lead">{_esc(spec["subtitle"])}</p>' if spec.get("subtitle") else "")
            + f'<button id="ah-motion" type="button" data-on="{on}" data-off="{off}" aria-pressed="true">{on}</button>'
            + "".join(figs) + f"</main><script>{_AHV_JS}\n{{AHV.initBoard()}}</script></body></html>")


def to_page(spec: dict) -> str:
    """Interactive dark page (default for big diagrams): pan/zoom, minimap, semantic zoom, search, guided tour,
    lineage highlight, pinned details, entrance + flow animation, kind filters, deep links, copy SVG."""
    figure = figure_svg(spec)
    data = {**fig_data(spec), "deeplink": True}
    lang = "pt" if spec.get("lang") == "pt" else "en"
    kinds = list(dict.fromkeys(n.get("kind", "process") for n in data["nodes"]))
    chips = "".join(f'<button data-kind="{_esc(k)}" aria-pressed="true">{_esc(kind_label(k, spec.get("lang")))}</button>' for k in kinds[:8])
    was = f'<button data-act="was" aria-pressed="true">{"Antes" if lang == "pt" else "Was"}</button>' if any(n.get("was") for n in data["nodes"]) else ""
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return ("<!DOCTYPE html><html lang=\"" + ("pt-BR" if lang == "pt" else "en-GB") + "\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>{_esc(spec.get('title', 'Diagram'))}</title><style>{_PAGE_CSS}{_ANIM_CSS}{_BOARD_CSS}</style></head><body>"
            f"<header><h1>{_esc(spec.get('title', ''))}</h1>" + (f"<p>{_esc(spec['subtitle'])}</p>" if spec.get("subtitle") else "") + "</header>"
            '<div class="bar"><button data-act="play"></button><button data-act="prev"></button><button data-act="next"></button>'
            '<button data-act="fit"></button><button data-act="zin" aria-label="zoom in">+</button><button data-act="zout" aria-label="zoom out">-</button>'
            '<input type="search" aria-label="Search the diagram">'
            '<button data-act="flow" aria-pressed="true"></button>' + was + chips + '<button data-act="copy"></button>'
            '<span class="cap" aria-live="polite"></span></div>'
            f'<main><div class="stage">{figure}<div class="mm" aria-hidden="true"></div></div><aside aria-live="polite"></aside></main>'
            f'<script type="application/json" id="ah-data">{payload}</script><script>{_AHV_JS}\n'
            "{const D=JSON.parse(document.getElementById('ah-data').textContent),L=D.lang==='pt';"
            "for(const[k,en,pt]of[['play','Play tour','Tour guiado'],['prev','Prev','Anterior'],['next','Next','Próximo'],['fit','Fit','Ajustar'],['flow','Flow','Fluxo'],['copy','Copy SVG','Copiar SVG']]){"
            "const b=document.querySelector('[data-act=\"'+k+'\"]');if(b)b.textContent=L?pt:en}AHV.mount(document.body,D)}</script></body></html>")


def _multi(parts: list[tuple[str, str]]) -> str:
    if len(parts) == 1:
        return parts[0][1]
    return "\n".join(f"=== {i + 1}/{len(parts)} {title} ===\n{body}" for i, (title, body) in enumerate(parts))


def to_docs_auto(spec: dict) -> str:
    from . import diagram_kinds as DK
    t = spec.get("type")
    if t in DK.KINDS:
        return docs_clean(DK.svg_to_docs(add_key(DK.KINDS[t](spec, W=760), spec, fs=12)))
    return _multi([(v.get("title", ""), docs_clean(docs_key(to_docs(v), {**spec, **v}))) for v in views(spec, 14)])


def to_slides_auto(spec: dict, slide_id: str = "diagram") -> str:
    from . import diagram_kinds as DK
    t = spec.get("type")
    if t in DK.KINDS:
        return ("<!-- type '" + t + "': dense figure. Slides: upload this SVG as an image asset (upload_asset) and place it with "
                "<img src=\"/_blob/<id>\" style=\"width:1664px;object-fit:contain\">, or show the overview + link the interactive page. -->\n"
                + add_key(DK.KINDS[t](spec, W=1664), spec, fs=20))
    vs = views(spec, 10)
    return _multi([(v.get("title", ""), to_slides({**v, "animate": spec.get("animate", True)}, f"{slide_id}-{i + 1}" if len(vs) > 1 else slide_id))
                   for i, v in enumerate(vs)])


def to_svg_auto(spec: dict) -> str:
    from . import diagram_kinds as DK
    t = spec.get("type")
    return add_key(DK.KINDS[t](spec) if t in DK.KINDS else to_svg(spec), spec)


def to_mermaid_auto(spec: dict) -> str:
    if spec.get("type"):
        from . import diagram_pm as PM
        body = PM.mermaid(spec)
    else:
        body = to_mermaid(spec)
    return "".join(f"%% {r}\n" for r, _ in key_rows(spec, 1100, 11)) + body


RENDER = {"svg": to_svg_auto, "docs": to_docs_auto, "slides": to_slides_auto, "mermaid": to_mermaid_auto, "page": to_page, "board": to_board}


def render(spec=None, template: str = "", target: str = "page") -> str:
    if isinstance(spec, list):
        spec = {"board": spec}
    if isinstance(spec, dict) and spec.get("board"):
        return to_board(spec) if target in ("page", "board") else "\n\n".join(RENDER[target](load(x)) for x in spec["board"])
    s = load(spec, template)
    if target not in RENDER:
        raise ValueError(f"target must be one of {', '.join(RENDER)}")
    return RENDER[target](s)


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Diagram renderer")
    ap.add_argument("spec", nargs="?", help="spec JSON file (or - for stdin)")
    ap.add_argument("--template", default="")
    ap.add_argument("--target", default="page", choices=list(RENDER))
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        print("\n".join(list_templates()))
        sys.exit(0)
    raw = None
    if a.spec:
        raw = sys.stdin.read() if a.spec == "-" else Path(a.spec).read_text(encoding="utf-8")
    print(render(json.loads(raw) if raw else None, a.template, a.target))
