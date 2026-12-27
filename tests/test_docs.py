"""Prove that the documentation says what the code does, in both languages.

What it does: measures again, draws again, and compares with the committed files.
Who calls it: pytest, on every push.
What it returns: nothing; a failed assertion means that `tasks.py demo` or `tasks.py docs` was forgotten.

    demo.results() == docs/results.json == both README tables
    build_docs     == figures and pages -> simulator.js == Python
"""

# Lets annotations use modern forms on every supported version.
from __future__ import annotations

# The results are plain JSON.
import json

# Patterns find links, table rows and addresses.
import re

# which() tells whether Node is installed.
import shutil

# Node runs as a separate process.
import subprocess

# Every day of the year is asked.
from datetime import timedelta

# Paths work the same on all systems.
from pathlib import Path

# The test framework.
import pytest

# The hub that knows the right answers.
from adr_hub.demo import newest, results

# The invented year.
from adr_hub.sample import day, seed

# The use cases.
from adr_hub.service import AdrHub

# The file behind the invented year.
from adr_hub.store import Store

# The repository is the folder above tests/.
ROOT = Path(__file__).resolve().parents[1]
# Documents, figures and pages.
DOCS = ROOT / "docs"
# The numbers of the last demo.
RESULTS = json.loads((DOCS / "results.json").read_text(encoding="utf-8"))
# English first, because it is the default language.
READMES = {"en-GB": ROOT / "README.md", "pt-BR": ROOT / "README.pt-BR.md"}


# The tools folder is not a package, so pytest needs its place before the import.
@pytest.fixture
def tools(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the build tools available for one test."""
    # monkeypatch removes the place again after the test.
    monkeypatch.syspath_prepend(str(ROOT / "tools"))


# A number that nobody can repeat is only a claim.
def test_the_results_can_be_measured_again() -> None:
    """A new run gives exactly the committed numbers."""
    # JSON turns tuples into lists, so the new results make the same journey as the file.
    assert json.loads(json.dumps(results())) == RESULTS


# The first number of the page deserves a second way to count it.
def test_the_days_of_the_trap_can_be_counted_by_hand(tmp_path: Path) -> None:
    """The gaps between approval and start add up to the measured days."""
    # The invented year.
    store = Store(tmp_path / "year.db")
    # Twelve records and five releases.
    seed(store)
    # Approval and start of each decision with a gap, as written in sample.json.
    gaps = [("2026-01-26", "2026-02-01"), ("2026-02-02", "2026-02-09"), ("2026-03-23", "2026-04-13")]
    # The three gaps of the second half; the one of ADR-L3-0002 ends early, because a newer approval was in force.
    gaps += [("2026-04-20", "2026-05-04"), ("2026-06-08", "2026-06-22"), ("2026-09-07", "2026-09-21")]
    # Days between two dates, added up.
    total = sum((day(end) - day(start)).days for start, end in gaps)
    # The same number as the day by day count.
    assert newest(AdrHub(store))["wrong_days"] == total


# A reader compares the two documents, and so does this test.
@pytest.mark.parametrize("code", READMES)
@pytest.mark.usefixtures("tools")
def test_the_readme_table_equals_the_results(code: str) -> None:
    """Every row of the results table comes from docs/results.json."""
    # Imported here, after the tools folder is known.
    import build_docs

    # The language switch of the build.
    import words

    # The document in this language.
    text = READMES[code].read_text(encoding="utf-8")
    # Everything inside the block uses this language.
    with words.language(code):
        # Each measure with its value.
        for measure, value in build_docs.facts(RESULTS):
            # The complete row, so a number cannot move to another line.
            assert f"| {words.say(measure)} | {words.say(value)} |" in text


# The limits are a promise too, and they must not differ between page and README.
@pytest.mark.parametrize("code", READMES)
@pytest.mark.usefixtures("tools")
def test_the_readme_has_every_limit(code: str) -> None:
    """The README lists the same limits as the page."""
    # Imported here, after the tools folder is known.
    import build_docs

    # The language switch of the build.
    import words

    # The document in this language.
    text = READMES[code].read_text(encoding="utf-8")
    # Everything inside the block uses this language.
    with words.language(code):
        # Limits that the README does not have.
        assert [limit for limit in build_docs.CONTENT["limits"] if words.say(limit) not in text] == []


# A figure from last month may show a rule that no longer exists.
@pytest.mark.parametrize("code", READMES)
@pytest.mark.usefixtures("tools")
def test_figures_and_pages_are_up_to_date(code: str) -> None:
    """Drawing again gives the committed files, and every text has a translation."""
    # Imported here, after the tools folder is known.
    import build_docs

    # The language switch of the build.
    import words

    # Read before the build, because the build writes the figures again.
    before = {file: file.read_text(encoding="utf-8") for file in [*DOCS.rglob("*.svg"), *DOCS.rglob("*.html")]}
    # Everything inside the block uses this language.
    with words.language(code):
        # Every figure and the page, compared as text.
        for file, text in build_docs.build().items():
            # The name helps to find the stale one.
            assert before[file] == text, file.name
    # A page that is half translated would confuse the reader.
    assert words.missing == []


# A page that needs another server stops working when that server does.
def test_the_pages_load_nothing_from_outside() -> None:
    """Links may leave the page; scripts, styles, pictures and fonts may not."""
    # Ways in which a browser loads something.
    loading = re.compile(r"""(?:\ssrc=["']|<link[^>]*href=["']|url\(|@import\s+["'])https?:""")
    # Both pages and all figures.
    files = [*DOCS.rglob("*.html"), *DOCS.rglob("*.svg")]
    # The names of the files that load something.
    assert [file.name for file in files if loading.search(file.read_text(encoding="utf-8"))] == []


# A broken link in a study guide ends the study.
def test_links_between_documents_work() -> None:
    """Every relative link leads to a file, and every document exists in both languages."""
    # The documents of the repository.
    documents = [*READMES.values(), *DOCS.rglob("*.md")]
    # Links with a missing target.
    broken = [
        f"{document.name}: {target}"  # where to look
        # Every document of both languages.
        for document in documents
        # Every address in round brackets, without its anchor.
        for target in re.findall(r"\]\(([^)#\s]+)\)", document.read_text(encoding="utf-8"))
        if not target.startswith("http") and not (document.parent / target).exists()  # only files are checked here
    ]
    # An empty list means that all links work.
    assert broken == []
    # The Portuguese folder.
    translated = {file.relative_to(DOCS / "pt-BR") for file in (DOCS / "pt-BR").rglob("*.md")}
    # The English files, without the Portuguese folder.
    english = {file.relative_to(DOCS) for file in DOCS.rglob("*.md") if "pt-BR" not in file.parts}
    # Working papers of version 4 have one language.
    english = {name for name in english if name.parts[0] != "superpowers"}
    # The same names on both sides.
    assert translated == english


# A test name in a document is evidence only while the test exists.
def test_the_evidence_in_the_documents_exists() -> None:
    """Every test that a document names is in the suite."""
    # The text of all tests.
    suite = "\n".join(file.read_text(encoding="utf-8") for file in (ROOT / "tests").glob("*.py"))
    # The names that the documents use.
    named = {
        name  # for example test_the_past_cannot_be_changed
        # Names may stand in any document.
        for document in [*READMES.values(), *DOCS.rglob("*.md")]
        for name in re.findall(r"`(test_\w+)`", document.read_text(encoding="utf-8"))  # every name in code style
    }
    # The documents do name tests, or this check would prove nothing.
    assert named
    # Names without a function.
    assert [name for name in named if f"def {name}(" not in suite] == []


# The simulator repeats two rules in JavaScript, so it needs a proof.
@pytest.mark.skipif(shutil.which("node") is None, reason="Node is not installed; only this test needs it")
def test_the_simulator_answers_like_python(tmp_path: Path) -> None:
    """For every day and for every search, the page and the hub give the same answer."""
    # The invented year.
    store = Store(tmp_path / "year.db")
    # The same story as in the page.
    seed(store)
    # The hub that knows the right answers.
    hub = AdrHub(store)
    # The files of the page itself, not copies.
    parts = [ROOT / "src" / "adr_hub" / "web" / "sky.js", DOCS / "site" / "simulator.js"]
    # Data first, as in the page.
    source = f"const HUB = {json.dumps(RESULTS['sample'])};\n" + "\n".join(p.read_text(encoding="utf-8") for p in parts)
    # The days of the year and the words of the demo.
    days = [(day("2026-01-01") + timedelta(days=n)).date().isoformat() for n in range(365)]
    # What was typed in each search.
    typed = [case["query"] for case in RESULTS["accents"]["cases"]]
    # The same questions for the page.
    questions = f"""
    const records = HUB.sky.stars.map((s) => ({{ ...s, sections: HUB.texts[s.number].sections }}));
    const lit = (d) => records.filter((s) => inForce(s, momentOf(d))).map((s) => s.number).sort();
    const top = (d) => newestApproved(records, HUB.texts, momentOf(d))?.star.number ?? "";
    const both = (t) => [oldSearch(records, t).sort(), newSearch(records, t).sort()];
    const days = {json.dumps(days)};
    const found = {json.dumps(typed)}.map(both);
    console.log(JSON.stringify({{ force: days.map(lit), newest: days.map(top), found }}));
    """
    # The text goes in through the standard input, so no quoting is needed.
    ran = subprocess.run(["node", "-"], input=source + questions, capture_output=True, encoding="utf-8", check=True)
    # The answers of the page.
    page = json.loads(ran.stdout)
    # The answers of the hub for each day.
    decisions = [hub.in_force(day(text))["decisions"] for text in days]
    # Only the numbers are compared.
    assert page["force"] == [[row["number"] for row in rows] for rows in decisions if isinstance(rows, list)]
    # Both searches, old and new.
    assert page["found"] == [[case["before"], case["now"]] for case in RESULTS["accents"]["cases"]]
    # The trap of 2 April, day 91 of the year.
    assert page["newest"][91] == "ADR-L2-0002"
