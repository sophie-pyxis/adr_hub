"""Check that every line of code has an explanation, and read those explanations.

What it does: pairs each line of code with the comment beside it or directly above it.
Who calls it: `tasks.py lint` and tests/test_explained.py as a gate; tools/page.py to show code.
What it returns: a list of `Line`; `main()` returns 1 when a line has no explanation.

    git ls-files -> read(path) -> [Line(code, why)] -> faults() -> pass or fail
                                          |
                                          +-> page.py shows `why` when the pointer is on the line
"""

# Lets annotations name types that are defined later in the file.
from __future__ import annotations

# io turns text into the line reader that tokenize needs.
import io

# re finds comments in the languages that have no Python tokenizer.
import re

# subprocess asks Git which files belong to the repository.
import subprocess

# sys gives the exit code that stops the build.
import sys

# tokenize knows a real comment from a hash inside a string.
import tokenize

# Path keeps the code the same on Windows, macOS and Linux.
from pathlib import Path

# NamedTuple keeps the result light and readable.
from typing import NamedTuple

# How each language starts a comment that runs to the end of the line.
MARKS: dict[str, str] = {
    # Python and the configuration languages share the hash.
    ".py": "#",
    # GitHub Actions and other YAML files.
    ".yml": "#",
    # The longer YAML extension.
    ".yaml": "#",
    # The project file and tool settings.
    ".toml": "#",
    # Terraform and OpenTofu.
    ".tf": "#",
    # SQL uses two dashes.
    ".sql": "--",
    # JavaScript uses two slashes.
    ".js": "//",
    # CSS only has the block form, handled as a one-line comment.
    ".css": "/*",
}
# A line that only closes something has nothing to explain; `) -> int:` closes a parameter list.
CLOSING = re.compile(r"^[\s)\]}>;,]*(?:\) -> [^#]+:|\(\)\)?;)?$")
# Fewer than three words cannot give a reason.
MIN_WORDS = 3


# One record per line of code.
class Line(NamedTuple):
    """A line of code and the reason it exists."""

    # Line number in the file, for error messages.
    number: int
    # The code without its trailing comment.
    code: str
    # The explanation, or an empty text when there is none.
    why: str


# Python has a tokenizer, so strings and comments are never confused.
def _python(source: str) -> tuple[dict[int, tuple[int, str]], set[int]]:
    """Return comments by line, and the lines that are inside long strings."""
    # Column and text of each comment.
    comments: dict[int, tuple[int, str]] = {}
    # Lines that belong to a docstring or to a long text.
    inside: set[int] = set()
    # The token before the current one tells whether a string is a docstring.
    previous = tokenize.NEWLINE
    # Walk through the tokens once.
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        # A comment is stored with its column.
        if token.type == tokenize.COMMENT:
            # The hash is not part of the explanation.
            comments[token.start[0]] = (token.start[1], token.string.lstrip("#").strip())
        # A long string covers several lines.
        elif token.type == tokenize.STRING:
            # A string that opens a statement is a docstring and explains itself.
            alone = previous in (tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.NL)
            # Its first line counts as code only when it is not a docstring.
            first = token.start[0] if alone else token.start[0] + 1
            # The other lines are text, not code.
            inside.update(range(first, token.end[0] + 1))
        # Long f-strings arrive in pieces; the middle piece spans the lines.
        elif token.type == tokenize.FSTRING_MIDDLE:
            # Only the lines after the first are pure text.
            inside.update(range(token.start[0] + 1, token.end[0] + 1))
        # Comments and blank lines do not change what came before.
        if token.type not in (tokenize.COMMENT, tokenize.NL):
            # Remember the kind for the next step.
            previous = token.type
    # Both facts are needed by read().
    return comments, inside


# The other languages use a simple rule that is good enough for this repository.
def _other(source: str, mark: str) -> dict[int, tuple[int, str]]:
    """Return comments by line for a language with a fixed comment mark."""
    # The mark counts only at the start or after a space, so URLs are safe.
    pattern = re.compile(rf"(?:^|\s)({re.escape(mark)})(?:\s|$)(.*)$")
    # Column and text of each comment.
    comments: dict[int, tuple[int, str]] = {}
    # Lines are numbered from one, as editors do.
    for number, line in enumerate(source.splitlines(), start=1):
        # Search the whole line, because the comment may follow code.
        found = pattern.search(line)
        # Lines without a mark are skipped.
        if found:
            # The closing sign of a CSS comment is not part of the words.
            comments[number] = (found.start(1), found.group(2).replace("*/", "").strip())
    # Hand the result to read().
    return comments


# The single entry point for one file.
def read(path: Path) -> list[Line]:
    """Pair every line of code in a file with its explanation."""
    # Text is always UTF-8 in this repository.
    source = path.read_text(encoding="utf-8")
    # A Makefile has no extension but uses the hash.
    mark = MARKS.get(path.suffix, "#")
    # Python gets the exact reader; the others get the simple one.
    comments, inside = _python(source) if path.suffix == ".py" else (_other(source, mark), set())
    # The result, in file order.
    lines: list[Line] = []
    # The comment waiting for the next line of code.
    waiting = ""
    # Walk through the file.
    for number, raw in enumerate(source.splitlines(), start=1):
        # Text inside a long string needs no comment, but it uses up a waiting one.
        if number in inside:
            # The explanation belonged to the string.
            waiting = ""
            # Go to the next line.
            continue
        # The comment on this line, if any.
        column, words = comments.get(number, (len(raw), ""))
        # A note for a tool explains nothing to a person, so the comment above still counts.
        words = "" if words.startswith(("noqa", "type: ignore")) else words
        # What is left of the line is code.
        code = raw[:column].rstrip()
        # A line with no code is blank or only a comment.
        if not code.strip():
            # Several comment lines join into one explanation; a blank line ends it.
            waiting = f"{waiting} {words}".strip() if words else ""
            # Go to the next line.
            continue
        # Closing signs are left out, as agreed.
        if CLOSING.match(code):
            # The waiting comment is kept for the next real line.
            continue
        # A comment beside the code wins over the one above.
        lines.append(Line(number, code, words or waiting))
        # A decorator and the name under it are one idea, so the comment serves both.
        waiting = waiting if code.lstrip().startswith("@") else ""
    # Give the whole file back.
    return lines


# The rules that a machine can judge; meaning is judged in review.
def faults(path: Path) -> list[str]:
    """Return a message for each line without a useful explanation."""
    # Messages for this file.
    found: list[str] = []
    # Judge each line on its own.
    for line in read(path):
        # Count words, because one word is a label and not a reason.
        if len(line.why.split()) < MIN_WORDS:
            # file:line is clickable in most editors.
            found.append(f"{path}:{line.number}: no explanation: {line.code.strip()[:70]}")
    # A Python file must open with a short text about its purpose.
    if path.suffix == ".py" and not path.read_text(encoding="utf-8").lstrip().startswith('"""'):
        # The message says what to add.
        found.append(f"{path}:1: the file has no opening text")
    # An empty list means the file is fine.
    return found


# Git knows which files are ours, so generated folders are never read.
def source_files(root: Path) -> list[Path]:
    """List the source files that the rule covers."""
    # New files count too, before they are committed.
    command = ["git", "ls-files", "--cached", "--others", "--exclude-standard"]
    # A failure here must stop the check, so check=True.
    listed = subprocess.run(command, cwd=root, check=True, capture_output=True, text=True)
    # Make each name a full path.
    names = [root / name for name in listed.stdout.splitlines()]
    # Version 4 is a product, not a study case: its comments give reasons only, not one per line.
    product = {"architecture_hub", "suite", "private_names.py", "build_pack.py"}
    # A file is left out when any part of its path is on that list.
    names = [p for p in names if not product & set(p.relative_to(root).parts)]
    # Keep the languages we know, plus the Makefile, and skip deleted files.
    return [p for p in names if (p.suffix in MARKS or p.name == "Makefile") and p.is_file()]


# The command line version, used by the lint task.
def main(root: Path | None = None) -> int:
    """Print every fault and return the exit code."""
    # The repository is the folder above tools/.
    base = root or Path(__file__).resolve().parents[1]
    # All files, in a stable order.
    files = sorted(source_files(base))
    # Every fault of every file.
    found = [fault for path in files for fault in faults(path)]
    # One message per line.
    print("\n".join(found) if found else f"{len(files)} files: every line has an explanation")
    # Zero means success for the shell.
    return 1 if found else 0


# Runs only as a script, never on import.
if __name__ == "__main__":
    # The exit code reaches the CI.
    sys.exit(main())
