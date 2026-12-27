"""One address for a team: MCP for LLMs and screens for people, behind HTTPS."""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator
from typing import Any

from starlette.applications import Starlette
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.routing import Mount, Route
from starlette.types import ASGIApp, Receive, Scope, Send

from .db import Actor, transaction
from .keys import find
from .login import CompanyLogin
from .personas import PERSONAS
from .server import CALLER, make_server
from .web import make_app
from .welcome import ArchitectureHub


class Door:
    """Opens for an agent key only, and hands the call to the server of its kind of architect."""

    def __init__(self, hub: ArchitectureHub, rooms: dict[str, ASGIApp]) -> None:
        self.hub, self.rooms = hub, rooms

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        headers = {k.lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        kind, _, key = headers.get(b"authorization", "").partition(" ")
        agent = find(self.hub.dsn, key.strip(), "agent") if kind.lower() == "bearer" and key else None
        if not agent:
            await JSONResponse({"error": "an agent key is required"}, 401, {"WWW-Authenticate": "Bearer"})(
                scope, receive, send
            )
            return
        token = CALLER.set(agent)
        try:
            await self.rooms[agent.persona or "solution"](scope, receive, send)
        finally:
            CALLER.reset(token)


def make_site(hub: ArchitectureHub, hosts: list[str], login: CompanyLogin | None = None) -> Starlette:
    """`hosts` are the public names of this address. A request for any other name is refused."""
    from mcp.server.transport_security import TransportSecuritySettings

    security = TransportSecuritySettings(
        allowed_hosts=[*hosts, *(f"{h}:*" for h in hosts)], allowed_origins=[f"https://{h}" for h in hosts]
    )
    rooms: dict[str, Any] = {}
    for persona in PERSONAS:
        nobody = Actor("nobody", "nobody", persona=persona)
        rooms[persona] = make_server(hub, nobody).streamable_http_app(
            streamable_http_path="/", stateless_http=True, json_response=True, transport_security=security
        )

    @contextlib.asynccontextmanager
    async def life(_: Starlette) -> AsyncIterator[None]:
        async with contextlib.AsyncExitStack() as stack:
            for room in rooms.values():
                await stack.enter_async_context(room.router.lifespan_context(room))
            yield

    def health(_: Any) -> PlainTextResponse:
        with transaction(hub.dsn) as db:
            db.execute("SELECT 1")
        return PlainTextResponse("ok")

    screens = make_app(hub, hosts=hosts, login=login, secure=not set(hosts) <= {"127.0.0.1", "localhost", "testserver"})
    return Starlette(
        routes=[Route("/health", health), Mount("/mcp", Door(hub, rooms)), Mount("/", screens)], lifespan=life
    )
