"""Build the page of this repository; it opens with no server and no internet.

What it does: joins the figures, the simulator, the explained code and the results in one file.
Who calls it: tools/build_docs.py, which fills in a `Page` for this repository.
What it returns: the HTML text in the current language; the caller writes it to docs/.

    Page(...) -> render() -> <head> style + sections + script -> docs/index.html
                    |
                    +-- explain.read() gives each code line its reason
"""

# Lets annotations name types that are defined later in the file.
from __future__ import annotations

# Patterns find the texts inside the markup of the simulator.
import re

# A dataclass gives the page a typed list of its parts.
from dataclasses import dataclass, field

# Every text is escaped, or a "<" in the code would become a tag.
from html import escape

# Paths work the same on Windows, macOS and Linux.
from pathlib import Path

# The module with the current language; its value changes, so the module itself is imported.
import words

# The same reader that guards the comments also feeds the page.
from explain import read

# The page has the fonts, so the copies inside the figures are left out.
from plate import key_text, page_style, without_font

# The repository is the folder above tools/.
ROOT = Path(__file__).resolve().parents[1]
# Styles live in their own file, so an editor can colour them.
STYLE = Path(__file__).with_name("page.css")
# Behaviour of the page, in plain JavaScript.
SCRIPT = Path(__file__).with_name("page.js")


# The mark of the house: a circle, a star and the horizon.
MARK = (
    # Two rings, as on the plates.
    '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="7.6"/>'
    # The star stands and the horizon lies.
    '<path d="M12 5.6l2 6.4-2 6.4-2-6.4zM5.6 12H10M14 12h4.4"/></svg>'
)


# The content of the page is data, so all repositories share one template.
@dataclass
class Page:
    """Everything that changes from one repository to the next."""

    # Name shown at the top and in the browser tab.
    title: str
    # The problem and the answer in two or three sentences.
    lead: str
    # Address of the repository, for the link at the top.
    repo: str
    # File name of the opening scene in docs/img, without the extension.
    hero: str
    # Headline numbers: value, meaning, and where the value comes from.
    numbers: list[tuple[str, str, str]]
    # Figures in reading order: file name without extension, and caption.
    figures: list[tuple[str, str]]
    # Source files to show with their explanations, as paths from the root.
    code: list[str]
    # Result tables: caption, header row and data rows.
    results: list[tuple[str, list[str], list[list[str]]]]
    # What the project does not do or could not test.
    limits: list[str]
    # Decisions: number, choice, reason and link to the record.
    decisions: list[tuple[str, str, str, str]]
    # The next version: title, sentence and rows of part and meaning; an empty list hides it.
    following: tuple[str, str, list[list[str]]] = ("", "", [])
    # Title over the simulator.
    simulator_title: str = "Try it"
    # Pictures from the author's articles: file, caption, article address.
    pictures: list[tuple[str, str, str]] = field(default_factory=list)
    # Data for the simulator, as JavaScript source; empty when it needs none.
    data: str = ""
    # Scripts of the product that the simulator reuses, as paths from the root.
    scripts: list[str] = field(default_factory=list)


# Translate first and escape after, so the dictionary holds plain sentences.
def _t(text: str) -> str:
    """Return a text in the current language, safe for HTML."""
    # Quotes are escaped too, because some texts end up in attributes.
    return escape(words.say(text), quote=True)


# The simulator is written once, in English, and translated text by text.
def _markup(html: str) -> str:
    """Translate the visible texts and the labels of a piece of HTML."""
    # Scripts, styles and comments are not visible, so the first group keeps them whole.
    parts = re.compile(r"(<script.*?</script>|<style.*?</style>|<!--.*?-->)|>([^<]*[^<\s][^<]*)(?=<)", re.DOTALL)
    # Line breaks in the source mean nothing in HTML, so they are not part of the sentence.
    html = parts.sub(lambda m: m[1] or ">" + _around(m[2]), html)
    # Labels for screen readers are texts too.
    return re.sub(r'(aria-label|placeholder|title)="([^"]+)"', lambda m: f'{m[1]}="{words.say(m[2])}"', html)


# "Income: <output>" needs the space before the tag, but the dictionary should not hold it.
def _around(text: str) -> str:
    """Translate a text and keep the space on both sides."""
    # One space is enough, because HTML joins them.
    left, right = " " * text[0].isspace(), " " * text[-1].isspace()
    # The sentence in one line, as in the dictionary.
    return left + words.say(" ".join(text.split())) + right


# Every section has the same shape, so the reader always knows where to look.
def _section(name: str, title: str, body: str) -> str:
    """Wrap a part of the page in a section with a heading."""
    # The id is the target of the menu link.
    return f'<section id="{name}"><h2>{_t(title)}</h2>{body}</section>'


# Figures are placed inside the page, not linked, so the motion switch can reach them.
def _figure(name: str, caption: str) -> str:
    """Return one figure with its caption."""
    # The file was written by tools/figures.py a moment ago.
    drawing = (words.figures_folder() / f"{name}.svg").read_text(encoding="utf-8")
    # tabindex lets a keyboard user scroll a wide figure on a small screen.
    frame = f'<div class="scroll" tabindex="0" role="group" aria-label="{_t(caption)}">{without_font(drawing)}</div>'
    # The caption says what to take from the figure.
    return f"<figure>{frame}<figcaption>{_t(caption)}</figcaption></figure>"


# Code is shown line by line, with the reason ready for the pointer or the keyboard.
def _code(name: str) -> str:
    """Return one source file as a list of explained lines."""
    # Collect one list item per line.
    items: list[str] = []
    # The reader skips comments, so the page shows only code.
    for line in read(ROOT / name):
        # The reason travels in an attribute, as plain text.
        why = _t(line.why)
        # Each line can take the focus, so the mouse is not needed.
        items.append(f'<li tabindex="-1" data-why="{why}" value="{line.number}"><code>{escape(line.code)}</code></li>')
    # Files start closed to keep the page short.
    return f'<details><summary>{escape(name)}</summary><ol class="code">{"".join(items)}</ol></details>'


# Tables keep numbers in columns, where they are easy to compare.
def _table(caption: str, header: list[str], rows: list[list[str]]) -> str:
    """Return a table with a caption and a header row."""
    # scope tells a screen reader what each header belongs to.
    head = "".join(f'<th scope="col">{_t(cell)}</th>' for cell in header)
    # One row per record.
    body = "".join("<tr>" + "".join(f"<td>{_t(cell)}</td>" for cell in row) + "</tr>" for row in rows)
    # The wrapper scrolls on a phone instead of stretching the page.
    return (
        # The caption is read before the cells.
        f'<div class="scroll" tabindex="0" role="group" aria-label="{_t(caption)}"><table>'
        # Header and body complete the table.
        f"<caption>{_t(caption)}</caption><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"
    )


# The only public function of the module.
def render(page: Page) -> str:
    """Return the whole page as one HTML text."""
    # The opening scene has no caption: the lead explains it.
    scene = (words.figures_folder() / f"{page.hero}.svg").read_text(encoding="utf-8")
    # One card per headline number.
    cards = "".join(
        # The source sits under the number, so nobody has to trust it blindly.
        f"<li><strong>{_t(value)}</strong><span>{_t(meaning)}</span><small>{_t(source)}</small></li>"
        # The order is the order of importance.
        for value, meaning, source in page.numbers
    )
    # The simulator belongs to the repository, not to the template.
    folder = ROOT / "docs" / "site"
    # The markup holds the controls and the place for the answer.
    simulator = _markup((folder / "simulator.html").read_text(encoding="utf-8"))
    # The behaviour reads the controls and writes the answer.
    parts = [page.data, *((ROOT / name).read_text(encoding="utf-8") for name in page.scripts)]
    # Data first, then the shared drawing, then the simulator that uses both.
    behaviour = "\n".join([*parts, (folder / "simulator.js").read_text(encoding="utf-8")])
    # The reason of the selected line appears in this panel.
    panel = (
        # aria-live makes a screen reader announce each new reason.
        '<p class="why" role="status" aria-live="polite">'
        # The panel starts with the instruction.
        f"{_t('Open a file, then point at a line or use the arrow keys.')}</p>"
    )
    # One row per decision, with a link to the full record.
    decisions = "".join(
        # The link text is the number, and the choice comes right after it.
        f'<li><a href="{escape(link, quote=True)}">{_t(number)}</a> <b>{_t(choice)}</b> {_t(reason)}</li>'
        # Same order as the files.
        for number, choice, reason, link in page.decisions
    )
    # One item per limit.
    limits = "".join(f"<li>{_t(limit)}</li>" for limit in page.limits)
    # The Portuguese page is one folder deeper than the pictures.
    portuguese = words.current == "pt-BR"
    # The way from the page back to docs/.
    up = "../" if portuguese else ""
    # Pictures are optional.
    pictures = "".join(
        # Lazy loading keeps the first view fast.
        f'<figure><img loading="lazy" src="{up}{escape(file, quote=True)}" alt="{_t(caption)}">'
        # The caption links to the article where the picture was published.
        f'<figcaption>{_t(caption)} <a href="{escape(link, quote=True)}">{_t("Read the article")}</a></figcaption></figure>'
        # Same order as in the specification.
        for file, caption, link in page.pictures
    )
    # The sections in reading order: name, title and body.
    sections = [
        # Numbers first, for a reader with one minute.
        ("summary", "Summary", f'<ul class="cards">{cards}</ul>'),
        # Then the pictures of the design.
        ("design", "How it works", "".join(_figure(name, caption) for name, caption in page.figures) + pictures),
        # Then the part to play with.
        ("simulator", page.simulator_title, simulator),
        # Then the code, for engineers.
        ("code", "The code, line by line", panel + "".join(_code(name) for name in page.code)),
        # Results with their tables.
        ("results", "Results", "".join(_table(*result) for result in page.results)),
        # Decisions with their reasons.
        ("decisions", "Decisions", f'<ul class="list">{decisions}</ul>'),
        # Limits close the page, in plain sight.
        ("limits", "Limits", f'<ul class="list">{limits}</ul>'),
    ]
    # Without a next version the opening says nothing about it.
    news = ""
    # A next version is announced before the limits, so nobody takes it for the released one.
    if page.following[2]:
        # Title for the menu, then the sentence that says how far it is.
        title, sentence, rows = page.following
        # One row per part of the next version.
        table = _table(title, ["Part", "What it does"], rows)
        # The sentence comes first, because it says that this is not finished.
        announced = f"<p>{_t(sentence)}</p>{table}"
        # The guide exists in both languages.
        guide = f"{page.repo}/blob/main/docs/{'pt-BR/' if portuguese else ''}architecture-hub.md"
        # The opening names it too, with the way to its section and to its guide.
        news = f'<p><a href="#next">{_t(title)}</a> · <a href="{escape(guide, quote=True)}">{_t("Install it")}</a></p>'
        # The limits stay last.
        sections.insert(-1, ("next", "What is new", announced))
    # The menu is built from the same list, so it cannot go out of date.
    menu = "".join(f'<a href="#{name}">{_t(title)}</a>' for name, title, _ in sections)
    # All sections in one text.
    body = "".join(_section(*section) for section in sections)
    # File names, not folders, because a page opened from the disk has no server to pick index.html.
    # The switch leads to the same page in the other language and says so in that language.
    other = ("../index.html", "en-GB", "English") if portuguese else ("pt/index.html", "pt-BR", "Português")
    # A plain link needs no script and works from the keyboard.
    switch = f'<a id="language" href="{other[0]}" hreflang="{other[1]}" lang="{other[1]}">{other[2]}</a>'
    # The words of the motion switch travel with the button, because page.js speaks no language.
    motion = f'data-stop="{_t("Stop motion")}" data-start="{_t("Start motion")}"'
    # The menu, the language and the switch that stops all motion.
    bar = f'<nav aria-label="{_t("Sections")}">{menu}</nav>{switch}<button type="button" id="motion" {motion} aria-pressed="false">{_t("Stop motion")}</button>'
    # The name in the bar leads to the site with all projects, in the same language.
    home = f'<a class="brand" href="https://sophie-pyxis.github.io/{"?lang=pt" if portuguese else ""}">{MARK}<span>Sophie Pyxis</span></a>'
    # The name of the repository is the label over the title.
    label = f'<p class="label">{escape(page.repo.rsplit("/", 1)[1])}</p>'
    # The first action leads to the code.
    actions = f'<a class="button main" href="{escape(page.repo, quote=True)}">{_t("Open the repository")}</a>'
    # The second one leads to the part to play with.
    actions += f'<a class="button" href="#simulator">{_t(page.simulator_title)}</a>'
    # The key of the scene is repeated as text for small screens; a scene without a key has none.
    key = f"<figcaption>{key_text(scene)}</figcaption>" if key_text(scene) else ""
    # The scene stands beside the text, or under it on a narrow screen.
    cover = f'<figure class="cover">{without_font(scene)}{key}</figure>'
    # The final page, in blocks.
    return (
        # New lines between the blocks keep the file readable.
        "\n".join(
            # Each item is one block of the file.
            [
                # The language tells a screen reader how to speak.
                f'<!doctype html><html lang="{words.current}"><head><meta charset="utf-8">',
                # Without this line a phone would show a tiny desktop page.
                '<meta name="viewport" content="width=device-width,initial-scale=1">',
                # The description is used by search engines and link previews.
                f'<title>{_t(page.title)}</title><meta name="description" content="{_t(page.lead)}">',
                # Styles are inside the page, so it opens with no internet.
                f"<style>{page_style(STYLE)}</style></head><body>",
                # Keyboard users can jump over the menu.
                f'<a class="skip" href="#summary">{_t("Skip to the content")}</a><div class="progress" aria-hidden="true"></div>',
                # Everything that must stay in reach while reading.
                f'<div class="top">{home}{bar}</div>',
                # Title, lead and scene.
                f'<header><div>{label}<h1>{_t(page.title)}</h1><p class="lead">{_t(page.lead)}</p>{news}<div class="actions">{actions}</div></div>{cover}</header>',
                # The sections, in the order of the menu.
                f"<main>{body}</main>",
                # The notice that these are study cases.
                f"<footer>{_t('A mentoring case study by Sophie Pyxis. Synthetic or public data. Not affiliated with any company.')}</footer>",
                # Shared behaviour first, then the simulator.
                f"<script>{SCRIPT.read_text(encoding='utf-8')}</script><script>{behaviour}</script></body></html>",
            ]
        )
        # Text files end with a new line.
        + "\n"
    )
