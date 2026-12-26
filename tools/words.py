"""Give the figures and the page a second language, and refuse a half-translated page.

What it does: replaces each English sentence by its Portuguese one while a page is built.
Who calls it: figures.py and page.py for every visible text; tools/build_docs.py picks the language.
What it returns: `say(text)` returns the text to show; `missing` collects what has no translation.

    "One score" -> say() -> en-GB: "One score"
                         -> pt-BR: tools/words.json, docs/site/words.json -> "Um escore"
                                                     not found -> missing -> the test fails
"""

# The dictionaries are JSON files, which a translator can edit without Python.
import json

# Commas and points change their places in numbers.
import re

# Iterator is the type of a function that pauses in the middle.
from collections.abc import Iterator

# contextmanager restores the language after a block of code.
from contextlib import contextmanager

# Path accepts Windows and Unix paths.
from pathlib import Path

# The repository is the folder above tools/.
ROOT = Path(__file__).resolve().parents[1]
# British English is the default everywhere; Portuguese is one press away.
LANGUAGES = ("en-GB", "pt-BR")
# Words of the template first, words of this repository second.
FILES = (ROOT / "tools" / "words.json", ROOT / "docs" / "site" / "words.json")
# A text with only digits and signs needs new separators, not a translation.
NUMBER = re.compile(r"[^A-Za-zÀ-ÿ]*\d[^A-Za-zÀ-ÿ]*")

# The language of the page that is being built.
current = "en-GB"
# English text to Portuguese text, filled by `language`.
_portuguese: dict[str, str] = {}
# Names and codes that are equal in both languages, such as ADR-L3-0002.
same: set[str] = set()
# Texts without a translation, in the order in which they appeared.
missing: list[str] = []


# Every visible text passes here once.
def say(text: str) -> str:
    """Return a text in the current language."""
    # English is the language of the source, and an empty text or a name has no language.
    if current == "en-GB" or not text.strip() or text in same:
        # Nothing to translate.
        return text
    # A translation always wins, also for a number with a special form.
    if text in _portuguese:
        # The sentence from the dictionary.
        return _portuguese[text]
    # 1,732.5 becomes 1.732,5 as Brazilian readers expect.
    if NUMBER.fullmatch(text):
        # translate swaps both signs in one pass, so none is changed twice.
        return text.translate(str.maketrans(",.", ".,"))
    # Remember the gap once, so the test can list it.
    if text not in missing:
        # The order helps the translator to see the context.
        missing.append(text)
    # English is better than nothing while a translation is pending.
    return text


# A block, so no later code runs in the wrong language by accident.
@contextmanager
def language(code: str) -> Iterator[Path]:
    """Switch the language for a block and return the folder of its figures."""
    # The state is global because figures and page share it.
    global current
    # The state before the block.
    before = current
    # Read the files again, so an edit counts at once.
    for file in FILES:
        # The second file may replace words of the first one.
        _portuguese.update(json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {})
    # From here on, `say` uses the new language.
    current = code
    # The old language must return also after an error.
    try:
        # The code inside the block runs here.
        yield figures_folder()
    # Runs in every case.
    finally:
        # Back to the language before the block.
        current = before


# English figures keep their old address, because the README uses them.
def figures_folder() -> Path:
    """Return the folder of the figures in the current language."""
    # The main folder of all figures.
    folder = ROOT / "docs" / "img"
    # Portuguese figures have a folder of their own.
    return folder / "pt" if current == "pt-BR" else folder


# The English page has the short address, so it opens first.
def page_file() -> Path:
    """Return the place of the page in the current language."""
    # GitHub Pages serves docs/ as the root of the site.
    return ROOT / "docs" / ("pt/index.html" if current == "pt-BR" else "index.html")
