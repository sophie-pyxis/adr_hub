"""Hand-laid figures : the kit for views whose boxes are placed by hand, such as the C4 views.
Same palette, node grammar, 12 px floor, layered entrance, reading key and default icons as the automatic renderers.
    f = F2(fid, width, height, title, subtitle); f.boundary(...); f.box(x, y, w, h, kind, label, sub, tech); f.edge(points, label, kind)
    figure(figure_id, why, f.svg((key name, how to read), what it shows), takeaway) -> <figure> block for a page
A box gets its icon from the technology (tech, then label) or from its kind: diagram.auto_icon. Pass icon=False to leave one out."""
import html
import re
import sys

from . import diagram as D

FS = 12   # our rule: no label under 12 px

K = {  # kind: (stroke, fill, tag)
    "source": ("#818CF8", "#262c46", "SOURCE SYSTEM"),
    "ingestion": ("#38BDF8", "#173646", "INGESTION"),
    "bronze": ("#E08A3C", "#392c20", "BRONZE"),
    "silver": ("#CBD5E1", "#353b41", "SILVER"),
    "gold": ("#FACC15", "#3e3918", "GOLD"),
    "consumer": ("#34D399", "#163a33", "CONSUMER"),
    "person": ("#F472B6", "#3d2738", "PERSON / ROLE"),
    "platform": ("#A78BFA", "#2c2642", "PLATFORM SERVICE"),
    "control": ("#BEF264", "#324028", "CONTROL / CHECK"),
    "config": ("#94A3B8", "#232a33", "REPO / CONFIG"),
    "ops": ("#F87171", "#3a2224", "OPERATE"),
}
EDGE = {"data": ("#a9bdd3", ""), "control": ("#9aa5ff", "6 5"), "deploy": ("#4cc38a", "3 4")}
e = html.escape


def off_line(pts, lx, ly, w, h=18, side="right"):
    """Move a label beside its segment so the arrow stays visible: above a horizontal one, right of a vertical one."""
    best = None
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if min(x1, x2) - 1 <= lx <= max(x1, x2) + 1 and min(y1, y2) - 1 <= ly <= max(y1, y2) + 1:
            best = ((x1, y1), (x2, y2)); break
    if best is None:
        return lx, ly
    (x1, y1), (x2, y2) = best
    if abs(y2 - y1) < abs(x2 - x1):
        return lx, y1 - h / 2 - 4
    return (x1 + w / 2 + 6, ly) if side == "right" else (x1 - w / 2 - 6, ly)


class Fig:
    def __init__(self, fid, w, h, title, subtitle):
        self.fid, self.w, self.h = fid, w, h
        self.parts = []
        self.legend = []
        self.title, self.subtitle = title, subtitle
        self.used = []

    def boundary(self, x, y, w, h, label, pos="tl"):
        """pos: tl (top-left), tr (top-right) or bl (bottom-left): keep the title clear of arrows entering the box."""
        tx, ty, anc = {"tl": (x + 12, y + 20, "start"), "tr": (x + w - 12, y + 20, "end"), "bl": (x + 12, y + h - 10, "start")}[pos]
        self.parts.append(
            f'<g class="gf"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#ffffff" fill-opacity="0.035" '
            f'stroke="#5a6b82" stroke-width="1.5" stroke-dasharray="7 5"/>'
            f'<text x="{tx}" y="{ty}" text-anchor="{anc}" font-size="{FS}" font-weight="700" letter-spacing="0.06em" fill="#cfd9e5">{e(label.upper())}</text></g>')

    def box(self, x, y, w, h, kind, label, sub=(), tech=None, icon=None):
        st, fi, tag = K[kind]
        ic = D.auto_icon({"kind": kind, "tech": tech, "label": label, "icon": icon})
        iw = 26 if ic else 0
        if kind not in self.legend:
            self.legend.append(kind)
        t = tag + (f" · {tech}" if tech else "")
        if tech and D._tw(t, FS, 400, 0.04) > w - 26 - iw:   # kind + tech do not fit at 12 px: keep the tech; the kind stays in the colour and the legend
            t = tech
        t = D._fit(t, w - 26 - iw, FS, 400, 0.04)
        for s_ in sub:
            if D._tw(s_, FS) > w - 24:
                print(f"  overflow {self.fid}: '{s_}' needs {D._tw(s_, FS):.0f} of {w - 24}", file=sys.stderr)
        if D._tw(label, 13, 600) > w - 24:
            print(f"  overflow {self.fid}: label '{label}'", file=sys.stderr)
        out = [f'<g class="n k-{kind}" data-y="{y}" tabindex="0"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fi}" stroke="{st}" stroke-width="1.3"/>',
               f'<rect x="{x+3}" y="{y+8}" width="3.5" height="{h-16}" rx="1.75" fill="{st}"/>',
               f'<text x="{x+13}" y="{y+19}" font-size="{FS}" letter-spacing="0.04em" fill="{st}">{e(t)}</text>',
               f'<text x="{x+13}" y="{y+38}" font-size="13" font-weight="600" fill="#e6edf3">{e(label)}</text>']
        for i, s in enumerate(sub):
            out.append(f'<text x="{x+13}" y="{y+55+i*15}" font-size="{FS}" fill="#b3c1d1">{e(s)}</text>')
        if ic:
            out.append(D._icon(ic, x + w - 28, y + 6, 20, st, f"{self.fid}-i{len(self.parts)}"))
        out.append('</g>')
        self.parts.append("".join(out))

    def edge(self, pts, label=None, kind="data", lx=None, ly=None, side="right"):
        col, dash = EDGE[kind]
        if kind not in self.used:
            self.used.append(kind)
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(f'<path class="e e-{kind}" d="{d}" fill="none" stroke="{col}" stroke-width="1.6" stroke-linejoin="round"{da} '
                          f'marker-end="url(#{self.fid}-ah-{kind})"/>')
        if label:
            if lx is None:
                (x1, y1), (x2, y2) = pts[len(pts)//2 - 1], pts[len(pts)//2]
                lx, ly = (x1 + x2) / 2, (y1 + y2) / 2
            w = D._tw(label, FS) + 14
            lx, ly = off_line(pts, lx, ly, w, h=20, side=side)
            self.parts.append(f'<g class="el"><rect x="{lx-w/2:.1f}" y="{ly-10.5:.1f}" width="{w:.1f}" height="20" rx="7" fill="#0f1419" '
                              f'fill-opacity="0.96" stroke="{col}" stroke-opacity="0.55"/>'
                              f'<text x="{lx:.1f}" y="{ly+4:.1f}" text-anchor="middle" font-size="{FS}" fill="#e6edf3">{e(label)}</text></g>')

    def svg(self, how, shows):
        defs = "".join(
            f'<marker id="{self.fid}-ah-{k}" viewBox="0 0 10 10" refX="9.6" refY="5" markerWidth="10" markerHeight="10" '
            f'markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M0 1.2L10 5L0 8.8L2.6 5Z" fill="{c}"/></marker>'
            for k, (c, _) in EDGE.items())
        leg, x, ly = [], 24, 0
        for k in self.legend:
            st, fi, tag = K[k]
            name = tag.split(" ·")[0].capitalize()
            adv = 17 + D._tw(name, FS) + 16
            if x + adv - 16 > self.w - 24:
                x, ly = 24, ly + 22
            leg.append(f'<rect x="{x:.1f}" y="{self.h+8+ly}" width="12" height="12" rx="3" fill="{fi}" stroke="{st}"/>'
                       f'<text x="{x+17:.1f}" y="{self.h+18+ly}" font-size="{FS}" fill="#b3c1d1">{e(name)}</text>')
            x += adv
        names = {"data": "data flow", "control": "control / approval", "deploy": "deploys code", "access": "read"}
        for k, lab in ((k, names[k]) for k in ["data", "control", "deploy", "access"] if k in self.used):
            col, dash = EDGE[k]
            da = f' stroke-dasharray="{dash}"' if dash else ""
            adv = 27 + D._tw(lab, FS) + 16
            if x + adv - 16 > self.w - 24:
                x, ly = 24, ly + 22
            leg.append(f'<line x1="{x:.1f}" y1="{self.h+14+ly}" x2="{x+22:.1f}" y2="{self.h+14+ly}" stroke="{col}" stroke-width="1.6"{da}/>'
                       f'<text x="{x+27:.1f}" y="{self.h+18+ly}" font-size="{FS}" fill="#b3c1d1">{lab}</text>')
            x += adv
        b = self.h + ly
        rows = []
        for lead, body in ((f"How to read · {how[0]}:", how[1]), ("Shows:", shows)):
            for i, ln in enumerate(D._wrapw(f"{lead} {body}", self.w - 48, FS, 400, 4)):
                rows.append((ln, len(lead) if i == 0 else 0))
        key = [f'<g class="key"><line x1="24" y1="{b+36}" x2="{self.w-24}" y2="{b+36}" stroke="#5a6b82" stroke-opacity="0.6"/>']
        ky = b + 56
        for ln, nb in rows:
            body = (f'<tspan font-weight="700" fill="#b3c1d1">{e(ln[:nb])}</tspan>{e(ln[nb:])}' if nb else e(ln))
            key.append(f'<text class="ky" x="24" y="{ky}" font-size="{FS}" fill="#9aa8ba">{body}</text>')
            ky += 17
        key = "".join(key) + "</g>"
        H = ky - 17 + 16
        # entrance by layer: boxes on the same row enter together, top row first
        ys = sorted({int(m) for p in self.parts for m in re.findall(r'data-y="(\d+)"', p)})
        rank, last = {}, None
        for yv in ys:
            if last is None or yv - last > 24:
                rank[yv] = len(set(rank.values()))
            else:
                rank[yv] = rank[last]
            last = yv
        self.parts = [re.sub(r'data-y="(\d+)"', lambda m: f'data-col="{rank[int(m.group(1))]}"', p) for p in self.parts]
        return (f'<svg viewBox="0 0 {self.w} {H}" role="img" aria-label="{e(self.title)}" font-size="13" '
                f'style="width:100%;min-width:{int(self.w*0.82)}px;height:auto;font-family:Inter,ui-sans-serif,system-ui,sans-serif">'
                f'<defs>{defs}</defs>'
                f'<text x="24" y="26" font-size="16" font-weight="650" fill="#e6edf3">{e(self.title)}</text>'
                f'<text x="24" y="45" font-size="12.5" fill="#b3c1d1">{e(self.subtitle)}</text>'
                + "".join(self.parts) + "".join(leg) + key + "</svg>")


def figure(fid, why, svg, takeaway):
    return (f'<figure class="ah-fig c4fig" id="{fid}"><div class="ah-fh"><span class="ah-why"><b>Why this visual:</b> {e(why)}</span></div>'
            f'<div style="overflow-x:auto">{svg}</div><figcaption>{e(takeaway)}</figcaption></figure>')

K.update({"external": ("#94A3B8", "#2a3139", "EXTERNAL SYSTEM"), "step": ("#A1A1AA", "#2c3036", "STEP"), "product": ("#22D3EE", "#123a42", "PLATFORM"),
          "env": ("#60A5FA", "#1c2a40", "ENVIRONMENT"), "rule": ("#BEF264", "#324028", "CONTROL / RULE"),
          # status kinds for a situation map: colour is the state of a step, not the kind of box
          "sdone": ("#34D399", "#163a33", "DONE"), "swait": ("#FB923C", "#3d2a1a", "WAITING ON OTHERS"), "snext": ("#60A5FA", "#1c2a40", "NEXT IN THE BUILD"),
          "slater": ("#94A3B8", "#232a33", "LATER"), "sopen": ("#C084FC", "#2f2444", "OPEN QUESTION"), "sdate": ("#F472B6", "#3d2738", "MILESTONE")})
EDGE.setdefault("access", ("#7fb3d5", "2 5"))


class F2(Fig):
    def line(self, pts, kind="data"):
        """A segment with no arrowhead, used for buses that merge into one arrow."""
        col, dash = EDGE[kind]
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(f'<path class="e e-{kind} nd" d="{d}" fill="none" stroke="{col}" stroke-width="1.6" stroke-linejoin="round"{da}/>')

    def label(self, x, y, text, kind="data", above=True):
        """A pill beside a line: centred on x, sitting just above the horizontal line at y."""
        col = EDGE[kind][0]
        cy = y - 14 if above else y
        w = D._tw(text, 12) + 14
        self.parts.append(f'<g class="el"><rect x="{x-w/2:.1f}" y="{cy-10.5:.1f}" width="{w:.1f}" height="20" rx="7" fill="#0f1419" '
                          f'fill-opacity="0.96" stroke="{col}" stroke-opacity="0.55"/>'
                          f'<text x="{x:.1f}" y="{cy+4:.1f}" text-anchor="middle" font-size="12" fill="#e6edf3">{e(text)}</text></g>')

    def band(self, x, y, w, h, label):
        self.parts.append(
            f'<g class="gf"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#ffffff" fill-opacity="0.03" '
            f'stroke="#5a6b82" stroke-width="1.3"/>'
            f'<text x="{x+w-14}" y="{y+20}" text-anchor="end" font-size="12" font-weight="700" letter-spacing="0.06em" fill="#cfd9e5">{e(label.upper())}</text></g>')

    def svg(self, how, shows, edges=None):
        return super().svg(how, shows)


def overview(block):
    """An overview map may carry more than six colours: it is zoned by frames and the focused views follow it."""
    return block.replace('class="ah-fig c4fig"', 'class="ah-fig c4fig overview"', 1)
