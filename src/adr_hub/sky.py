"""Place every record as a star, so that time and replacement can be seen together.

What it does: gives each record a position in time and a lane; a chain of replacements stays in one lane.
Who calls it: service.py for the live page, and tools/build_docs.py for the static page.
What it returns: a `Sky` with stars, lines and the number of lanes.

    records + links -> root of each chain -> first free lane -> x from the date -> Sky

    lane 0   ADR-1 ----supersedes---- ADR-2 ---- ADR-5
    lane 1          EVIDENCE-1
"""

# Lets a class name another one that is defined later.
from __future__ import annotations

# Dataclasses become JSON without extra code.
from dataclasses import dataclass

# Dates turn into distances.
from datetime import datetime

# Half the width of a name in the drawing, as a fraction of the time axis.
ROOM = 0.08


# One record in the drawing.
@dataclass(frozen=True)
class Star:
    """A record with its place in the sky."""

    # The number of the record, also its id in the drawing.
    number: str
    # Decides the shape of the star.
    kind: str
    # Shown when the star is selected.
    title: str
    # Decides the colour.
    status: str
    # Start of the period, when there is one.
    effective_from: str | None
    # End of the period, when there is one.
    effective_until: str | None
    # From 0, the oldest, to 1, the newest.
    x: float
    # The row, counted from the top.
    lane: int


# The whole drawing as data; the browser only paints it.
@dataclass(frozen=True)
class Sky:
    """Stars, lines and the size of the drawing."""

    # Moment at x = 0.
    start: str
    # Moment at x = 1.
    end: str
    # Number of rows.
    lanes: int
    # One star per record.
    stars: tuple[Star, ...]
    # Source, relation and target of each line.
    links: tuple[dict[str, object], ...]


# A pure function: the same records always give the same sky.
def sky(records: list[dict[str, object]], links: list[dict[str, object]]) -> Sky:
    """Lay out records, given oldest first."""
    # An empty hub still needs a valid drawing.
    if not records:
        # The page shows an invitation instead of stars.
        return Sky("", "", 0, (), ())
    # From each new record to the one that it replaced.
    replaced = {link["source"]: link["target"] for link in links if link["relation"] == "supersedes"}
    # A decision shines from its start date; other records from the day they were written.
    dates = [str(record["effective_from"] or record["created_at"]) for record in records]
    # The borders of the time axis; the fixed text form sorts like time.
    start, end = min(dates), max(dates)
    # One second at least, or a single record would divide by zero.
    span = max((_time(end) - _time(start)).total_seconds(), 1.0)
    # The distance from the start, as a fraction; four decimals are finer than a pixel.
    places = [round((_time(date) - _time(start)).total_seconds() / span, 4) for date in dates]
    # The records of each chain, under the number of the first one.
    chains: dict[object, list[float]] = {}
    # The first record of the chain of each record, in the order of the input.
    roots: list[object] = []
    # Oldest first, so old chains sit on top.
    for record, x in zip(records, places, strict=True):
        # Start at the record itself.
        root: object = record["number"]
        # Walk back to the first decision of the chain; the rules make a circle impossible.
        while root in replaced:
            # One step into the past.
            root = replaced[root]
        # Remember where this record belongs.
        roots.append(root)
        # The chain grows by one place.
        chains.setdefault(root, []).append(x)
    # Two chains may share a lane when their names do not touch.
    lanes = _lanes(chains)
    # One star per record.
    stars = [_star(record, x, lanes[root]) for record, x, root in zip(records, places, roots, strict=True)]
    # Tuples, because a drawing does not change.
    return Sky(start, end, max(lanes.values()) + 1, tuple(stars), tuple(links))


# One lane per chain would make a tall and empty drawing.
def _lanes(chains: dict[object, list[float]]) -> dict[object, int]:
    """Give each chain the first lane with room for it."""
    # The parts of each lane that are taken: left and right end.
    taken: list[list[tuple[float, float]]] = []
    # The lane of each chain, by its first record.
    lanes: dict[object, int] = {}
    # Same order as the records, so the result is stable.
    for root, places in chains.items():
        # Half the width of a name on both sides.
        left, right = min(places) - ROOM, max(places) + ROOM
        # Look from the top; the last candidate is a new lane, which is always free.
        lane = next(
            # The position of the first lane that fits.
            (n for n, spans in enumerate(taken) if all(right <= a or b <= left for a, b in spans)),
            # No lane fits, so open one more.
            len(taken),
        )
        # A new lane starts empty.
        if lane == len(taken):
            # It has no chains yet.
            taken.append([])
        # The place is used now.
        taken[lane].append((left, right))
        # Remember the lane of this chain.
        lanes[root] = lane
    # Every chain has one lane.
    return lanes


# The text form comes from the service, so it always parses.
def _time(text: str) -> datetime:
    """Read a stored moment."""
    # The standard library understands the form that it wrote.
    return datetime.fromisoformat(text)


# Rows from the database have no types, so they get them here.
def _star(row: dict[str, object], x: float, lane: int) -> Star:
    """Build one star from a row."""
    # Three words that always exist.
    number, kind, title = str(row["number"]), str(row["kind"]), str(row["title"])
    # An empty period stays empty and does not become the word "None".
    since, until = (str(row[name]) if row[name] else None for name in ("effective_from", "effective_until"))
    # All values in the order of the class.
    return Star(number, kind, title, str(row["status"]), since, until, x, lane)
