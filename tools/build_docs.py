"""Draw every figure of this repository and build the page, from the measured results only.

What it does: writes docs/img/*.svg and docs/index.html; `build()` gives the same texts to the tests.
Who calls it: `python tasks.py docs`, and tests/test_docs.py, which compares the result with Git.
What it returns: a dictionary of path and text, in the language that is active.

    docs/results.json + drawings below -> say() -> pt-BR: docs/index.html,    docs/img/pt/
                                               en-GB: docs/en/index.html, docs/img/
"""

# Lets annotations use modern forms on every supported version.
from __future__ import annotations

# Reads the results of the demo.
import json

# The figures are a list of functions.
from collections.abc import Callable

# Days turn into places on the time axis.
from datetime import date

# Paths work the same on all systems.
from pathlib import Path

# Values that came from JSON have no fixed type.
from typing import Any

# The language of the page that is being built.
import words

# The rules of the hub, so the figure of the levels cannot promise something else.
from adr_hub.domain import EVIDENCE_FROM_LEVEL, LEVELS, Kind, required_sections

# The drawing engine and its fixed colours.
from figures import BACKGROUND, INK, INK_SOFT, KINDS, Figure, sequence, text_width

# The opening scene.
from hero import scene

# The page template.
from page import Page, render

# The repository is the folder above tools/.
ROOT = Path(__file__).resolve().parents[1]
# The address used in the links of the page.
REPO = "https://github.com/sophie-pyxis/adr_hub"


# The scene says what the project is about before any word is read.
def hero(_: Any) -> Figure:
    """Draw the opening scene."""
    # The description for people who do not see the scene.
    alt = (
        # What is there.
        "At night, an observatory stands on a wall of card drawers. Paper cards float in the sky on golden lines. "
        # What it means.
        "A beam of light from the dome reaches the one card that glows: the decision in force."
    )
    # An empty kind means a scene without a reading key.
    figure = Figure("hero", "Find the decision that was in force, not the newest one", "", "", alt, height=404)
    # Ten units of air on both sides.
    figure.raw(f'<g transform="translate(10 0)">{scene(740, 400)}</g>')
    # The caller writes the file.
    return figure


# Day and month in digits could be read in two ways.
def _day(text: str) -> str:
    """Write 2026-04-13 as 13 Apr."""
    # The standard library knows the short names of the months.
    moment = date.fromisoformat(text[:10])
    # No zero before the day, as people write it.
    return f"{moment.day} {moment:%b}"


# The main figure: approval and effect are two different days.
def timeline(results: Any) -> Figure:
    """Draw the account rule over the year, with the releases."""
    # The measured part of the title.
    newest = results["newest"]
    # The finding with its number.
    title = f"On {newest['wrong_days']} of {newest['days']} days the newest approved decision was not in force"
    # How to read bars and gaps.
    how = "Green: the rule counts. Orange: approved, but not in force yet. Red lines: releases inside such a gap."
    # The description for people who do not see it.
    alt = (
        # Two sentences are enough to follow the text without the picture.
        "Three account rules over 2026, each approved one to three weeks before it starts. Two releases fall in a gap."
    )
    # Room for three rules and the releases.
    figure = Figure("timeline", title, "Timeline", how, alt, height=290)
    # The first day of the year is the left edge.
    zero = date(2026, 1, 1)

    # From a date in text form to a place on the canvas.
    def x(day: str) -> float:
        """Return the horizontal place of a day."""
        # 1.92 units per day fit the year into the width.
        return 30 + (date.fromisoformat(day[:10]) - zero).days * 1.92

    # Every second month keeps the grid light.
    for month, name in ((1, "Jan"), (3, "Mar"), (5, "May"), (7, "Jul"), (9, "Sep"), (11, "Nov")):
        # The first day of the month.
        place = x(f"2026-{month:02d}-01")
        # The line goes behind everything.
        figure.raw(f'<line x1="{place:g}" y1="6" x2="{place:g}" y2="240" stroke="#22282d"/>', behind=True)
        # The name stands beside the top of its line.
        figure.text(place + 5, 17, name, 13, INK_SOFT)
    # The stars of the sample, by number.
    stars = {star["number"]: star for star in results["sample"]["sky"]["stars"]}
    # The three versions of one rule.
    for row, number in enumerate(("ADR-L2-0001", "ADR-L2-0002", "ADR-L2-0004")):
        # The last rule has no end yet, so its bar reaches the end of the year.
        start, end = stars[number]["effective_from"], stars[number]["effective_until"] or "2026-12-31"
        # The day of the approval comes from the history.
        approved = next(event[0] for event in results["sample"]["texts"][number]["events"] if event[2] == "accepted")
        # Height of this rule.
        y = 58 + row * 60
        # Place and width of the dangerous piece: signed, but without effect.
        gap = f'x="{x(approved):g}" y="{y}" width="{x(start) - x(approved):g}" height="24"'
        # Orange, as in every figure for things that are not ready.
        figure.raw(f'<rect {gap} fill="{KINDS["source"]}"/>')
        # Place and width of the time in which the rule counts.
        bar = f'x="{x(start):g}" y="{y}" width="{x(end) - x(start):g}" height="24"'
        # Mint means "in force" in the whole project; the bar breathes, and its length never changes.
        figure.raw(f'<rect class="breathe" {bar} fill="{KINDS["core"]}" fill-opacity=".8"/>')
        # The last label grows to the left, or it would leave the canvas.
        side = "end" if row == 2 else "start"
        # The two dates in words, over the place where they are drawn.
        label = f"{number}: approved {_day(approved)}, in force {_day(start)}"
        # Where the label starts or ends.
        place = x("2026-12-31") if row == 2 else x(approved)
        # The space of the words, in the language of the figure.
        wide = text_width(words.say(label), 13.5) + 8
        # The plate starts four units before the words.
        left = place - (wide - 4 if row == 2 else 4)
        # A plate keeps the release lines away from the letters.
        figure.raw(f'<rect x="{left:g}" y="{y - 21}" width="{wide:g}" height="19" fill="{BACKGROUND}"/>')
        # Seven units keep the letters away from the bar.
        figure.text(place, y - 7, label, 13.5, anchor=side)
    # One line per release.
    for name, day in results["sample"]["releases"]:
        # In these two a rule was approved and not yet in force.
        trap = name in ("app 1.5.0", "app 2.1.0")
        # Red for the trap and grey for the others.
        colour = KINDS["risk" if trap else "external"]
        # The line is behind the bars, so it does not cover them.
        ends = f'x1="{x(day):g}" y1="26" x2="{x(day):g}" y2="240"'
        # Dashes separate it from the grid.
        figure.raw(f'<line {ends} stroke="{colour}" stroke-dasharray="4 4"/>', behind=True)
        # A mark at the foot of the line.
        figure.raw(f'<circle class="twinkle" cx="{x(day):g}" cy="240" r="5" fill="{colour}"/>')
        # Two releases are close, so one name goes a line lower.
        low = 280 if name == "app 1.6.0" else 262
        # The name of the release under its mark.
        figure.text(x(day), low, name, 13, colour if trap else INK_SOFT, anchor="middle")
    # The caller writes the file.
    return figure


# Who asks what: the outer view for everybody.
def context(_: Any) -> Figure:
    """Draw the people and systems around the hub."""
    # The finding as a sentence.
    title = "Four callers ask one archive, and the archive never leaves the computer"
    # The key explains the frame.
    how = "The frame is your computer. Arrows show who starts the conversation."
    # The description for people who do not see it.
    alt = "Author, approver, support and the release pipeline use ADR Hub, which keeps everything in one local file."
    # Three rows: callers, hub, file.
    figure = Figure("context", title, "Context (C4 level 1)", how, alt, height=400)
    # Everything inside is local.
    figure.frame(10, 130, 740, 262, "Your computer", "external")
    # The person who writes.
    figure.box("author", 20, 10, 165, 74, "person", "Author", "proposes and links", icon="person")
    # The second person.
    figure.box("approver", 205, 10, 165, 74, "person", "Approver", "accepts or rejects", icon="person")
    # The person with the ticket.
    figure.box("support", 390, 10, 165, 74, "person", "Support", "asks about a day", icon="person")
    # A machine that deploys, not a person.
    figure.box("pipeline", 575, 10, 165, 74, "external", "Pipeline", "records a release", icon="retry")
    # The system of this repository.
    about = "rules, history and the answer for a day"
    # The focus border marks the subject of the figure.
    figure.box("hub", 205, 180, 350, 78, "core", "ADR Hub", about, icon="graph", focus=True)
    # The file of the system.
    figure.box("file", 205, 306, 350, 70, "data", "var/adr_hub.db", "one private SQLite file", icon="database")
    # Each caller has its own place on the upper side.
    figure.arrow("author", "hub", in_at=0.08, via=108)
    # Straight down from the approver.
    figure.arrow("approver", "hub", in_at=0.2357)
    # Straight down from support.
    figure.arrow("support", "hub", in_at=0.7643)
    # From the right side.
    figure.arrow("pipeline", "hub", in_at=0.92, via=108)
    # One direction is enough, because a file never calls.
    figure.arrow("hub", "file", "reads and appends")
    # The caller writes the file.
    return figure


# Where the code lives and what depends on what.
def containers(_: Any) -> Figure:
    """Draw the parts inside the hub."""
    # The finding as a sentence.
    title = "The rules know nothing about the web or the database"
    # Arrows are dependencies here.
    how = "An arrow means 'uses'. No arrow leaves the rules, so they can be read and tested alone."
    # The description for people who do not see it.
    alt = "The page calls api.py, which uses access.py and service.py. The service uses domain.py, store.py and sky.py."
    # Four rows: browser, border, use cases and storage.
    figure = Figure("containers", title, "Containers and modules (C4 levels 2 and 3)", how, alt, height=470)
    # One process holds all the Python code.
    figure.frame(10, 110, 740, 240, "One Python process", "app")
    # The page in the browser.
    figure.box("page", 270, 10, 220, 66, "person", "Page in the browser", "paints, never decides", icon="window")
    # The border of the system.
    figure.box("api", 270, 146, 220, 70, "app", "api.py", "limits, person, role", icon="code")
    # The list of people.
    figure.box("access", 540, 146, 195, 70, "control", "access.py", "hashes of keys", icon="key")
    # The use cases.
    figure.box("service", 270, 264, 220, 70, "app", "service.py", "one transaction each", icon="layers")
    # The rules, which are the subject of the figure.
    figure.box("domain", 25, 264, 195, 70, "core", "domain.py", "rules as data", icon="shield", focus=True)
    # The layout of the graph.
    figure.box("sky", 540, 264, 195, 70, "core", "sky.py", "place of each star", icon="graph")
    # The storage sits outside the frame, because the file outlives the process.
    figure.box("store", 270, 388, 220, 74, "data", "store.py + SQLite", "triggers, seals, FTS5", icon="database")
    # HTTP on this computer only.
    figure.arrow("page", "api", "HTTP, 127.0.0.1")
    # Who is calling?
    figure.arrow("api", "access", out="right", into="left")
    # Which use case?
    figure.arrow("api", "service")
    # May this happen?
    figure.arrow("service", "domain", out="left", into="right")
    # Where does each star go?
    figure.arrow("service", "sky", out="right", into="left")
    # Read, check and append.
    figure.arrow("service", "store")
    # The store builds the records of the domain.
    figure.arrow("store", "domain", out="left", into="bottom")
    # The caller writes the file.
    return figure


# The overlap that the test forces.
def overlap(results: Any) -> Figure:
    """Draw two requests that ask for a number at the same moment."""
    # The numbers were measured by the demo.
    first, second = results["overlap"]["sequence"]
    # The finding as a sentence.
    title = "Two requests at once get two numbers, because the second one waits"
    # Time runs down.
    how = "Read from top to bottom. Solid lines are requests, dashed lines are answers."
    # The description for people who do not see it.
    alt = "Request A takes the write lock and number one. Request B asks for the lock, waits, and gets number two."
    # The height follows the number of messages.
    figure = Figure("overlap", title, "Sequence", how, alt, height=460)
    # The file stands in the middle, because both requests need it.
    actors = [("a", "Request A", "person"), ("s", "SQLite file", "data"), ("b", "Request B", "person")]
    # The order that the test forces.
    messages = [
        ("a", "s", "BEGIN IMMEDIATE", "call"),  # A takes the lock
        ("s", "a", first, "reply"),  # A has a number and has not finished
        ("b", "s", "BEGIN IMMEDIATE", "call"),  # B arrives at the worst moment
        ("b", "b", "waits, and has read nothing", "risk"),  # the step that saves the number
        ("a", "s", "COMMIT", "call"),  # A finishes its work
        ("s", "b", "the lock is free", "reply"),  # B starts only now
        ("s", "b", second, "reply"),  # B sees the number of A
        ("b", "s", "COMMIT", "call"),  # both records are stored
    ]
    # One shared way to draw sequences.
    sequence(figure, actors, messages)
    # The caller writes the file.
    return figure


# The life of a record in one picture.
def states(_: Any) -> Figure:
    """Draw the states of a decision and what moves it."""
    # The finding as a sentence.
    title = "Approved is not the same as in force, and nothing is ever erased"
    # Two kinds of change.
    how = "Solid arrows are steps by a person. Dashed arrows happen when a date arrives."
    # The description for people who do not see it.
    alt = "Proposed goes to rejected or approved. Approved is in force on its start date, until a replacement starts."
    # One main column with a branch on each side.
    figure = Figure("states", title, "State machine", how, alt, height=440)
    # The first state.
    figure.box("proposed", 280, 10, 210, 66, "source", "Proposed", "needs a second person", icon="file")
    # The refusal keeps its reason.
    figure.box("rejected", 20, 10, 190, 66, "risk", "Rejected", "kept with its reason", icon="warning")
    # Signed, and still without effect.
    figure.box("approved", 280, 130, 210, 66, "gold", "Approved", "start date in the future", icon="clock")
    # The state that everybody looks for.
    figure.box("force", 280, 250, 210, 66, "core", "In force", "this is the rule", icon="tick", focus=True)
    # The past stays available.
    figure.box("history", 280, 370, 210, 62, "external", "Superseded", "still answers old dates", icon="layers")
    # The new decision that causes the end.
    figure.box("new", 555, 250, 190, 66, "gold", "Replacement", "approved as well", icon="file")
    # The second person says no.
    figure.arrow("proposed", "rejected", out="left", into="right")
    # The second person says yes.
    figure.arrow("proposed", "approved", "a second person accepts")
    # Nobody has to press a button.
    figure.arrow("approved", "force", "the start date arrives", dashed=True)
    # The end of one rule is the start of the other.
    figure.arrow("force", "history", "the replacement starts", dashed=True, side="left")
    # The line that the graph shows.
    figure.arrow("new", "history", out="bottom", into="right")
    # The caller writes the file.
    return figure


# The defect of the original complaint, letter by letter.
def accents(results: Any) -> Figure:
    """Draw the path of an accented word, before and now."""
    # Measured by the demo.
    found = results["accents"]
    # Both halves of the comparison.
    before, now = f"{found['found_before']} of {found['words']}", f"{found['found_now']} of {found['words']}"
    # The finding with its numbers.
    title = f"Words with accents found: {before} in version 2, {now} in version 3"
    # The two sides use the same steps, so they can be compared row by row.
    how = "Left: version 2. Right: version 3. Both receive the same word at the top."
    # The description for people who do not see it.
    alt = "Version 2 stored façade with escape signs and found nothing. Version 3 stores letters and ignores accents."
    # Four rows: the word, what is stored, how it is compared, and the answer.
    figure = Figure("accents", title, "Before and after", how, alt, height=440)
    # The old side.
    figure.frame(10, 96, 360, 336, "Version 2", "risk")
    # The new side.
    figure.frame(390, 96, 360, 336, "Version 3", "core")
    # The common start.
    figure.box("word", 270, 6, 220, 58, "person", "façade", "the word in a decision", icon="person")
    # The defect: the letter was replaced before it was stored.
    figure.box("escape", 40, 136, 300, 66, "source", "fa\\u00e7ade", "JSON with escape signs", icon="code")
    # The comparison looks for the letter and meets the escape.
    figure.box("instr", 40, 244, 300, 66, "app", "Is 'façade' inside?", "compares sign by sign", icon="window")
    # The wrong answer.
    figure.box("zero", 40, 352, 300, 62, "risk", "0 records", "no error, only silence", icon="warning")
    # The new storage.
    figure.box("plain", 420, 136, 300, 66, "source", "façade", "JSON with real letters", icon="file")
    # The index keeps a form of the word that has no accent.
    figure.box("fts", 420, 244, 300, 66, "data", "Index entry: facade", "FTS5 removes the accent", icon="database")
    # The right answer.
    answer = "found with and without accents"
    # The focus border marks the goal.
    figure.box("one", 420, 352, 300, 62, "core", "ADR-L3-0002", answer, icon="tick", focus=True)
    # To the old side.
    figure.arrow("word", "escape", out="left")
    # To the new side.
    figure.arrow("word", "plain", out="right")
    # Down the old side.
    figure.arrow("escape", "instr")
    # The end of the old side.
    figure.arrow("instr", "zero", kind="risk")
    # Down the new side.
    figure.arrow("plain", "fts")
    # The end of the new side.
    figure.arrow("fts", "one", kind="core")
    # The caller writes the file.
    return figure


# What is stored and what is only calculated.
def data_model(_: Any) -> Figure:
    """Draw the tables and the two views."""
    # The finding as a sentence.
    title = "Status and graph are read from the history, so they cannot disagree with it"
    # Colours separate facts from readings.
    how = "Blue and gold tables are facts that only grow. Green ones are views, calculated on each read."
    # The description for people who do not see it.
    alt = "The tables record, event and release only grow. The views state and link are calculated from the events."
    # Three rows: facts, readings, and the facts about production.
    figure = Figure("data-model", title, "Data model", how, alt, height=476)
    # The text of the decision.
    record = [("number", "never used twice"), ("level", "reach, 1 to 5"), ("title, sections", "the text")]
    # The name of the person never comes from the request.
    figure.table("record", 20, 10, 310, "data", "record", [*record, ("author", "from the key")])
    # The history needs an order, a person and sometimes a second record.
    event = [("id, at", "order and moment"), ("actor, action", "who did what"), ("target", "the other record")]
    # The last two columns answer "since when" and "is it intact".
    event += [("effective_from", "when it counts"), ("hash", "seals all before it")]
    # Five columns make the taller table.
    figure.table("event", 430, 10, 310, "data", "event", event)
    # The period includes its start and not its end, so two rules never overlap.
    state = [("status", "from the last step"), ("effective_from", "included"), ("effective_until", "not included")]
    # The first reading.
    figure.table("state", 20, 256, 310, "core", "state (view)", state)
    # Lines of the graph.
    link = [("source", "new record or evidence"), ("relation", "supersedes, supports"), ("target", "other record")]
    # The second reading.
    figure.table("link", 430, 256, 310, "core", "link (view)", link)
    # Facts about production stand alone.
    figure.box("release", 225, 410, 310, 58, "gold", "release", "name and moment of deployment", icon="cloud")
    # Each event belongs to one record.
    figure.arrow("event", "record", out="left", into="right", out_at=0.4271, in_at=0.5)
    # Records give the rows.
    figure.arrow("record", "state", in_at=0.3, out_at=0.3)
    # Events give the status.
    figure.arrow("event", "state", out_at=0.2, in_at=0.8, via=214)
    # Events give the lines.
    figure.arrow("event", "link", out_at=0.6, in_at=0.6)
    # The caller writes the file.
    return figure


# The path of the second person.
def acceptance(_: Any) -> Figure:
    """Draw the questions before an acceptance."""
    # The finding as a sentence.
    title = "Four questions need a yes before a decision is accepted"
    # Down is yes.
    how = "Follow the green path down. Each 'no' leaves to the right with a sentence that explains it."
    # The description for people who do not see it.
    alt = "Still proposed? Another person? Evidence from level 4? Start today or later? Then the decision is accepted."
    # Five rows: four questions and the end.
    figure = Figure("acceptance", title, "Decision tree", how, alt, height=506)
    # Question, explanation and the answer for a no.
    steps = [
        ("Still proposed?", "closed records stay closed", "'rejected' cannot become 'accepted'"),  # life of a record
        ("Another person?", "the key says who is asking", "the author cannot accept it"),  # the second person
        ("Evidence, from level 4?", "rejected evidence does not count", "level 4 needs evidence"),  # a wide decision
        ("Start today or later?", "nobody followed it in the past", "no effect before approval"),  # the two dates
    ]
    # One row per question.
    for row, (question, detail, refusal) in enumerate(steps):
        # Equal distances keep the arrows equal.
        y = 6 + row * 106
        # The question stands on the left, so the path runs straight down.
        figure.box(f"q{row}", 30, y, 290, 66, "control", question, detail, icon="shield")
        # The answer of the API.
        figure.box(f"n{row}", 430, y, 300, 66, "risk", "409", refusal, icon="warning")
        # The way out.
        figure.arrow(f"q{row}", f"n{row}", "no", out="right", into="left", kind="risk")
        # The first question has nothing above it.
        if row:
            # The green path.
            figure.arrow(f"q{row - 1}", f"q{row}", "yes", kind="core")
    # The end of the path.
    figure.box("yes", 30, 430, 290, 66, "core", "Accepted", "one event, one new seal", icon="tick", focus=True)
    # The last yes.
    figure.arrow("q3", "yes", "yes", kind="core")
    # The caller writes the file.
    return figure


# People ask first how much they have to write.
def levels(_: Any) -> Figure:
    """Draw the reach of each level and what it adds, read from the rules."""
    # How many sections the narrowest and the widest decision need.
    few, many = (len(required_sections(Kind.ADR, level)) for level in (LEVELS[0], LEVELS[-1]))
    # The finding with its numbers.
    title = f"A wider reach asks for more proof: from {few} sections to {many}, and evidence"
    # How to read the two columns.
    how = "Left: how far the decision reaches. Right: what the hub asks for at that level."
    # The description for people who do not see it.
    alt = "Levels 1 and 2 need context, decision and consequences. Level 3 adds options. Levels 4 and 5 add cost, privacy and evidence."
    # One row per level.
    figure = Figure("levels", title, "Two columns", how, alt, height=440)
    # Reach and colour of each level, from the narrowest to the widest.
    reach = [
        ("one team, one part", "external"),  # the everyday choices
        ("one repository or system", "external"),  # still inside one team
        ("several teams", "data"),  # the first level that others notice
        ("a business area", "app"),  # money and privacy come in
        ("the whole organisation", "gold"),  # a principle for all
    ]
    # What the level below asked for; nothing, before the first one.
    before: tuple[str, ...] = ()
    # Level, reach and colour belong together.
    for level, (words_of_reach, kind) in zip(LEVELS, reach, strict=True):
        # A steady distance between the rows.
        y = 6 + (level - 1) * 86
        # The widest level is the one to notice.
        wide = level == LEVELS[-1]
        # The reach is on the left.
        figure.box(f"l{level}", 24, y, 300, 70, kind, f"Level {level}", words_of_reach, icon="layers", focus=wide)
        # All sections of this level.
        now = required_sections(Kind.ADR, level)
        # What the level below did not ask for.
        added = [name for name in now if name not in before]
        # Evidence is a rule of its own, beside the sections.
        added += ["evidence"] if level == EVIDENCE_FROM_LEVEL else []
        # Nothing new is worth saying too.
        ask = ", ".join(added) if added else f"the same as level {level - 1}"
        # From the second level on, the list only adds to the one before.
        ask = f"also {ask}" if added and before else ask
        # The next level compares itself with this one.
        before = now
        # The demand is on the right.
        figure.box(f"a{level}", 424, y, 312, 70, kind, ask, icon="file" if added else "", focus=wide)
        # One short arrow joins reach and demand.
        figure.arrow(f"l{level}", f"a{level}", out="right", into="left", kind=kind)
    # The caller writes the file.
    return figure


# A meeting without a rhythm becomes a queue.
def review(_: Any) -> Figure:
    """Draw the five steps of a review and what the hub gives to each."""
    # The finding as a sentence.
    title = "A review in five steps, and nobody reads a record for the first time in the room"
    # How to read the two columns.
    how = "Top to bottom: the steps for people. On the right, what the hub gives to each step."
    # The description for people who do not see it.
    alt = "Agenda, recap, options, decision and notes. The hub gives proposals, rules in force, sections, a start date and history."
    # Five rows with room for the arrows.
    figure = Figure("review", title, "Process", how, alt, height=560)
    # Step, when it happens, what the hub gives, and its picture.
    steps = [
        ("Agenda", "one week before", "Open proposals", "the list to send", "source", "file"),  # people can prepare
        ("Recap", "the first 10 minutes", "Decisions in force", "what counts today", "data", "clock"),  # the last promises
        ("Options", "15 minutes for each record", "Options and cost", "the price of each one", "app", "chart"),  # the real work
        ("Decision", "read aloud, by a second person", "A start date", "approval is not effect", "core", "tick"),  # what people came for
        ("Notes", "within 24 hours", "The history", "who, when and why", "gold", "layers"),  # what remains afterwards
    ]  # fmt: skip
    # One row per step.
    for row, (step, when, gives, detail, kind, icon) in enumerate(steps):
        # The arrows need the space between the rows.
        y = 6 + row * 112
        # What people do.
        figure.box(f"s{row}", 24, y, 330, 74, kind, step, when, icon=icon, focus=step == "Decision")
        # What the hub answers.
        figure.box(f"h{row}", 444, y, 292, 74, "external", gives, detail, icon="database")
        # The hub helps the step, so the arrow points to it.
        figure.arrow(f"h{row}", f"s{row}", out="left", into="right", dashed=True)
        # The first step has nothing above it.
        if row:
            # From one step to the next.
            figure.arrow(f"s{row - 1}", f"s{row}", kind=kind)
    # The caller writes the file.
    return figure


# What happens when somebody edits the file.
def tampering(results: Any) -> Figure:
    """Draw the path from an edited file to the repair."""
    # Measured by the demo.
    event = results["attacks"]["edited_event"]
    # The finding with its number.
    title = f"An edited file is noticed: the audit names event {event}"
    # From cause to repair.
    how = "Follow the arrows from the attack, in red. The dashed arrow is the check for a file rewritten as a whole."
    # The description for people who do not see it.
    alt = "Somebody edits a title in the file. Its seal no longer matches, the audit names the event, a backup helps."
    # Three rows in two columns.
    figure = Figure("tampering", title, "Failure and recovery", how, alt, height=394)
    # The trigger must go first, or the database refuses the change.
    attack = "drops a trigger, changes a title"
    # The trigger must go first, or the database refuses the change.
    figure.box("edit", 30, 10, 300, 70, "risk", "Someone edits the file", attack, icon="warning")
    # What the attacker forgets.
    figure.box("seal", 430, 10, 300, 70, "data", "The seal is the old one", "it covered the old title", icon="key")
    # The check runs only when a person or a schedule starts it.
    figure.box("verify", 430, 160, 300, 70, "control", "python tasks.py verify", "calculates every seal", icon="shield")
    # The answer is one number, which says where to look.
    figure.box("named", 30, 160, 300, 70, "gold", f"Event {event} does not match", "all before it is good", icon="tick")
    # The seal shows that a text changed, and only a copy shows how it was.
    figure.box("backup", 30, 310, 300, 74, "data", "Compare with a backup", "from the backup command", icon="database")
    # The second line of defence.
    figure.box("kept", 430, 310, 300, 74, "external", "Seal kept elsewhere", "shows a file made anew", icon="file")
    # The attack leaves a trace.
    figure.arrow("edit", "seal", out="right", into="left", kind="risk")
    # Nothing happens until somebody checks.
    figure.arrow("seal", "verify", "next audit")
    # The check gives one number.
    figure.arrow("verify", "named", out="left", into="right")
    # People repair, the tool does not.
    figure.arrow("named", "backup", "repair")
    # A complete rewrite has valid seals, so only an outside copy helps.
    figure.arrow("verify", "kept", "compare the last seal", dashed=True)
    # The caller writes the file.
    return figure


# The measured differences side by side.
def measures(results: Any) -> Figure:
    """Draw the results of the demo as bars."""
    # The two groups of numbers.
    attacks, found = results["attacks"], results["accents"]
    # Short names keep the title readable.
    old, tried = attacks["accepted_before"], attacks["tried"]
    # The finding with its numbers.
    title = (
        # The worst result of version 2 goes into the title.
        f"Version 2 accepted {old} of {tried} attempts to change the past; version 3 accepted {attacks['accepted_now']}"
    )
    # Two groups with their own scale.
    how = "Bars start at zero. A full bar is the total in the heading. Red is version 2 and green is version 3."
    # The description for people who do not see it.
    alt = "Two groups of bars. Version 3 accepts no attempt to change the past and finds all words with accents."
    # Two groups of two bars.
    figure = Figure("measures", title, "Bar chart of measured results", how, alt, height=232)
    # Heading, values and total of each group.
    headings = (
        # Less is better in this group.
        f"Attempts to change the past that were accepted, of {tried}",
        # More is better in this group.
        f"Words with accents that were found, of {found['words']}",
    )
    # Version 2, version 3 and the total of each group; the first group should be low and the second one high.
    values = ((old, attacks["accepted_now"], tried), (found["found_before"], found["found_now"], found["words"]))
    # One group under the other.
    for row, (heading, (before, now, total)) in enumerate(zip(headings, values, strict=True)):
        # The heading carries the scale.
        figure.text(20, 20 + row * 120, heading, 14, INK, bold=True)
        # The same colours in both groups.
        rows = [("Version 2", before, str(before), "risk"), ("Version 3", now, str(now), "core")]
        # A full bar is the total, so the lengths can be compared.
        figure.bars(20, 34 + row * 120, 720, rows, label_width=110, top=total)
    # The caller writes the file.
    return figure


# Captions, decisions and limits are plain sentences, so they live in a data file that is easy to edit.
CONTENT = json.loads((ROOT / "docs" / "site" / "content.json").read_text(encoding="utf-8"))
# Figures in reading order: the answer, the users, the code, the life, the rules, the faults and the numbers.
FIGURES: list[Callable[[Any], Figure]] = [
    # The two dates, the outer view and the inner view come first.
    *(timeline, context, containers),
    # Then what may happen to a decision, and what happens when two requests meet.
    *(levels, states, acceptance, review, overlap),
    # Then the reported defect, the storage, the audit and the measures.
    *(accents, data_model, tampering, measures),
]
# The rules and the search, line by line; the other files have the same comments in the repository.
CODE = ["src/adr_hub/domain.py", "src/adr_hub/text.py"]
# The caption says why the picture is here.
PICTURE = "A folder leaves the archive, and an arrow joins it to the building in use. This project stores that arrow."
# The article explains the question in depth.
ARTICLE = (
    # The site and the author.
    "https://dev.to/sophie-pyxis/"
    # The name of the article, which is in Portuguese.
    "architecture-repository-no-togaf-encontre-a-decisao-que-vale-para-a-versao-em-producao-1k3m"
)


# The same rows go to the page and to the test of the README.
def facts(results: Any) -> list[list[str]]:
    """Return the table of results: measure and value."""

    # Counts without their total mean nothing.
    def of(group: str, part: str, whole: str) -> str:
        """Write a measured count with its total."""
        # The same words in every row.
        return f"{results[group][part]} of {results[group][whole]}"

    # The order goes from the question of the reader to the inner workings.
    return [
        ["Days on which the newest approved decision was not in force", of("newest", "wrong_days", "days")],  # the trap of the case
        ["Releases deployed inside such a gap", of("newest", "wrong_releases", "releases")],  # the same trap in production
        ["Words with accents found, version 2", of("accents", "found_before", "words")],  # the defect that people reported
        ["Words with accents found, version 3", of("accents", "found_now", "words")],  # the same words after the repair
        ["Attempts to change the past accepted, version 2", of("attacks", "accepted_before", "tried")],  # the defect that nobody saw
        ["Attempts to change the past accepted, version 3", of("attacks", "accepted_now", "tried")],  # the same attempts after the repair
        ["Different numbers for parallel proposals", of("parallel", "numbers", "proposals")],  # a promise that was kept
    ]  # fmt: skip


# The simulator shows titles, actions and reasons; the texts of the sections are only searched.
def shown(results: Any) -> list[str]:
    """Return the texts of the sample that people read in the simulator."""
    # One title per record.
    found = [star["title"] for star in results["sample"]["sky"]["stars"]]
    # The history of every record.
    for text in results["sample"]["texts"].values():
        # Action and reason; the other fields are names and dates.
        found += [word for event in text["events"] for word in event[2:4] if word]
    # Each text once, in a stable order.
    return list(dict.fromkeys(found))


# Files, tables, columns and commands have no language.
SAME = """
ADR Hub|Pipeline|COMMIT|BEGIN IMMEDIATE|HTTP, 127.0.0.1|façade|fa\\u00e7ade|api.py|access.py|service.py|domain.py|sky.py
store.py + SQLite|var/adr_hub.db|record|event|release|state (view)|link (view)|number|level|title, sections|author
id, at|actor, action|target|effective_from|effective_until|hash|status|source|relation
python tasks.py verify|python tasks.py demo
"""


# Names must not appear in the list of missing translations.
def names(results: Any) -> set[str]:
    """Return the texts that are equal in both languages."""
    # The fixed names from the list above.
    found = {name for line in SAME.split("\n") for name in line.split("|")}
    # Numbers of the records.
    found |= {star["number"] for star in results["sample"]["sky"]["stars"]}
    # What was typed in the searches.
    found |= {case["query"] for case in results["accents"]["cases"]}
    # Numbers given in the forced overlap, and names of releases.
    return found | {*results["overlap"]["sequence"], *(name for name, _ in results["sample"]["releases"])}


# The content of the page for the shared template.
def page(results: Any) -> Page:
    """Return the page with the numbers of the last demo."""
    # The rows of the main table, and their values by position.
    rows = facts(results)
    # The command that gives every number.
    source = "python tasks.py demo"
    # Counts are easier to compare than lists of numbers.
    searches = [
        # What was typed and what each version found.
        [c["query"], str(len(c["before"])), str(len(c["now"]))]
        # One row per search, in the order of the demo.
        for c in results["accents"]["cases"]
    ]
    # The problem and the answer.
    lead = (
        # The problem comes first, because the reader has it already.
        "An incident points to a version in production, and the archive holds several decisions about the same rule. "
        # The answer names the two promises of the project.
        "ADR Hub finds the one that counted on that day, and keeps a history that the API cannot edit."
    )
    # Four numbers for a reader with one minute.
    numbers = [
        # The trap of the case is the first card.
        (rows[0][1], "days on which the newest approved decision was not in force", source),
        # The defect that people reported.
        (rows[3][1], f"words with accents found; version 2 found {rows[2][1]}", source),
        # The defect that nobody had noticed.
        (rows[5][1], f"attempts to change the past accepted; version 2 accepted {rows[4][1]}", source),
        # The promise of the first versions that still holds.
        (rows[6][1], "parallel proposals received a number of their own", source),
    ]
    # Both tables: caption, header and rows.
    tables = [
        # The same rows as in the README.
        ("Measured by the demo", ["Measure", "Result"], rows),
        # Every search of the demo, also the ones that worked before.
        (
            # Every search of the demo, also the ones that worked before.
            "The same words in both versions",
            # The two versions stand side by side.
            ["Typed", "Records found, version 2", "Records found, version 3"],
            # One row per word, from the results file.
            searches,
        ),
    ]
    # Links to the records of this repository.
    folder = "docs/pt-BR/adr" if words.current == "pt-BR" else "docs/adr"
    # One link per decision, to the document in the same language.
    address = f"{REPO}/blob/main/{folder}"
    # Number, choice, reason and link; the number is the start of the file name.
    decisions = [
        # The four fields that the template shows.
        (item["file"][:4], item["choice"], item["reason"], f"{address}/{item['file']}.md")
        # In the order in which they were taken.
        for item in CONTENT["decisions"]
    ]
    # Names and captions of the figures, in the order of the file.
    figures = list(CONTENT["captions"].items())
    # The invented year, plus the words that the simulator shows from it.
    sample = results["sample"] | {"words": {text: words.say(text) for text in shown(results)}}
    # "<" is escaped, or a text with a tag could close the script.
    data = f"const HUB = {json.dumps(sample, ensure_ascii=False)};".replace("<", "\\u003c")
    # Everything that the template needs.
    return Page(
        title="ADR Hub: which decision was in force?",  # the name and the question
        lead=lead,  # the first thing that people read
        repo=REPO,  # the link at the top
        # The night scene under the title.
        hero="hero",
        # Four cards for a reader in a hurry.
        numbers=numbers,
        # The design in ten pictures.
        figures=figures,
        code=CODE,  # explained line by line
        # The evidence behind the cards.
        results=tables,
        limits=CONTENT["limits"],  # what is missing
        # Each choice with its reason.
        decisions=decisions,
        # The version in development, apart from the measured one.
        following=(CONTENT["version4"]["title"], CONTENT["version4"]["lead"], CONTENT["version4"]["rows"]),
        simulator_title="Try it: which rule counted that day?",  # the question of the simulator
        pictures=[("img/dev/archive-to-building.jpeg", PICTURE, ARTICLE)],  # one picture that explains the idea
        data=data,  # the invented year
        scripts=["src/adr_hub/web/sky.js"],  # the same drawing as in the live page
    )


# One place knows where the numbers are.
def load() -> Any:
    """Return the results of the last demo."""
    # Accents need UTF-8 on Windows too.
    return json.loads((ROOT / "docs" / "results.json").read_text(encoding="utf-8"))


# The same function serves the task, which writes, and the test, which compares.
def build() -> dict[Path, str]:
    """Return every figure and the page in the current language, and write the figures."""
    # The only source of numbers.
    results = load()
    # The dictionary holds sentences only.
    words.same |= names(results)
    # The scene first, then the figures in reading order.
    made = [function(results) for function in (hero, *FIGURES)]
    # svg() stops the build when a layout has a fault, in both languages.
    files = {words.figures_folder() / f"{figure.name}.svg": figure.svg() for figure in made}
    # The page includes the figures from the disk, so they are written first.
    for file, text in files.items():
        # The folder of the second language may be new.
        file.parent.mkdir(parents=True, exist_ok=True)
        # The same line ends on every system.
        file.write_text(text, encoding="utf-8", newline="\n")
    # The page belongs to the same set of files.
    return files | {words.page_file(): render(page(results))}


# The task calls this function.
def main() -> None:
    """Write figures and page in both languages, and list what has no translation."""
    # Portuguese first, because its page opens first.
    for code in words.LANGUAGES:
        # Everything inside the block uses this language.
        with words.language(code):
            # Figures were written already; the page is new here.
            for file, text in build().items():
                # The folder of the English page may be new.
                file.parent.mkdir(parents=True, exist_ok=True)
                # The same line ends on every system.
                file.write_text(text, encoding="utf-8", newline="\n")
    # An empty dictionary means that both languages are complete.
    print(json.dumps(dict.fromkeys(words.missing, ""), indent=1, ensure_ascii=False))


# Runs only as a script, never on import.
if __name__ == "__main__":
    # The same path for a person and for the CI.
    main()
