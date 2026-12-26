"""REST API. The actor comes from the key, never from the body."""

import hmac
import json
import os
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field

from .domain import Kind, Role, RuleBroken, Status
from .service import AdrHub, NotFound
from .store import Store


@dataclass(frozen=True)
class User:
    name: str
    role: Role


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Proposal(Body):
    kind: Kind = Kind.ADR
    level: int | None = None
    title: str = Field(min_length=5, max_length=200)
    sections: dict[str, str]


class Evidence(Body):
    evidence: str


class Decision(Body):
    status: Status
    reason: str = Field(max_length=2000)
    replaced_by: str | None = None


def create_app(hub: AdrHub, users: dict[str, User]) -> FastAPI:
    """`users` maps an API key to a person and a role."""
    app = FastAPI(title="ADR Hub", version="2.0.0")
    header = APIKeyHeader(name="x-api-key", auto_error=False)

    def current(key: Annotated[str | None, Depends(header)]) -> User:
        given = (key or "").encode()
        for known, user in users.items():
            if hmac.compare_digest(known.encode(), given):
                return user
        raise HTTPException(401, "a valid x-api-key is required")

    def at_least(role: Role):
        order = list(Role)

        def check(user: Annotated[User, Depends(current)]) -> User:
            if order.index(user.role) < order.index(role):
                raise HTTPException(403, f"this action needs the role '{role}'")
            return user

        return Depends(check)

    reader, author, approver = (at_least(role) for role in Role)

    @app.exception_handler(RuleBroken)
    def rule_broken(_: Request, error: RuleBroken) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=409)

    @app.exception_handler(NotFound)
    def not_found(_: Request, error: NotFound) -> JSONResponse:
        return JSONResponse({"detail": f"{error} not found"}, status_code=404)

    @app.get("/health")
    def health() -> dict:
        hub.search(limit=1)  # fails when the database is unreachable
        return {"status": "ok"}

    @app.post("/records", status_code=201)
    def propose(body: Proposal, user: User = author) -> dict:
        return hub.propose(user.name, body.kind, body.title, body.sections, body.level)

    @app.get("/records", dependencies=[reader])
    def search(
        text: str = "",
        status: Status | None = None,
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
    ) -> list[dict]:
        return hub.search(text, status, limit)

    @app.get("/records/{number}", dependencies=[reader])
    def read(number: str) -> dict:
        return hub.read(number)

    @app.get(
        "/records/{number}/markdown",
        response_class=PlainTextResponse,
        dependencies=[reader],
    )
    def markdown(number: str) -> str:
        return hub.markdown(number)

    @app.post("/records/{number}/evidence")
    def evidence(number: str, body: Evidence, user: User = author) -> dict:
        return hub.add_evidence(user.name, number, body.evidence)

    @app.post("/records/{number}/decision")
    def decide(number: str, body: Decision, user: User = approver) -> dict:
        return hub.decide(user.name, number, body.status, body.reason, body.replaced_by)

    return app


def app_from_environment() -> FastAPI:
    """ADR_HUB_USERS is JSON: {"<api key>": {"name": "ana", "role": "author"}}"""
    raw = json.loads(os.environ["ADR_HUB_USERS"])
    if not raw or any(len(key) < 16 for key in raw):
        raise ValueError("ADR_HUB_USERS needs at least one key, each with 16 characters or more")
    users = {key: User(u["name"], Role(u["role"])) for key, u in raw.items()}
    return create_app(AdrHub(Store(os.environ.get("ADR_HUB_DB", "adr_hub.db"))), users)
