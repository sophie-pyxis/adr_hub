"""Turn text into something safe: clean input, search queries and quoted output.

What it does: refuses broken characters, builds full-text queries and quotes text in exports.
Who calls it: api.py for input, store.py for search, service.py for the Markdown export.
What it returns: plain text; `ValueError` when the input cannot be stored safely.

    "façade (naïve" -> query() -> '"façade"* "naïve"*' -> SQLite FTS5
"""

# Regular expressions find words and forbidden characters.
import re

# Unicode can write one letter in two ways; this module makes them equal.
import unicodedata

# Control characters and half letters break terminals, JSON and the database; new line and tab are fine.
BROKEN = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\ud800-\udfff]")
# A phrase in quotes, or a run of characters without spaces.
PIECES = re.compile(r'"([^"]*)"|(\S+)')
# Letters and digits only, so no sign of the query language can pass.
WORDS = re.compile(r"[^\W_]+")


# Every text from outside passes here once.
def clean(text: str) -> str:
    """Return the text in one Unicode form, or refuse it."""
    # Windows ends lines with two characters; the hub keeps one.
    text = text.replace("\r\n", "\n")
    # A half letter would only fail later, inside the database, as an error 500.
    if BROKEN.search(text):
        # pydantic turns ValueError into a clear answer 422.
        raise ValueError("control characters and broken letters are not allowed")
    # "ç" typed on a Mac and on Windows becomes the same character.
    return unicodedata.normalize("NFC", text)


# Titles become headings, so a second line could pretend to be a status.
def one_line(text: str) -> str:
    """Return clean text on one line, or refuse it."""
    # Spaces at the ends do not count towards the minimum length.
    text = clean(text).strip()
    # All forms of line break are refused, not only "\n".
    if len(text.splitlines()) != 1 or "\t" in text:
        # An empty text has zero lines and is refused too.
        raise ValueError("write the text on one line")
    # The caller stores exactly this text.
    return text


# People type words; FTS5 expects a small language. This function is the border.
def query(text: str) -> str:
    """Build an FTS5 query in which nothing from the person is an operator."""
    # Each piece becomes one part of the query.
    parts: list[str] = []
    # NFC keeps a letter and its accent in one word.
    for phrase, single in PIECES.findall(unicodedata.normalize("NFC", text)):
        # Take only the letters and digits of the piece.
        words = WORDS.findall(phrase or single)
        # A piece with signs only, such as "%%", says nothing.
        if words:
            # Inside quotes FTS5 sees text, never AND, NEAR or a column name.
            quoted = f'"{" ".join(words)}"'
            # A typed word also finds its longer forms; a quoted phrase is exact.
            parts.append(quoted if phrase else f"{quoted}*")
    # A space means that every part must be present.
    return " ".join(parts)


# The export mixes our headings with text from people.
def quote(text: str) -> str:
    """Return the text as a Markdown quotation, so it cannot imitate our headings."""
    # Every line gets the mark, so no line can leave the quotation.
    return "\n".join(f"> {line}".rstrip() for line in text.splitlines())
