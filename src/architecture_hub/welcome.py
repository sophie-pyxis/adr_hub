"""The first time that a person comes in: their language, their situation, and the way they want to run the hub."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from .db import Actor, Db, Row, record, transaction
from .hub import Refused
from .knowledge import KnowledgeHub
from .notation import one_line
from .paths import BUDGETS, ENVIRONMENTS, FORMS, LIMITS, NEEDS, Fit, options, way
from .texts import valid


class ArchitectureHub(KnowledgeHub):
    """The whole hub."""

    def profile(self, person: str) -> Row | None:
        with transaction(self.dsn) as db:
            return self._profile(db, person)

    @staticmethod
    def _profile(db: Db, person: str) -> Row | None:
        return db.execute("SELECT * FROM profile WHERE person = %s", (person,)).fetchone()

    def set_language(self, actor: Actor, language: str) -> str:
        tag = valid(language)
        with transaction(self.dsn) as db:
            db.execute(
                "INSERT INTO profile (person, language) VALUES (%s, %s) ON CONFLICT (person) DO UPDATE SET language = EXCLUDED.language",
                (actor.person, tag),
            )
            record(db, actor, "language chosen", actor.person, language=tag)
        return tag

    def set_form(self, actor: Actor, form: str) -> str:
        """The first choice. On the own computer there is one way, so nothing else has to be asked."""
        if form not in FORMS:
            raise Refused(f"the form is one of {', '.join(FORMS)}")
        if form == "local":
            self.set_situation(actor, "nothing", "me", [], form=form)
            return self.choose_way(actor, "local")
        with transaction(self.dsn) as db:
            self._known(db, actor)
            db.execute(
                "UPDATE profile SET situation = %s, way = NULL WHERE person = %s",
                (json.dumps({"form": form}), actor.person),
            )
            record(db, actor, "form chosen", actor.person, form=form)
        return form

    def set_situation(
        self,
        actor: Actor,
        budget: str,
        serves: str,
        limits: Sequence[str],
        environments: str = "one",
        today: str = "",
        form: str = "",
    ) -> list[Fit]:
        """Keep what binds this person, and return the ready ways with the reasons for and against."""
        if environments not in ENVIRONMENTS:
            raise Refused(f"environments is one of {', '.join(ENVIRONMENTS)}")
        form = form or ((self.profile(actor.person) or {}).get("situation") or {}).get("form", "")
        found = options(budget, serves, limits, form)
        with transaction(self.dsn) as db:
            self._known(db, actor)
            situation = {
                "form": form,
                "budget": budget,
                "serves": serves,
                "limits": sorted(set(limits)),
                "environments": environments,
                "today": one_line(today, 400),
            }
            db.execute(
                "UPDATE profile SET situation = %s, way = NULL WHERE person = %s", (json.dumps(situation), actor.person)
            )
            record(db, actor, "situation described", actor.person, **situation)
        return found

    def ways(self, person: str) -> list[Fit]:
        row = self.profile(person)
        if not row or "budget" not in row["situation"]:
            raise Refused("first say what you can spend and what binds you")
        s = row["situation"]
        return options(s["budget"], s["serves"], s["limits"], s.get("form", ""))

    def choose_way(self, actor: Actor, name: str) -> str:
        """The person may also choose a way that does not fit; the reasons against it stay in the history."""
        chosen = way(name)
        against = next(f.reasons for f in self.ways(actor.person) if f.way.id == name)
        with transaction(self.dsn) as db:
            db.execute("UPDATE profile SET way = %s WHERE person = %s", (name, actor.person))
            record(db, actor, "way chosen", actor.person, way=name, against=[r[0] for r in against])
        return chosen.id

    def next_step(self, person: str) -> str | None:
        """What this person was not asked yet. Only the language is needed before anything else."""
        row = self.profile(person)
        if not row:
            return "language"
        if not row["situation"]:
            return "form"
        if "budget" not in row["situation"]:
            return "situation"
        return None if row["way"] else "way"

    @staticmethod
    def _known(db: Db, actor: Actor) -> None:
        if not ArchitectureHub._profile(db, actor.person):
            raise Refused("first choose a language")


FIELDS: dict[str, dict[str, Any]] = {"budget": BUDGETS, "serves": NEEDS, "limits": LIMITS, "environments": ENVIRONMENTS}
