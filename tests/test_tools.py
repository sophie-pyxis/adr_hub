"""Prove that the gates of the documentation really stop a fault.

What it does: feeds good and bad examples to the figure engine and to the explanation check.
Who calls it: pytest, on every push.
What it returns: nothing; a failed assertion stops the CI.

    bad figure -> Figure.check() -> fault named     bad code -> explain.faults() -> line named
"""

# Lets annotations name types that are defined later.
from __future__ import annotations

# sys.path needs the tools folder, which is not an installed package.
import sys

# Paths work the same on all systems.
from pathlib import Path

# pytest gives the checks for expected errors.
import pytest

# The repository is the folder above tests/.
ROOT = Path(__file__).resolve().parents[1]
# The tools are scripts, so their folder is added by hand.
sys.path.insert(0, str(ROOT / "tools"))

# These imports work only after the line above, so the linter is told to accept the order.
from explain import faults, main

# The engine under test.
from figures import Figure, FigureError


# A small figure that each test makes wrong in one way.
def _figure() -> Figure:
    """Return a figure with four boxes and no arrows."""
    # The words do not matter here, only the geometry.
    figure = Figure("t", "A title", "Test", "Read it.", "A test figure", height=300)
    # Two boxes on top.
    figure.box("a", 20, 20, 160, 60, "app", "A")
    # Right of the first one.
    figure.box("b", 400, 20, 160, 60, "app", "B")
    # Two boxes below.
    figure.box("c", 20, 200, 160, 60, "app", "C")
    # Under the second one.
    figure.box("d", 400, 200, 160, 60, "app", "D")
    # Ready for the arrows of the test.
    return figure


# The good case comes first, or a check that always fails would look fine.
def test_a_clean_figure_is_written() -> None:
    """A figure without faults becomes an SVG with a moving dot."""
    # Start with the four boxes.
    figure = _figure()
    # A straight arrow with a label beside it.
    figure.arrow("a", "c", "calls")
    # The dot is the sign of an animated arrow.
    assert "animateMotion" in figure.svg()


# Crossing lines are the most expensive fault for a reader.
def test_crossing_arrows_are_refused() -> None:
    """Two arrows that cross stop the build."""
    # Start with the four boxes.
    figure = _figure()
    # One arrow goes across the figure to the right.
    figure.arrow("a", "d", via=120)
    # The other goes across to the left and must meet the first.
    figure.arrow("b", "c", via=160)
    # The message must say what is wrong.
    with pytest.raises(FigureError, match="crosses"):
        # The check runs inside svg().
        figure.svg()


# A line through a box shows a connection that does not exist.
def test_an_arrow_through_a_box_is_refused() -> None:
    """An arrow may not pass through a box."""
    # Start with the four boxes.
    figure = _figure()
    # This box stands in the way.
    figure.box("wall", 230, 20, 120, 60, "risk", "Wall")
    # The straight line from A to B goes through it.
    figure.arrow("a", "b", out="right", into="left")
    # The message names the box.
    with pytest.raises(FigureError, match="wall"):
        # The check runs inside svg().
        figure.svg()


# Small text is the most common fault in diagrams.
def test_small_text_is_refused() -> None:
    """Text under the minimum size stops the build."""
    # Start with the four boxes.
    figure = _figure()
    # Nine pixels are not readable on a laptop.
    figure.text(20, 280, "too small", size=9)
    # The message names the text.
    with pytest.raises(FigureError, match="too small"):
        # The check runs inside svg().
        figure.svg()


# The gate must see a missing reason, or it protects nothing.
def test_a_line_without_a_reason_is_found(tmp_path: Path) -> None:
    """The check names the line that has no explanation."""
    # A file with one explained line and one bare line.
    source = '"""Opening text."""\n\n# This line has a good reason.\na = 1\nb = 2\n'
    # Write it where the test may write.
    path = tmp_path / "example.py"
    # The encoding is fixed, as in the repository.
    path.write_text(source, encoding="utf-8")
    # Only the bare line is reported.
    assert [message.rsplit(":", 1)[1].strip() for message in faults(path)] == ["b = 2"]


# The rule of this repository, applied to this repository.
def test_every_line_of_this_repository_is_explained() -> None:
    """No source file may have a line without an explanation."""
    # Zero is the success code of the command line version.
    assert main(ROOT) == 0
