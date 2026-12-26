"""Draw the animated figures of this repository, and refuse a figure that is hard to read.

What it does: turns boxes, arrows and labels placed by hand into one animated SVG file.
Who calls it: tools/build_docs.py, which holds the drawings of this repository.
What it returns: SVG text; `Figure.svg()` raises `FigureError` when the layout has a fault.

    build_docs.py -> Figure.box / arrow / table -> check() -> svg() -> docs/img/*.svg
                                                     |
                                                     +-- fault? stop the build
"""

# Lets a class name itself in its own type hints on every supported Python version.
from __future__ import annotations

# pairwise walks along the corners of a route.
import itertools

# Dataclasses keep the geometry records short and typed.
from dataclasses import dataclass, field

# Text that reaches the SVG must be escaped, or an ampersand would break the file.
from html import escape

# Every visible text can appear in two languages.
from words import say

# One colour per kind of thing, the same in every figure, so colour carries meaning.
KINDS: dict[str, str] = {
    # People and calling systems are pink.
    "person": "#f472b6",
    # Code that runs is violet.
    "app": "#c084fc",
    # The rules at the centre are mint, the accent of the whole site.
    "core": "#6ee7b7",
    # Anything that stores data is sky blue.
    "data": "#38bdf8",
    # Raw or incoming material is orange.
    "source": "#fb923c",
    # Checks and gates are lime.
    "control": "#bef264",
    # Failures and risks are red.
    "risk": "#f87171",
    # Published or approved results are gold.
    "gold": "#facc15",
    # Things outside our control are grey.
    "external": "#a1a1aa",
}
# The page background; labels use it as a plate so no line shows through the text.
BACKGROUND = "#0b0d0e"
# Main text colour, far above the 4.5:1 contrast that WCAG AA asks for.
INK = "#f2f4f3"
# Secondary text, still above 4.5:1 on the background.
INK_SOFT = "#b9c3ca"
# Lines that only separate things stay quiet.
LINE = "#2a3036"
# System fonts only: an SVG inside a README cannot download a font.
FONT = "Inter,'Segoe UI',Helvetica,Arial,sans-serif"
# Below this size the text is not readable on a laptop README.
MIN_TEXT = 13.0


# A named error lets the build say "the drawing is wrong", not "Python failed".
class FigureError(ValueError):
    """The drawing breaks a readability rule."""


# Frozen, because a box that moves after the check would escape the check.
@dataclass(frozen=True)
class Rect:
    """An axis-aligned rectangle, used for boxes and for label plates."""

    # Left edge in SVG units.
    x: float
    # Top edge; SVG grows downwards.
    y: float
    # Width of the rectangle.
    w: float
    # Height of the rectangle.
    h: float

    # Overlap is asked in several rules, so it lives in one place.
    def overlaps(self, other: Rect, gap: float = 0.0) -> bool:
        """Say whether two rectangles touch, with an optional safety gap."""
        # Two rectangles overlap only when they overlap on both axes.
        across = self.x < other.x + other.w + gap and other.x < self.x + self.w + gap
        # The vertical half of the same test.
        down = self.y < other.y + other.h + gap and other.y < self.y + self.h + gap
        # Both halves must hold, or a box to the side would count as a clash.
        return across and down


# A point is a plain pair, which keeps the drawings easy to write.
type Point = tuple[float, float]
# A segment is one straight piece of an arrow.
type Segment = tuple[Point, Point]


# Arrows are kept as data so that the check can look at them before drawing.
@dataclass(frozen=True)
class Arrow:
    """A routed arrow with its corner points and its optional label plate."""

    # The box where the arrow starts.
    source: str
    # The box where the arrow ends.
    target: str
    # Every corner of the route, first to last.
    points: tuple[Point, ...]
    # The words that explain the arrow.
    label: str
    # The space the words take, or nothing when there are no words.
    plate: Rect | None
    # Line colour, taken from the meaning of the arrow.
    colour: str
    # Dashed lines mean control or an optional path.
    dashed: bool

    # The rules work on straight pieces, not on whole routes.
    def segments(self) -> list[Segment]:
        """Split the route into its straight pieces."""
        # Pair each corner with the next one.
        return list(zip(self.points, self.points[1:], strict=False))


# Width is estimated because no browser is running here; the estimate errs on the wide side.
def text_width(text: str, size: float, bold: bool = False) -> float:
    """Estimate how wide a text is, slightly too wide on purpose."""
    # Narrow letters would make a single average far too pessimistic.
    narrow = sum(1 for letter in text if letter in "iljtfr.,:;'|!()[] ")
    # Capitals and wide letters need more room than the average.
    wide = sum(1 for letter in text if letter in "mwMW@%" or letter.isupper())
    # Every other letter takes the average width.
    normal = len(text) - narrow - wide
    # The three factors were read from Arial metrics and rounded up.
    units = narrow * 0.32 + wide * 0.78 + normal * 0.57
    # Bold text is about six per cent wider.
    return units * size * (1.06 if bold else 1.0)


# Long sentences must wrap, because SVG has no automatic line break.
def wrap(text: str, size: float, width: float, bold: bool = False) -> list[str]:
    """Break a sentence into lines that fit a width."""
    # Finished lines collect here.
    lines: list[str] = []
    # The line being filled.
    current = ""
    # Words are never split.
    for word in text.split():
        # Try the word on the current line first.
        attempt = f"{current} {word}".strip()
        # Keep it when it fits, or when the line is empty and nothing else can be done.
        if not current or text_width(attempt, size, bold) <= width:
            # The word joins the line.
            current = attempt
        # Otherwise the line is full.
        else:
            # Store the full line.
            lines.append(current)
            # The word opens the next one.
            current = word
    # The last line has no word after it, so it is stored here.
    return [*lines, current] if current else lines


# Crossing lines cost the reader more than any other layout fault.
def _cross(first: Segment, second: Segment) -> bool:
    """Say whether two straight pieces cross or run on top of each other."""
    # Unpack the first piece.
    (ax, ay), (bx, by) = first
    # Unpack the second piece.
    (cx, cy), (dx, dy) = second
    # A tiny margin lets two arrows share an end point.
    slack = 1.0
    # Sort the horizontal range of the first piece.
    a_left, a_right = min(ax, bx), max(ax, bx)
    # Sort its vertical range.
    a_top, a_low = min(ay, by), max(ay, by)
    # Sort the horizontal range of the second piece.
    c_left, c_right = min(cx, dx), max(cx, dx)
    # Sort its vertical range.
    c_top, c_low = min(cy, dy), max(cy, dy)
    # All pieces are horizontal or vertical, so the shared range tells everything.
    across = min(a_right, c_right) - max(a_left, c_left)
    # The same measure on the other axis.
    down = min(a_low, c_low) - max(a_top, c_top)
    # Direction decides which kind of clash is possible.
    first_flat, second_flat = a_top == a_low, c_top == c_low
    # Two parallel pieces clash only when one runs along the other.
    if first_flat == second_flat:
        # Flat pieces need a shared stretch across and the same height.
        if first_flat:
            # A shared stretch longer than the slack is an overlap.
            return across > slack and abs(ay - cy) < slack
        # Upright pieces are the same case turned by ninety degrees.
        return down > slack and abs(ax - cx) < slack
    # Name the flat piece and the upright piece for the last test.
    flat, upright = (first, second) if first_flat else (second, first)
    # The horizontal range of the flat piece.
    left, right = sorted((flat[0][0], flat[1][0]))
    # The vertical range of the upright piece.
    top, low = sorted((upright[0][1], upright[1][1]))
    # A real crossing happens strictly inside both pieces.
    inside_flat = left + slack < upright[0][0] < right - slack
    # Touching at an end is a junction, which is allowed.
    return inside_flat and top + slack < flat[0][1] < low - slack


# An arrow through a box looks like a connection that does not exist.
def _hits(segment: Segment, rect: Rect) -> bool:
    """Say whether a straight piece passes through a rectangle."""
    # Unpack the two ends.
    (ax, ay), (bx, by) = segment
    # One unit of tolerance lets an arrow touch the border of its own box.
    inside_x = max(ax, bx) > rect.x + 1 and min(ax, bx) < rect.x + rect.w - 1
    # The vertical half of the test.
    inside_y = max(ay, by) > rect.y + 1 and min(ay, by) < rect.y + rect.h - 1
    # Both must hold for the line to be inside.
    return inside_x and inside_y


# Simple line icons drawn for this project, so no brand or licence is involved.
ICONS: dict[str, str] = {
    # A head and shoulders for people and clients.
    "person": "M12 4a4 4 0 1 0 .01 0M4 21c0-5 4-7 8-7s8 2 8 7",
    # Three stacked discs for a database.
    "database": "M4 6c0-4 16-4 16 0s-16 4-16 0v12c0 4 16 4 16 0V6M4 12c0 4 16 4 16 0",
    # A window with a title bar for a page or an application.
    "window": "M3 4h18v16H3zM3 9h18M6 6.5h.01M9 6.5h.01",
    # Angle brackets for code.
    "code": "M8 6l-6 6 6 6M16 6l6 6-6 6M14 4l-4 16",
    # A shield with a tick for a check.
    "shield": "M12 2l8 3v6c0 6-4 9-8 11-4-2-8-5-8-11V5zM8 12l3 3 5-6",
    # A key for access.
    "key": "M8 11a4 4 0 1 0 .01 0M11 12l9-9M17 6l3 3M14 9l2 2",
    # A sheet with lines for a file or a contract.
    "file": "M5 2h10l4 4v16H5zM15 2v4h4M8 11h8M8 15h8M8 19h5",
    # Bars for a measure or a report.
    "chart": "M3 21h18M6 21v-7M11 21V9M16 21v-9M20 21V4",
    # A clock for time and expiry.
    "clock": "M12 3a9 9 0 1 0 .01 0M12 7v5l4 3",
    # A cloud for hosted services.
    "cloud": "M7 19a4 4 0 0 1-1-8 6 6 0 0 1 12-1 4.500 4.500 0 0 1 0 9z",
    # A triangle for a warning or a fault.
    "warning": "M12 3l10 18H2zM12 10v5M12 18h.01",
    # Stacked sheets for layers.
    "layers": "M12 3l9 5-9 5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5",
    # Three joined dots for a graph or a model.
    "graph": "M5 5l14 2-7 12zM5 3a2 2 0 1 0 .01 0M19 5a2 2 0 1 0 .01 0M12 17a2 2 0 1 0 .01 0",
    # A globe for maps and geography.
    "globe": "M12 3a9 9 0 1 0 .01 0M3 12h18M12 3c-6 6-6 12 0 18M12 3c6 6 6 12 0 18",
    # A tick for an accepted result.
    "tick": "M4 13l5 5L20 6",
    # Two arrows in a ring for a retry.
    "retry": "M4 12a8 8 0 0 1 14-5l2 2M20 4v5h-5M20 12a8 8 0 0 1-14 5l-2-2M4 20v-5h5",
}


# The figure is mutable while it is being drawn; svg() is the point where it is judged.
@dataclass
class Figure:
    """One figure: collect the parts, check the layout, write the SVG."""

    # A short unique name; it also prefixes ids, so many figures can share one page.
    name: str
    # The finding, written as a sentence.
    title: str
    # What kind of figure this is, for the reading key.
    kind: str
    # How to read it, in one sentence.
    how: str
    # The full description for people who do not see the picture.
    alt: str
    # Height of the drawing area, without title and key.
    height: float
    # 760 fits a README column with text that stays readable.
    width: float = 760
    # Boxes by id, so arrows can find them.
    boxes: dict[str, Rect] = field(default_factory=dict)
    # Arrows wait here until the check has passed.
    arrows: list[Arrow] = field(default_factory=list)
    # Shapes behind the arrows, such as frames.
    back: list[str] = field(default_factory=list)
    # Shapes in front, such as boxes and free text.
    front: list[str] = field(default_factory=list)
    # Rectangles taken by free text, so arrows stay away from it.
    texts: list[tuple[str, Rect]] = field(default_factory=list)
    # Faults found while drawing, reported together.
    faults: list[str] = field(default_factory=list)

    # Runs right after the creation, before anything is measured.
    def __post_init__(self) -> None:
        """Translate the texts around the drawing."""
        # Title and key are measured later, so they must already be in the final language.
        self.title, self.kind, self.how = say(self.title), say(self.kind), say(self.how)
        # People who do not see the figure read it in the same language.
        self.alt = say(self.alt)

    # Free text goes through one method, so the size rule cannot be skipped.
    def text(
        # The figure being drawn.
        self,
        # Left edge on the canvas.
        x: float,
        # Top edge or baseline on the canvas.
        y: float,
        # The words to draw.
        text: str,
        # Letter height in pixels.
        size: float = 14,
        # Colour of the words.
        colour: str = INK,
        # Heavier letters for titles.
        bold: bool = False,
        # Which way the words grow from x.
        anchor: str = "start",
        # False when the words sit inside a box.
        guard: bool = True,
    ) -> None:
        """Write one line of text; y is the baseline."""
        # Text inside a box was translated before it was wrapped into lines.
        text = say(text) if guard else text
        # Small text is a fault, not a style.
        if size < MIN_TEXT:
            # The message names the text so that it is easy to find.
            self.faults.append(f"text under {MIN_TEXT:g} px: {text!r}")
        # The estimate gives the space the words need.
        width = text_width(text, size, bold)
        # The anchor says which side of x the words grow to.
        left = {"start": x, "middle": x - width / 2, "end": x - width}[anchor]
        # Words that leave the canvas would be cut.
        if left < 0 or left + width > self.width + 1:
            # Report the cut text by name.
            self.faults.append(f"text leaves the canvas: {text!r}")
        # Guarded text takes part in the overlap rules.
        if guard:
            # The box covers the letters from the top to a little under the baseline.
            self.texts.append((text, Rect(left, y - size * 0.8, width, size)))
        # Weight 700 is the only bold used.
        weight = "700" if bold else "400"
        # Escaped text keeps the file valid.
        self.front.append(
            # The attributes that place the words.
            f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" font-weight="{weight}" '
            # The attributes that paint them.
            f'fill="{colour}" text-anchor="{anchor}">{escape(text)}</text>'
        )

    # A frame groups boxes that share an owner or a trust level.
    def frame(self, x: float, y: float, w: float, h: float, label: str, kind: str) -> None:
        """Draw a boundary with its name in the top left corner."""
        # The colour of the kind also paints the border.
        colour = KINDS[kind]
        # The frame goes behind everything else.
        self.back.append(
            # A dashed border says "boundary", not "thing".
            f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="16" fill="{colour}" '
            # A very light fill keeps the text contrast.
            f'fill-opacity="0.05" stroke="{colour}" stroke-opacity="0.55" stroke-dasharray="5 5"/>'
        )
        # The name is guarded, so no arrow may pass over it.
        self.text(x + 16, y + 24, label, 13.5, colour, bold=True)

    # Boxes are the nouns of a figure.
    def box(
        # The figure being drawn.
        self,
        # Unique name of the part.
        name: str,
        # Left edge on the canvas.
        x: float,
        # Top edge or baseline on the canvas.
        y: float,
        # Width of the area.
        w: float,
        # Height of the area.
        h: float,
        # Colour by meaning, see KINDS.
        kind: str,
        # Words beside the arrow.
        label: str,
        # One sentence under the title.
        sub: str = "",
        # Name from ICONS, or nothing.
        icon: str = "",
        # Thicker border for the main box.
        focus: bool = False,
    ) -> None:
        """Draw a named box with a title, an explanation and an icon."""
        # Two boxes with one name would make arrows ambiguous.
        if name in self.boxes:
            # Stop early, because every later arrow would be wrong.
            raise FigureError(f"{self.name}: box {name!r} is drawn twice")
        # The geometry is kept for the rules and for the arrows.
        self.boxes[name] = Rect(x, y, w, h)
        # Colour follows the kind.
        colour = KINDS[kind]
        # The box in focus has a thicker border.
        border = 2.6 if focus else 1.4
        # A slow wave moves through the boxes in drawing order.
        delay = len(self.boxes) * 0.45
        # The group carries the animation.
        self.front.append(f'<g class="wave" style="animation-delay:{delay:g}s">')
        # An opaque plate hides anything behind the box.
        self.front.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="12" fill="#14181b"/>')
        # The tinted face and the border show the kind.
        self.front.append(
            # Same place as the plate.
            f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="12" fill="{colour}" '
            # The tint is light, so the text stays above AA contrast.
            f'fill-opacity="0.13" stroke="{colour}" stroke-width="{border:g}"/>'
        )
        # An accent bar on the left repeats the kind for people who do not see the hue.
        self.front.append(f'<rect x="{x + 6:g}" y="{y + 10:g}" width="4" height="{h - 20:g}" rx="2" fill="{colour}"/>')
        # The animated group ends before the text, so the words never fade.
        self.front.append("</g>")
        # Translate before wrapping, because Portuguese needs more room.
        label, sub = say(label), say(sub)
        # The icon takes room on the right.
        room = w - 34 - (26 if icon else 0)
        # Titles may use two lines at most.
        titles = wrap(label, 15, room, bold=True)
        # Explanations use the full width under the icon.
        subs = wrap(sub, 13, w - 32) if sub else []
        # The block of text is centred in the box.
        block = len(titles) * 19 + len(subs) * 17
        # First baseline of the block.
        line_y = y + (h - block) / 2 + 14
        # Text that is taller than the box would spill out.
        if block > h - 10:
            # Name the box and the missing room.
            self.faults.append(f"box {name!r} needs {block + 10:g} px of height, has {h:g}")
        # Each title line is checked against the room it has.
        for line in titles:
            # One long word cannot wrap, so it can still be too wide.
            if text_width(line, 15, True) > room + 1:
                # Report the word.
                self.faults.append(f"title too wide in box {name!r}: {line!r}")
            # Box text is not guarded: arrows are already kept out of the box.
            self.text(x + 20, line_y, line, 15, INK, bold=True, guard=False)
            # Move to the next line.
            line_y += 19
        # Explanations follow the title.
        for line in subs:
            # The same rule for one long word.
            if text_width(line, 13) > w - 30:
                # Report the word.
                self.faults.append(f"text too wide in box {name!r}: {line!r}")
            # A softer colour keeps the title first.
            self.text(x + 20, line_y, line, 13, INK_SOFT, guard=False)
            # Move to the next line.
            line_y += 17
        # The icon is optional.
        if icon:
            # Icons are drawn on a 24 unit grid and scaled down.
            self.front.append(
                # Place the icon in the top right corner.
                f'<path transform="translate({x + w - 31:g} {y + 10:g}) scale(.85)" d="{ICONS[icon]}" '
                # Line icons take the colour of the kind.
                f'fill="none" stroke="{colour}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
            )

    # A connection point is a side of a box and a position along it.
    def _port(self, name: str, side: str, at: float) -> Point:
        """Return the point where an arrow meets a box."""
        # An unknown box is a typing mistake in the drawing.
        if name not in self.boxes:
            # Stop with the name, because the route cannot be built.
            raise FigureError(f"{self.name}: arrow uses unknown box {name!r}")
        # The rectangle of the box.
        rect = self.boxes[name]
        # Top and bottom use `at` across; left and right use it down.
        ports = {
            # Middle of the top edge when at is one half.
            "top": (rect.x + rect.w * at, rect.y),
            # The bottom edge.
            "bottom": (rect.x + rect.w * at, rect.y + rect.h),
            # The left edge.
            "left": (rect.x, rect.y + rect.h * at),
            # The right edge.
            "right": (rect.x + rect.w, rect.y + rect.h * at),
        }
        # Give back the chosen side.
        return ports[side]

    # Arrows are the verbs of a figure.
    def arrow(
        # The figure being drawn.
        self,
        # Name of the box where the arrow starts.
        source: str,
        # Name of the box where the arrow ends.
        target: str,
        # Words beside the arrow.
        label: str = "",
        # Side of the first box where the arrow leaves.
        out: str = "bottom",
        # Side of the second box where it enters.
        into: str = "top",
        # Position along the leaving side, 0 to 1.
        out_at: float = 0.5,
        # Position along the entering side, 0 to 1.
        in_at: float = 0.5,
        # Place of the middle piece, when half way is wrong.
        via: float | None = None,
        # Other side for the label: "left" or "below".
        side: str = "",
        # Colour by meaning, see KINDS.
        kind: str = "",
        # Dashes mark control, a reply or a reference.
        dashed: bool = False,
        # Moves the label along the arrow.
        label_shift: float = 0.0,
    ) -> None:
        """Route an arrow with right angles; `via` moves the middle piece."""
        # Where the arrow leaves the first box.
        ax, ay = self._port(source, out, out_at)
        # Where it enters the second box.
        bx, by = self._port(target, into, in_at)
        # The way it leaves and enters decides the shape.
        leaves_down, enters_down = out in ("top", "bottom"), into in ("top", "bottom")
        # Two vertical ends: straight, or a Z with a flat middle.
        if leaves_down and enters_down:
            # The middle piece sits half way unless the drawing says otherwise.
            middle = (ay + by) / 2 if via is None else via
            # Aligned boxes get one line that is exactly straight, or its head would turn the wrong way.
            points = [(ax, ay), (ax, by)] if abs(ax - bx) < 0.5 else [(ax, ay), (ax, middle), (bx, middle), (bx, by)]
        # Two horizontal ends: straight, or a Z with an upright middle.
        elif not leaves_down and not enters_down:
            # The upright middle piece.
            middle = (ax + bx) / 2 if via is None else via
            # Aligned boxes get one line that is exactly straight, or its head would turn the wrong way.
            points = [(ax, ay), (bx, ay)] if abs(ay - by) < 0.5 else [(ax, ay), (middle, ay), (middle, by), (bx, by)]
        # Leaving downwards and entering from the side needs one corner.
        elif leaves_down:
            # The corner is under the start.
            points = [(ax, ay), (ax, by), (bx, by)]
        # Leaving sideways and entering from above needs the other corner.
        else:
            # The corner is over the end.
            points = [(ax, ay), (bx, ay), (bx, by)]
        # The finished route goes to the shared method.
        self.route(source, target, points, label, side, kind, dashed, label_shift)

    # Some figures, such as sequences, know their points already.
    def route(
        # The figure being drawn.
        self,
        # Name of the box where the arrow starts.
        source: str,
        # Name of the box where the arrow ends.
        target: str,
        # Corner points in order.
        points: list[Point],
        # Words beside the arrow.
        label: str = "",
        # Other side for the label: "left" or "below".
        side: str = "",
        # Colour by meaning, see KINDS.
        kind: str = "",
        # Dashes mark control, a reply or a reference.
        dashed: bool = False,
        # Moves the label along the arrow.
        label_shift: float = 0.0,
    ) -> None:
        """Store an arrow with known corner points and place its label."""
        # The plate is as wide as the translated words.
        label = say(label)
        # A neutral line unless the drawing gives it a meaning.
        colour = KINDS[kind] if kind else "#a9bdd3"
        # Without words there is no plate.
        plate: Rect | None = None
        # Words get a plate beside the longest piece of the arrow.
        if label:
            # The longest piece has the most room.
            (ax, ay), (bx, by) = max(
                # Pair the corners into pieces.
                itertools.pairwise(points),
                # Length on right-angled pieces is the sum of both axes.
                key=lambda piece: abs(piece[0][0] - piece[1][0]) + abs(piece[0][1] - piece[1][1]),
            )
            # The plate is a little wider than the words.
            wide = text_width(label, 13) + 12
            # Middle of the piece, moved when the drawing asks for it.
            mid_x, mid_y = (ax + bx) / 2, (ay + by) / 2
            # On a flat piece the words go above, or below on request.
            if ay == by:
                # A gap of five units keeps the whole arrow visible.
                top = mid_y + 5 if side == "below" else mid_y - 25
                # Centred over the piece.
                plate = Rect(mid_x - wide / 2 + label_shift, top, wide, 20)
            # On an upright piece the words go to the right, or left on request.
            else:
                # The same idea turned by ninety degrees.
                left = mid_x - 7 - wide if side == "left" else mid_x + 7
                # Centred along the piece.
                plate = Rect(left, mid_y - 10 + label_shift, wide, 20)
        # Keep the arrow for the check and for the drawing.
        self.arrows.append(Arrow(source, target, tuple(points), label, plate, colour, dashed))

    # A table shows the shape of stored data.
    def table(
        # The figure being drawn.
        self,
        # Unique name, used by arrows.
        name: str,
        # Left edge on the canvas.
        x: float,
        # Top edge on the canvas.
        y: float,
        # Width; the height follows the rows.
        w: float,
        # Colour by meaning, see KINDS.
        kind: str,
        # Name of the entity.
        title: str,
        # Column name and what it holds.
        rows: list[tuple[str, str]],
    ) -> None:
        """Draw an entity with its columns and what each one holds."""
        # Column names are code and stay as they are; their meaning is translated.
        title, rows = say(title), [(column, say(meaning)) for column, meaning in rows]
        # Height follows the number of rows.
        height = 44 + 24 * len(rows)
        # The table takes part in the rules like any box.
        self.boxes[name] = Rect(x, y, w, height)
        # Colour of the kind.
        colour = KINDS[kind]
        # The body of the table.
        self.front.append(
            # An opaque body hides grid lines behind it.
            f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{height:g}" rx="12" fill="#14181b" '
            # The border or line takes the colour of its meaning.
            f'stroke="{colour}" stroke-width="1.4"/>'
        )
        # The header is tinted and carries the slow wave.
        self.front.append(
            # Only the header moves, so the rows stay easy to read.
            f'<rect class="wave" x="{x:g}" y="{y:g}" width="{w:g}" height="32" '
            # Round corners match the rest of the site.
            f'rx="12" fill="{colour}" fill-opacity="0.2"/>'
        )
        # The name of the entity.
        self.text(x + 14, y + 21, title, 14.5, INK, bold=True, guard=False)
        # One line per column.
        for index, (column, meaning) in enumerate(rows):
            # Baseline of this row.
            base = y + 53 + 24 * index
            # Both texts must fit side by side.
            if text_width(column, 13, True) + text_width(meaning, 13) > w - 38:
                # Name the row that does not fit.
                self.faults.append(f"row too wide in {name!r}: {column!r}")
            # The column name on the left.
            self.text(x + 14, base, column, 13, colour, bold=True, guard=False)
            # Its meaning on the right.
            self.text(x + w - 14, base, meaning, 13, INK_SOFT, anchor="end", guard=False)

    # Bars compare values on one scale, which readers judge more precisely than area or colour.
    def bars(
        # The figure being drawn.
        self,
        # Left edge on the canvas.
        x: float,
        # Top edge or baseline on the canvas.
        y: float,
        # Width of the area.
        w: float,
        # Label, value, shown text and kind of each bar.
        rows: list[tuple[str, float, str, str]],
        # Room for the labels on the left.
        label_width: float = 200,
        # Value of a full bar, when the scale is fixed.
        top: float | None = None,
    ) -> float:
        """Draw labelled horizontal bars and return the y under the last one."""
        # The scale starts at zero, or the lengths would lie.
        largest = top if top is not None else max((abs(value) for _, value, _, _ in rows), default=1.0) or 1.0
        # Room for the bar itself, with space for the number at the end.
        room = w - label_width - 90
        # One row per value: label, value, shown text, kind.
        for label, value, shown, kind in rows:
            # The label sits left of the bar.
            self.text(x, y + 16, label, 13.5, INK_SOFT)
            # Length in proportion to the value.
            length = max(2.0, room * abs(value) / largest)
            # The bar breathes slowly; its length never changes.
            self.front.append(
                # The bar starts where the label column ends.
                f'<rect class="breathe" x="{x + label_width:g}" y="{y:g}" width="{length:g}" height="22" '
                # Round corners match the rest of the site.
                f'rx="5" fill="{KINDS[kind]}" fill-opacity="0.85"/>'
            )
            # The number sits at the end of its bar.
            self.text(x + label_width + length + 8, y + 16, shown, 13.5, INK, bold=True)
            # The next row.
            y += 34
        # The caller can continue below.
        return y

    # Lines show a trend over an ordered axis.
    def line(
        # The figure being drawn.
        self,
        # Left edge on the canvas.
        x: float,
        # Top edge or baseline on the canvas.
        y: float,
        # Width of the area.
        w: float,
        # Height of the area.
        h: float,
        # Corner points in order.
        points: list[Point],
        # Colour by meaning, see KINDS.
        kind: str,
        # Lowest and highest value across.
        x_range: Point,
        # Lowest and highest value upwards.
        y_range: Point,
        # Dashes mark control, a reply or a reference.
        dashed: bool = False,
    ) -> None:
        """Draw one data line inside a plot area; ranges are (low, high)."""
        # Horizontal scale from data to canvas.
        scale_x = w / (x_range[1] - x_range[0])
        # Vertical scale from data to canvas.
        scale_y = h / (y_range[1] - y_range[0])
        # Convert each data point; y is flipped because SVG grows downwards.
        placed = [(x + (px - x_range[0]) * scale_x, y + h - (py - y_range[0]) * scale_y) for px, py in points]
        # A path joins the points in order.
        path = "M" + "L".join(f"{px:.1f} {py:.1f}" for px, py in placed)
        # Dashes mark a reference or an expectation.
        dash = ' stroke-dasharray="6 5"' if dashed else ""
        # The line itself never moves, so nobody misreads the trend.
        self.front.append(f'<path d="{path}" fill="none" stroke="{KINDS[kind]}" stroke-width="2.6"{dash}/>')
        # One dot travels along it to show the reading direction.
        self.front.append(self._dot(path, KINDS[kind], 7.0))

    # Axes give the numbers their meaning.
    def axes(
        # The figure being drawn.
        self,
        # Left edge on the canvas.
        x: float,
        # Top edge or baseline on the canvas.
        y: float,
        # Width of the area.
        w: float,
        # Height of the area.
        h: float,
        # Position and text of each mark across.
        x_ticks: list[tuple[float, str]],
        # Position and text of each mark upwards.
        y_ticks: list[tuple[float, str]],
        # What the horizontal axis measures.
        x_label: str,
        # What the vertical axis measures.
        y_label: str,
    ) -> None:
        """Draw a plot area; tick positions are fractions between 0 and 1."""
        # Horizontal grid lines with their values.
        for fraction, label in y_ticks:
            # Position from the bottom of the plot.
            level = y + h - h * fraction
            # A quiet line helps to read the height.
            self.back.append(f'<line x1="{x:g}" y1="{level:g}" x2="{x + w:g}" y2="{level:g}" stroke="{LINE}"/>')
            # The value on the left.
            self.text(x - 8, level + 4.5, say(label), 13, INK_SOFT, anchor="end", guard=False)
        # Values under the plot.
        for fraction, label in x_ticks:
            # Centred under its position.
            self.text(x + w * fraction, y + h + 20, say(label), 13, INK_SOFT, anchor="middle", guard=False)
        # The horizontal axis says what it measures.
        self.text(x + w / 2, y + h + 42, say(x_label), 13, INK_SOFT, anchor="middle", guard=False)
        # The vertical axis name sits on top, where it needs no rotation.
        self.text(x - 40 if x >= 40 else 0, y - 12, say(y_label), 13, INK_SOFT, guard=False)

    # Drawings with their own shapes, such as the hero scene, need a way in.
    def raw(self, svg: str, behind: bool = False) -> None:
        """Add hand-written SVG; the caller answers for its layout."""
        # Behind means under the arrows.
        (self.back if behind else self.front).append(svg)

    # Movement shows direction; the dot is hidden when the reader asks for less motion.
    @staticmethod
    # The path is the route, the delay moves dots out of step.
    def _dot(path: str, colour: str, seconds: float, delay: float = 0.0) -> str:
        """Return a dot that travels along a path for ever."""
        # A negative start makes the dots of a figure move out of step.
        return (
            # Decoration is hidden from screen readers.
            f'<circle class="dot" r="4.2" fill="{colour}" aria-hidden="true">'
            # SMIL works in a README image, where scripts do not run.
            f'<animateMotion dur="{seconds:.2f}s" begin="-{delay:.2f}s" repeatCount="indefinite" '
            # The dot follows the same path as the line.
            f'path="{path}"/></circle>'
        )

    # The last piece of the route gives the direction of the head.
    @staticmethod
    def _head(arrow: Arrow) -> str:
        """Return the triangle at the end of an arrow."""
        # The last two corners.
        (ax, ay), (bx, by) = arrow.points[-2:]
        # Angle of the last piece; all pieces are flat or upright.
        turn = (0 if bx > ax else 180) if ay == by else (90 if by > ay else -90)
        # The tip of the triangle sits on the last point.
        place = f"translate({bx:g} {by:g}) rotate({turn})"
        # The head has the colour of the line.
        return f'<path d="M0 0L-10 -5L-10 5z" transform="{place}" fill="{arrow.colour}"/>'

    # The rules run before anything is written.
    def check(self) -> list[str]:
        """Return every readability fault in the figure."""
        # Start with the faults noticed while drawing.
        faults = list(self.faults)
        # A list allows comparing each box with the ones after it.
        boxes = list(self.boxes.items())
        # Boxes must not touch.
        for index, (name, rect) in enumerate(boxes):
            # A box outside the canvas would be cut.
            if rect.x < 0 or rect.y < 0 or rect.x + rect.w > self.width or rect.y + rect.h > self.height:
                # Name the box.
                faults.append(f"box {name!r} leaves the canvas")
            # Compare with the boxes that follow.
            for other, second in boxes[index + 1 :]:
                # Six units of air keep them apart.
                if rect.overlaps(second, 6):
                    # Name both boxes.
                    faults.append(f"boxes {name!r} and {other!r} touch")
        # Then every arrow is tested.
        for index, arrow in enumerate(self.arrows):
            # A name for the messages.
            title = f"arrow {arrow.source}->{arrow.target}"
            # Each straight piece is tested on its own.
            for segment in arrow.segments():
                # No piece may pass through a box, not even its own.
                for name, rect in boxes:
                    # The tolerance in _hits lets it touch the border.
                    if _hits(segment, rect):
                        # Name the box in the way.
                        faults.append(f"{title} passes through box {name!r}")
                # No piece may pass over free text.
                for text, rect in self.texts:
                    # Text rectangles are tight, so any hit is real.
                    if _hits(segment, rect):
                        # Name the text.
                        faults.append(f"{title} passes over text {text!r}")
                # No piece may cross another arrow.
                for rival in self.arrows[index + 1 :]:
                    # Arrows into the same box may join before it.
                    joined = rival.target == arrow.target or rival.source == arrow.source
                    # Test against each piece of the other arrow.
                    if not joined and any(_cross(segment, piece) for piece in rival.segments()):
                        # Name both arrows.
                        faults.append(f"{title} crosses {rival.source}->{rival.target}")
            # Labels have rules of their own.
            if arrow.plate is not None:
                # Words outside the canvas would be cut.
                if arrow.plate.x < 0 or arrow.plate.x + arrow.plate.w > self.width:
                    # Name the words.
                    faults.append(f"label leaves the canvas: {arrow.label!r}")
                # A label must not cover a box.
                for name, rect in boxes:
                    # Plates and boxes may be close but not overlap.
                    if arrow.plate.overlaps(rect):
                        # Name both.
                        # Name both, so the author knows which to move.
                        faults.append(f"label {arrow.label!r} covers box {name!r}")
                # A label must not cover free text.
                for text, rect in self.texts:
                    # The same test against text.
                    if arrow.plate.overlaps(rect):
                        # Name both.
                        # Name both, so the author knows which to move.
                        faults.append(f"label {arrow.label!r} covers text {text!r}")
                # A label must not cover any arrow, including its own.
                for rival in self.arrows:
                    # Any piece through the plate is a fault.
                    if any(_hits(piece, arrow.plate) for piece in rival.segments()):
                        # Name the arrow under the label.
                        faults.append(f"label {arrow.label!r} covers {rival.source}->{rival.target}")
                    # Two labels must not cover each other.
                    if rival is not arrow and rival.plate and arrow.plate.overlaps(rival.plate):
                        # Name both labels.
                        faults.append(f"labels {arrow.label!r} and {rival.label!r} overlap")
        # Sorted and unique, so the message is stable between runs.
        return sorted(set(faults))

    # The last step: judge, then write.
    def svg(self) -> str:
        """Return the finished SVG, or raise when the layout has a fault."""
        # Ask for every fault at once, so the author fixes them in one go.
        faults = self.check()
        # A figure with a fault is never written.
        if faults:
            # One fault per line reads well in a terminal.
            raise FigureError(f"{self.name}:\n  " + "\n  ".join(faults))
        # The title may need two lines.
        titles = wrap(self.title, 18, self.width - 40, bold=True)
        # The key explains how to read the figure; a scene has no kind and needs no key.
        keys = wrap(f"{self.kind}. {self.how}", 13, self.width - 40) if self.kind else []
        # The drawing starts under the title.
        top = 30 + 24 * len(titles)
        # Total height with title and key.
        total = top + self.height + 24 + 18 * len(keys) + 8
        # The parts of the file in drawing order.
        parts = [
            # role and labels make the figure readable without seeing it.
            (
                # The canvas size comes from the drawing and its title.
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width:g} {total:g}" '
                # A fixed width stops GitHub from stretching a small figure.
                f'width="{self.width:g}" role="img" '
                # The labels point to the title and the description below.
                f'aria-labelledby="{self.name}-t {self.name}-d" font-family="{FONT}">'
            ),
            # Screen readers announce the title.
            f'<title id="{self.name}-t">{escape(self.title)}</title>',
            # And then the description.
            f'<desc id="{self.name}-d">{escape(self.alt)}</desc>',
            # Styles are inside the file, because a README cannot load a style sheet.
            "<style>",
            # Boxes pass a slow wave.
            ".wave{animation:wave 7s ease-in-out infinite}@keyframes wave{0%,30%,100%{opacity:1}15%{opacity:.62}}",
            # Bars breathe without changing length.
            ".breathe{animation:breathe 3.6s ease-in-out infinite}@keyframes breathe{50%{opacity:.72}}",
            # Slow float and twinkle for scenes.
            ".float{animation:float 6s ease-in-out infinite}@keyframes float{50%{transform:translateY(-6px)}}",
            # Stars change light, never position.
            ".twinkle{animation:twinkle 4s ease-in-out infinite}@keyframes twinkle{50%{opacity:.25}}",
            # The page adds the class "still" when the reader stops the motion.
            ".still .wave,.still .breathe,.still .float,.still .twinkle{animation:none}.still .dot{display:none}",
            # The system setting has the same effect.
            "@media (prefers-reduced-motion:reduce){.wave,.breathe,.float,.twinkle{animation:none}.dot{display:none}}",
            # End of the styles.
            "</style>",
            # The dark background.
            f'<rect width="{self.width:g}" height="{total:g}" rx="18" fill="{BACKGROUND}"/>',
        ]
        # The title states the finding.
        for index, line in enumerate(titles):
            # Each line has its own baseline.
            parts.append(
                # Large and bold, because readers look at the title first.
                f'<text x="20" y="{34 + 24 * index}" font-size="18" font-weight="700" '
                # The colour comes from the palette above.
                f'fill="{INK}">{escape(line)}</text>'
            )
        # The drawing is moved under the title.
        parts.append(f'<g transform="translate(0 {top:g})">')
        # Frames and grids first.
        parts.extend(self.back)
        # Then the arrows.
        for index, arrow in enumerate(self.arrows):
            # The route as an SVG path.
            path = "M" + "L".join(f"{px:g} {py:g}" for px, py in arrow.points)
            # Dashes mark control or optional paths.
            dash = ' stroke-dasharray="6 5"' if arrow.dashed else ""
            # The line with its head.
            parts.append(
                # The marker draws the head at the last point.
                f'<path d="{path}" fill="none" stroke="{arrow.colour}" '
                # The weight keeps the line visible when scaled down.
                f'stroke-width="1.9" stroke-linejoin="round"{dash}/>'
            )
            # The head is a small triangle, because not every browser can colour a marker by its line.
            parts.append(self._head(arrow))
            # Total length of the route.
            length = sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in arrow.segments())
            # The same speed on every arrow, with a floor so short ones do not flash.
            seconds = max(1.8, length / 70)
            # The travelling dot shows the direction.
            parts.append(self._dot(path, arrow.colour, seconds, index * 0.4))
        # Boxes and text cover the arrows.
        parts.extend(self.front)
        # Labels come last, on their plates.
        for arrow in self.arrows:
            # Only arrows with words have a plate.
            if arrow.plate is not None:
                # A short name for the plate.
                plate = arrow.plate
                # The plate hides grid lines behind the words.
                parts.append(
                    # The plate has the colour of the page.
                    f'<rect x="{plate.x:g}" y="{plate.y:g}" width="{plate.w:g}" height="{plate.h:g}" '
                    # Round corners match the rest of the site.
                    f'rx="6" fill="{BACKGROUND}"/>'
                )
                # The words are centred on the plate.
                parts.append(
                    # The baseline sits a little under the middle.
                    f'<text x="{plate.x + plate.w / 2:g}" y="{plate.y + 14.5:g}" font-size="13" '
                    # The colour comes from the palette above.
                    f'fill="{INK}" text-anchor="middle">{escape(arrow.label)}</text>'
                )
        # End of the moved group.
        parts.append("</g>")
        # The reading key starts under a thin line.
        key_y = top + self.height + 14
        # A line without a key under it would look like a fault.
        if keys:
            # The thin line.
            parts.append(f'<line x1="20" y1="{key_y:g}" x2="{self.width - 20:g}" y2="{key_y:g}" stroke="{LINE}"/>')
        # The key wraps like any sentence.
        for index, line in enumerate(keys):
            # Soft colour: help, not content.
            parts.append(
                # Eighteen units per line keep the key easy to read.
                f'<text x="20" y="{key_y + 20 + 18 * index:g}" font-size="13" fill="{INK_SOFT}">{escape(line)}</text>'
            )
        # Close the file with a final newline, as text files should end.
        return "\n".join([*parts, "</svg>"]) + "\n"


# Sequences have one shape everywhere, so one function draws them all.
def sequence(
    # The figure that receives the drawing.
    figure: Figure,
    # Name, label and kind of each column.
    actors: list[tuple[str, str, str]],
    # From, to, words and style of each row.
    messages: list[tuple[str, str, str, str]],
) -> None:
    """Draw actors on top and messages down the page: (from, to, words, style)."""
    # Columns share the width equally.
    step = figure.width / len(actors)
    # The head of each column leaves some air.
    wide = min(170.0, step - 16)
    # Centre line of each actor.
    centres: dict[str, float] = {}
    # Lifelines end under the last message.
    bottom = 84 + 46 * len(messages)
    # Draw the columns from left to right.
    for index, (name, label, kind) in enumerate(actors):
        # The centre of the column.
        centre = step * (index + 0.5)
        # Remember it for the messages.
        centres[name] = centre
        # The head of the column.
        figure.box(name, centre - wide / 2, 0, wide, 46, kind, label)
        # The lifeline goes behind everything.
        figure.back.append(
            # Dotted and pale, so messages stay in front.
            f'<line x1="{centre:g}" y1="46" x2="{centre:g}" y2="{bottom:g}" '
            # The border or line takes the colour of its meaning.
            f'stroke="{KINDS[kind]}" stroke-opacity=".45" stroke-dasharray="3 5"/>'
        )
    # One row per message, in time order.
    for index, (source, target, words, style) in enumerate(messages):
        # Height of the arrow of this row.
        level = 98 + 46 * index
        # A message to itself is a step inside one actor.
        if source == target:
            # A note is measured before it is drawn, so translate it first.
            words = say(words)
            # The step is a small note on the lifeline.
            size = text_width(words, 13) + 20
            # The note must stay inside the canvas.
            left = min(max(4, centres[source] - size / 2), figure.width - size - 4)
            # The note is a box, so nothing may cross it.
            figure.boxes[f"note{index}"] = Rect(left, level - 20, size, 28)
            # Draw the note in the colour of its meaning.
            figure.front.append(
                # It breathes to show that work happens here.
                f'<rect class="breathe" x="{left:g}" y="{level - 20:g}" width="{size:g}" height="28" '
                # Round corners match the rest of the site.
                f'rx="8" fill="#14181b" stroke="{KINDS[style or "control"]}"/>'
            )
            # The words of the note.
            figure.text(left + size / 2, level - 1.5, words, 13, INK, anchor="middle", guard=False)
            # Notes have no arrow.
            continue
        # The arrow runs from one lifeline to the other.
        points = [(centres[source], float(level)), (centres[target], float(level))]
        # A reply is dashed; a failure takes the risk colour.
        colour = "risk" if style == "fail" else ""
        # Dashes say "answer", so the reader sees requests first.
        figure.route(source, target, points, words, kind=colour, dashed=style in ("reply", "fail"))
