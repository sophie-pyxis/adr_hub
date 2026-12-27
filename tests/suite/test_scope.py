"""Which decisions count for which file."""

import pytest

from architecture_hub.scope import Place, Scope, applies, disciplines, inside

F = frozenset
DECISIONS = {
    "all": Scope("everything"),
    "all-security": Scope("everything", "", F({"security"})),
    "area-credit": Scope("area", "credit"),
    "project-app-mobile": Scope("project", "app", F({"mobile"})),
    "repo-1": Scope("repository", "S-1"),
    "repo-1-data": Scope("repository", "S-1", F({"data"})),
    "path-sql": Scope("path", "S-1:sql/**"),
    "path-names": Scope("path", "S-1:*.tf", F({"devops"})),
}
FILES = [
    (Place("S-1", "credit", "score", "src/a.py", F({"backend"})), {"all", "area-credit", "repo-1"}),
    (
        Place("S-1", "credit", "score", "sql/x/a.sql", F({"data"})),
        {"all", "area-credit", "repo-1", "repo-1-data", "path-sql"},
    ),
    (
        Place("S-1", "credit", "score", "infra/main.tf", F({"devops", "security"})),
        {"all", "all-security", "area-credit", "repo-1", "path-names"},
    ),
    (Place("S-2", "retail", "app", "ui/a.kt", F({"mobile"})), {"all", "project-app-mobile"}),
    (Place("S-2", "retail", "app", "sql/a.sql", F({"data"})), {"all"}),
    # Nobody said which discipline this is, so nothing is hidden.
    (Place("S-2", "retail", "app", "x"), {"all", "all-security", "project-app-mobile"}),
]


@pytest.mark.parametrize(("place", "expected"), FILES)
def test_the_decisions_of_a_file(place: Place, expected: set[str]) -> None:
    assert {name for name, scope in DECISIONS.items() if applies(scope, place)} == expected


def test_a_child_stays_inside_its_parent() -> None:
    home = Place("S-1", "credit", "score")
    data = F({"data"})
    assert inside(Scope("repository", "S-1", data), Scope("area", "credit"), home)
    assert inside(Scope("repository", "S-1", data), Scope("everything", "", F({"data", "ai"})), home)
    assert not inside(Scope("repository", "S-1"), Scope("everything", "", data), home)
    assert not inside(Scope("repository", "S-1"), Scope("area", "retail"), home)
    assert not inside(Scope("everything"), Scope("repository", "S-1"), home)


def test_level_follows_reach_and_words_are_checked() -> None:
    assert [Scope(w, "x").level for w in ("path", "repository", "project", "area", "everything")] == [1, 2, 3, 4, 5]
    with pytest.raises(ValueError, match="unknown discipline: dta"):
        disciplines(["dta"])
    with pytest.raises(ValueError, match="must name it"):
        Scope("area")
