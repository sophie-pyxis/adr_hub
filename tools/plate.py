"""Give every figure of this repository the same frame: an engraved plate, dark, with a copper double line.

What it does: sets the title in the serif of the house, with the font inside the file, and draws frame and key.
Who calls it: figures.py, once per figure; page.py asks for `without_font`, because the page has the font.
What it returns: `Plate.opening()` and `Plate.closing()`, the SVG lines around a drawing that keeps its own colours.

    figures.py -> Plate(...) -> opening() + drawing + closing() -> docs/img/*.svg
                     |
                     +-- fonts/plate.json: width of each letter + the font in base64
"""

# Lets a class name itself in its own type hints on every supported Python version.
from __future__ import annotations

# Font files become text inside a page that is one file.
import base64

# The widths and the font travel in one JSON file.
import json

# Patterns find the font inside a finished figure.
import re

# Dataclasses keep the measures of the plate short and typed.
from dataclasses import dataclass, field

# Text that reaches the SVG must be escaped, or an ampersand would break the file.
from html import escape

# Path accepts Windows and Unix paths.
from pathlib import Path

# Letters of English and Portuguese only, so the font adds 12 kB to a figure and not 30.
FONT_FILE = Path(__file__).with_name("fonts") / "plate.json"
# Read once, because every figure needs it.
LETTERS = json.loads(FONT_FILE.read_text(encoding="utf-8"))
# An SVG in a README is an image and cannot download a font, so the font goes inside.
FONT_FACE = (
    # The same name as on the page, where the full font takes over.
    '@font-face{font-family:"Cormorant Garamond";font-weight:600;'
    # The font itself, as text.
    f"src:url(data:font/woff2;base64,{LETTERS['woff2']}) format('woff2')}}"
)
# Georgia is on almost every computer, in case the font does not load.
SERIF = "'Cormorant Garamond',Georgia,serif"
# Ivory, for the titles and for the inner line.
IVORY = "#faf6f1"
# Copper, only for lines and letters, never for areas.
COPPER = "#f97316"
# Paper to copper, from the first line of a title to its last.
FADE = (("0", "#fff7ed"), (".55", "#fcc093"), ("1", "#ee7a35"))
# Space between the edge of the plate and the drawing.
MARGIN = 26.0


# The real widths of the letters are known, so no browser is needed to measure a title.
def title_width(text: str, size: float) -> float:
    """Return the width of a text in the serif, in SVG units."""
    # A letter that the font does not have counts as a wide one.
    return sum(LETTERS["advance"].get(letter, 800) for letter in text) * size / 1000


# Balanced lines look composed; a last line with one word looks like an accident.
def title_lines(text: str, size: float, room: float) -> list[str]:
    """Split a title into as few lines as fit, and make the lines about equally long."""
    # How many lines the title needs at least.
    count = int(title_width(text, size) // room) + 1
    # The words stay whole.
    words = text.split()
    # A narrow limit gives even lines; it grows until the title fits in that number of lines.
    limit = title_width(text, size) / count
    # The loop ends, because at some width all words are on one line.
    while True:
        # Lines of this attempt.
        lines = [""]
        # Fill each line up to the limit.
        for word in words:
            # The line with one more word.
            longer = f"{lines[-1]} {word}".strip()
            # A word that does not fit starts the next line.
            lines = [*lines[:-1], longer] if title_width(longer, size) <= limit or not lines[-1] else [*lines, word]
        # Few enough lines, or no more room to widen them.
        if len(lines) <= count or limit >= room:
            # These are the lines of the title.
            return lines
        # Try again with slightly longer lines.
        limit = min(room, limit * 1.03)


# On the page the font is loaded once for everything, so the copy in each figure goes away.
def without_font(svg: str) -> str:
    """Return a figure without the font inside it, for a page that has the font."""
    # Only the rule for the font is removed.
    return re.sub(r"@font-face\{[^}]*\}\n?", "", svg)


# The small rhombus of the house marks the middle of a line and the corners.
def _rhombus(x: float, y: float, size: float = 4.0) -> str:
    """Return the path of a rhombus around a point."""
    # Four corners, from the top and clockwise.
    return f"M{x:g} {y - size:g}l{size:g} {size:g}l{-size:g} {size:g}l{-size:g} {-size:g}z"


# The frame is a function of its own, because banners without a drawing use it too.
def border(width: float, height: float) -> list[str]:
    """Return the ground, the double copper line, the ivory line and the four corners of a plate."""
    # The edges of the inner line.
    right, bottom = width - 13, height - 13
    # One rhombus on each corner of the inner line.
    corners = "".join(_rhombus(x, y) for x in (13, right) for y in (13, bottom))
    # From the back to the front.
    return [
        # The dark ground, with corners as round as those of the outer line.
        f'<rect width="{width:g}" height="{height:g}" rx="6" fill="#0b0a09"/>',
        # The outer line in copper; half a unit keeps it sharp.
        (
            # The place of the outer line.
            f'<rect x=".5" y=".5" width="{width - 1:g}" height="{height - 1:g}" rx="6" '
            # The outer line is the stronger one.
            f'fill="none" stroke="{COPPER}" stroke-opacity=".6"/>'
        ),
        # Its fainter twin.
        f'<path d="M6.5 6.5H{width - 6.5:g}V{height - 6.5:g}H6.5z" fill="none" stroke="{COPPER}" stroke-opacity=".3"/>',
        # The ivory line inside both.
        f'<path d="M13 13H{right:g}V{bottom:g}H13z" fill="none" stroke="{IVORY}" stroke-opacity=".45"/>',
        # The marks on the corners cover the crossing of the lines.
        f'<path d="{corners}" fill="#0b0a09" stroke="{COPPER}"/>',
    ]


# The measures depend on the title, so they are worked out once and kept together.
@dataclass
class Plate:
    """The frame of one figure: the opening scene has its title below, a diagram has it above."""

    # File name of the figure; it also makes the ids unique on the page.
    name: str
    # The finding, in the serif.
    title: str
    # The description for people who do not see the figure.
    alt: str
    # Width of the drawing without the frame.
    width: float
    # Height of the drawing without the frame.
    height: float
    # Lines of the reading key; an empty list leaves the key out.
    keys: list[str]
    # The opening scene is composed like the title plate of an atlas.
    cover: bool = False
    # A drawing wider than usual is shown smaller, so its letters must grow by this factor.
    scale: float = 1.0
    # Lines of the title, filled below.
    lines: list[str] = field(init=False)

    # The title decides how much room the plate needs.
    def __post_init__(self) -> None:
        """Break the title into lines."""
        # A cover is read from far away, also as a small picture in a list of projects.
        self.size = (35.0 if self.cover else 25.0) * self.scale
        # Leading fits the long strokes of the serif.
        self.leading = self.size * 1.08
        # Air on both sides of the title.
        self.lines = title_lines(self.title, self.size, self.width - (70 if self.cover else 30))
        # The frame stands around the drawing, so nothing in the drawing moves or shrinks.
        self.full = self.width + 2 * MARGIN
        # Height of all the lines of the title.
        block = self.leading * len(self.lines)
        # On a cover the drawing comes first; in a diagram it follows the title.
        self.top = MARGIN if self.cover else MARGIN + 20 + block
        # The top edge of the title: under the dividing line on a cover, under the frame in a diagram.
        above = self.top + self.height + 26 + 4 * self.scale if self.cover else MARGIN + 4
        # The first baseline.
        self.title_y = above + self.size * 0.8
        # The place where the reading key starts.
        self.key_y = self.title_y + block - 18 if self.cover else self.top + self.height + 14
        # Room for the key, when there is one.
        room = 18 * self.scale * len(self.keys) + 10 if self.keys else 0
        # Total height with the key and the lower margin.
        self.total = self.key_y + room + MARGIN - (8 if self.cover else 2)

    # Everything that comes before the drawing.
    def opening(self, styles: list[str], font: str) -> list[str]:
        """Return the start of the file: labels, styles, background, frame and title."""
        # The colours of the title go over all its lines together.
        first, last = self.title_y - self.size * 0.8, self.title_y + self.leading * (len(self.lines) - 1) + 6
        # One stop per colour.
        stops = "".join(f'<stop offset="{at}" stop-color="{colour}"/>' for at, colour in FADE)
        # The parts in drawing order.
        parts = [
            # role and labels make the figure readable without seeing it.
            (
                # The canvas is the drawing and its frame.
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.full:g} {self.total:g}" '
                # A fixed width stops GitHub from stretching a small figure.
                f'width="{self.full:g}" role="img" '
                # The labels point to the title and the description below.
                f'aria-labelledby="{self.name}-t {self.name}-d" font-family="{font}">'
            ),
            # Screen readers announce the title.
            f'<title id="{self.name}-t">{escape(self.title)}</title>',
            # And then the description.
            f'<desc id="{self.name}-d">{escape(self.alt)}</desc>',
            # Styles are inside the file, because a README cannot load a style sheet.
            "<style>",
            # The serif of the titles.
            FONT_FACE,
            # The motion of the drawing, as given by the engine.
            *styles,
            # End of the styles.
            "</style>",
            # The gradient of the title; its name is unique on the page.
            f'<linearGradient id="{self.name}-ink" gradientUnits="userSpaceOnUse" x2="0" y1="{first:g}" y2="{last:g}">',
            # Paper at the top, copper at the bottom.
            f"{stops}</linearGradient>",
            # Ground, lines and corners of the plate.
            *border(self.full, self.total),
        ]
        # Only the cover has a line between drawing and title.
        if self.cover:
            # The line sits close to the drawing.
            parts.append(self._divider(self.top + self.height + 15))
        # A cover is centred; a diagram starts at the left, where reading starts.
        x, anchor = (self.full / 2, "middle") if self.cover else (MARGIN + 14, "start")
        # The title states the finding.
        for index, line in enumerate(self.lines):
            # Each line has its own baseline.
            parts.append(
                # The place of this line.
                f'<text x="{x:g}" y="{self.title_y + self.leading * index:g}" text-anchor="{anchor}" '
                # The serif as a style, so no rule of the drawing can take its place.
                f'style="font-family:{SERIF}" font-size="{self.size:g}" font-weight="600" '
                # The gradient made above.
                f'fill="url(#{self.name}-ink)">{escape(line)}</text>'
            )
        # The drawing is moved inside the frame; only the opening scene is a picture that needs an edge.
        if not self.cover:
            # Boxes and arrows never reach the frame, so they need no edge.
            return [*parts, f'<g transform="translate({MARGIN:g} {self.top:g})">']
        # Light and moving parts of a scene end at the edge of the drawing, as in a window.
        edge = f'<clipPath id="{self.name}-window"><rect width="{self.width:g}" height="{self.height:g}"/></clipPath>'
        # The scene moves and is cut by the same group.
        place = f'transform="translate({MARGIN:g} {self.top:g})"'
        # The drawing follows inside this group.
        return [*parts, edge, f'<g {place} clip-path="url(#{self.name}-window)">']

    # A thin line with a rhombus in the middle, as between the sections of the site.
    def _divider(self, y: float) -> str:
        """Return the dividing line at a height."""
        # The middle of the plate.
        middle = self.full / 2
        # Two lines with a gap for the rhombus.
        lines = f"M{MARGIN + 60:g} {y:g}H{middle - 12:g}M{middle + 12:g} {y:g}H{self.full - MARGIN - 60:g}"
        # Copper is allowed here, because this is a line.
        return f'<path d="{lines}{_rhombus(middle, y)}" fill="none" stroke="{COPPER}" stroke-opacity=".7"/>'

    # Everything that comes after the drawing.
    def closing(self, line: str, ink: str) -> list[str]:
        """Return the reading key and the end of the file."""
        # The drawing ends here.
        parts = ["</g>"]
        # In a diagram a quiet line separates drawing and key.
        if self.keys and not self.cover:
            # The line is as wide as the drawing.
            ends = f'x1="{MARGIN + 14:g}" y1="{self.key_y:g}" x2="{self.full - MARGIN - 14:g}" y2="{self.key_y:g}"'
            # The colour comes from the palette of the engine.
            parts.append(f'<line {ends} stroke="{line}"/>')
        # The key follows the alignment of the title.
        x, anchor = (self.full / 2, "middle") if self.cover else (MARGIN + 14, "start")
        # The key wraps like any sentence.
        for index, text in enumerate(self.keys):
            # Eighteen units per line keep the key easy to read.
            y = self.key_y + (20 + 18 * index) * self.scale
            # Soft colour: help, not content.
            parts.append(
                # The class lets the page show the key as text on a phone.
                f'<text class="key" x="{x:g}" y="{y:g}" text-anchor="{anchor}" '
                # Thirteen units are the smallest size that the engine allows.
                f'font-size="{13 * self.scale:g}" fill="{ink}">{escape(text)}</text>'
            )
        # Close the file.
        return [*parts, "</svg>"]


# The page is one file, so its four fonts go inside the style sheet.
def page_style(path: Path) -> str:
    """Return a style sheet in which every font file became text."""
    # The folder of the fonts is beside the style sheet.
    return re.sub(
        # Only addresses inside the folder of fonts are touched.
        r"url\((fonts/[^)]+)\)",
        # The same bytes, written as text.
        lambda m: f"url(data:font/woff2;base64,{base64.b64encode((path.parent / m[1]).read_bytes()).decode()})",
        # The source stays readable, with file names.
        path.read_text(encoding="utf-8"),
    )


# On a phone the key inside the plate is too small, so the page repeats it as text.
def key_text(svg: str) -> str:
    """Return the reading key of a figure as one line of safe HTML."""
    # The class marks the lines of the key.
    return " ".join(re.findall(r'<text class="key"[^>]*>([^<]*)</text>', svg))
