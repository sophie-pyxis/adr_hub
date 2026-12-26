"""The web border: checks the input, finds the person and calls one use case.

What it does: turns HTTP requests into calls of service.py, and serves the page in web/.
Who calls it: the browser, curl or another program; __main__.py starts it.
What it returns: JSON or Markdown; 401, 403, 404, 409, 411, 413, 422 or 503 with a sentence.

    request -> size limit -> key -> role -> pydantic -> AdrHub -> JSON
                413          401    403      422          409, 404, 503
"""

# The types of functions that are passed around.
from collections.abc import Awaitable, Callable

# Paths work the same on all systems.
from pathlib import Path

# Annotated joins a type with its limits.
from typing import Annotated

# The framework: routes, parts of a request and errors.
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response

# The error that pydantic raises for a wrong body.
from fastapi.exceptions import RequestValidationError

# Answers with a type of their own.
from fastapi.responses import JSONResponse, PlainTextResponse

# Reads the key from a header.
from fastapi.security import APIKeyHeader

# Serves the page from a folder.
from fastapi.staticfiles import StaticFiles

# Limits and checks on the body.
from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field

# The owner of a key.
from .access import Person

# Roles and states come from the domain.
from .domain import Kind, Record, Role, RuleBroken, Status

# The use cases.
from .service import AdrHub, NotFound

# The type of the answer of /graph.
from .sky import Sky

# The database was locked for too long.
from .store import Busy

# Checks for text that comes from people.
from .text import clean, one_line

# The page travels inside the package.
WEB = Path(__file__).with_name("web")
# A long record has about 20 KB; one megabyte stops only accidents and attacks.
MAX_BODY = 1_000_000

# A title is one readable line.
Title = Annotated[str, Field(max_length=200), AfterValidator(one_line), Field(min_length=5)]
# The text of a section: about ten pages at most.
Text = Annotated[str, Field(max_length=20_000), AfterValidator(clean)]
# A section name becomes a heading, so it is a plain word.
Section = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_ ]{0,39}$")]
# The number of a record, before anybody looks for it.
Number = Annotated[str, Field(pattern=r"^[A-Z0-9-]{1,32}$")]
# The name of a release, for example "app 1.5.0".
Release = Annotated[str, Field(max_length=80), AfterValidator(one_line), Field(min_length=1)]

# These headers protect the page, because it holds the key of the person.
HEADERS = {
    # Only files from this server run, so injected code would not start.
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
    # The browser must not guess another file type.
    "X-Content-Type-Options": "nosniff",
    # The address of this page is not sent to other sites.
    "Referrer-Policy": "no-referrer",
}


# All bodies refuse unknown names, so a typing mistake is not lost in silence.
class Body(BaseModel):
    """Common settings of every request body."""

    # An unknown field gives 422 instead of a silent default.
    model_config = ConfigDict(extra="forbid")


# What a person sends to propose.
class Proposal(Body):
    """A new record."""

    # A decision is the common case.
    kind: Kind = Kind.ADR
    # Strict, or `true` would count as level 1.
    level: Annotated[int, Field(strict=True)] | None = None
    # One line, because it becomes a heading.
    title: Title
    # Twenty sections are plenty for one decision.
    sections: Annotated[dict[Section, Text], Field(max_length=20)]


# The number of an evidence record.
class Evidence(Body):
    """A link from evidence to a record."""

    # It must exist already.
    evidence: Number


# The number of the other record.
class Relation(Body):
    """A soft link between two records."""

    # It must exist already.
    to: Number


# What the second person sends.
class Decision(Body):
    """A change of status."""

    # Accepted, rejected or superseded.
    status: Status
    # For the reader of next year.
    reason: Annotated[str, Field(max_length=2000), AfterValidator(clean)]
    # Only for superseded.
    replaced_by: Number | None = None
    # Only for accepted; a zone is required.
    effective_from: AwareDatetime | None = None


# What the pipeline sends after a deployment.
class Deployment(Body):
    """A release that reached production."""

    # The name that people use in a ticket.
    name: Release
    # The real moment, with its zone.
    deployed_at: AwareDatetime


# A factory, so each test has its own hub and its own people.
def create_app(hub: AdrHub, find: Callable[[str], Person | None]) -> FastAPI:
    """Build the application; `find` returns the owner of an access key."""
    # The interactive docs page of FastAPI loads code from another site, so it is off; /openapi.json stays.
    app = FastAPI(title="ADR Hub", version="3.0.0", docs_url=None, redoc_url=None)
    # auto_error=False lets us answer 401 with our own sentence.
    header = APIKeyHeader(name="x-api-key", auto_error=False)

    # The person comes from the key and never from the body.
    def current(key: Annotated[str | None, Depends(header)]) -> Person:
        """Return the owner of the key, or answer 401."""
        # A missing key is the same as a wrong one.
        person = find(key or "")
        # Nobody has this key.
        if person is None:
            # The sentence says which header is needed, not why the key is wrong.
            raise HTTPException(401, "a valid x-api-key is required")
        # The routes receive the person.
        return person

    # One check for the three roles.
    def at_least(role: Role) -> Callable[[Person], Person]:
        """Return a check that lets this role and the higher ones pass."""
        # The order of the enum is the order of power.
        order = list(Role)

        # FastAPI calls this function before the route.
        def check(person: Annotated[Person, Depends(current)]) -> Person:
            """Answer 403 when the role is too low."""
            # Compare positions, not words.
            if order.index(person.role) < order.index(role):
                # The person learns which role to ask for.
                raise HTTPException(403, f"this action needs the role '{role}'")
            # The route needs the name.
            return person

        # The route stores this function.
        return check

    # Three ready checks that the routes below use as types.
    reader = Depends(at_least(Role.READER))
    # Authors and approvers may write.
    author = Depends(at_least(Role.AUTHOR))
    # Only approvers may decide.
    approver = Depends(at_least(Role.APPROVER))

    # Runs around every request, before the body is read.
    @app.middleware("http")
    async def border(request: Request, forward: Callable[[Request], Awaitable[Response]]) -> Response:
        """Refuse a body that is too large, and add the protection headers."""
        # The declared size; the server cuts a body that is longer than declared.
        size = request.headers.get("content-length", "")
        # Only writes have a body.
        if request.method == "POST" and not size.isdecimal():
            # Without a size the only way to know is to read it all.
            answer: Response = JSONResponse({"detail": "the header content-length is required"}, 411)
        # Refused before it uses memory.
        elif size.isdecimal() and int(size) > MAX_BODY:
            # The limit is in the sentence.
            answer = JSONResponse({"detail": f"the body is over {MAX_BODY} bytes"}, 413)
        # A normal request goes on.
        else:
            # Key, role, checks and route.
            answer = await forward(request)
        # The headers go on errors too.
        answer.headers.update(HEADERS)
        # Back to the client.
        return answer

    # A rule said no: the request was understood, but it conflicts with the state.
    @app.exception_handler(RuleBroken)
    def rule_broken(_: Request, error: RuleBroken) -> JSONResponse:
        """Answer 409 with the sentence of the rule."""
        # The domain wrote the sentence for a person.
        return JSONResponse({"detail": str(error)}, 409)

    # The name does not exist.
    @app.exception_handler(NotFound)
    def not_found(_: Request, error: NotFound) -> JSONResponse:
        """Answer 404 with the name that was not found."""
        # The name was checked by a pattern before.
        return JSONResponse({"detail": f"{error} not found"}, 404)

    # Another writer was too slow.
    @app.exception_handler(Busy)
    def busy(_: Request, error: Busy) -> JSONResponse:
        """Answer 503, which tells the client that a retry is safe."""
        # One second is much longer than a normal write.
        return JSONResponse({"detail": str(error)}, 503, {"Retry-After": "1"})

    # The default answer repeats the input, which fails for broken letters and wastes megabytes.
    @app.exception_handler(RequestValidationError)
    def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        """Answer 422 with the place and the reason of each fault."""
        # Place and message are enough to correct the request.
        faults = [{"loc": [str(step) for step in fault["loc"]], "msg": fault["msg"]} for fault in error.errors()]
        # backslashreplace shows a half letter as plain signs, so the answer can always be sent.
        safe = [
            # Place and message of one fault, in safe letters.
            {"loc": [s.encode("ascii", "backslashreplace").decode() for s in f["loc"]], "msg": f["msg"]}
            # All faults at once save the person several attempts.
            for f in faults
        ]
        # The usual code for a wrong body.
        return JSONResponse({"detail": safe}, 422)

    # For a monitor; it needs no key and shows no data.
    @app.get("/health")
    def health() -> dict[str, str]:
        """Say whether the database answers."""
        # A read without a lock, so a monitor cannot slow down the writers.
        hub.releases()
        # Any error above becomes a 500 or a 503.
        return {"status": "ok"}

    # The header makes a retry safe.
    @app.post("/records", status_code=201)
    def propose(
        # The checked proposal.
        body: Proposal,
        # At least an author.
        person: Annotated[Person, author],
        # Optional, chosen by the client and equal in every attempt.
        idempotency_key: Annotated[str | None, Header(pattern=r"^[A-Za-z0-9-]{8,64}$")] = None,
    ) -> Record:
        """Propose a record."""
        # The name comes from the key.
        return hub.propose(person.name, body.kind, body.title, dict(body.sections), body.level, idempotency_key)

    # Reading needs a key too, because decisions can be internal.
    @app.get("/records", dependencies=[reader])
    def search(
        # Words, with or without accents.
        text: Annotated[str, Query(max_length=200)] = "",
        # An optional filter.
        status: Status | None = None,
        # A full list could be very long.
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
    ) -> list[dict[str, object]]:
        """Search records by words."""
        # The query language is made safe in text.py.
        return hub.search(text, status, limit)

    # One full record.
    @app.get("/records/{number}", dependencies=[reader])
    def read(number: Number) -> Record:
        """Read a record with its links and history."""
        # 404 when it is missing.
        return hub.read(number)

    # The same record as a document.
    @app.get("/records/{number}/markdown", dependencies=[reader])
    def markdown(number: Number) -> PlainTextResponse:
        """Export a record as Markdown."""
        # The type is exact, so a browser shows text and never HTML.
        return PlainTextResponse(hub.markdown(number), media_type="text/markdown")

    # Evidence is a link, not a file.
    @app.post("/records/{number}/evidence")
    def evidence(number: Number, body: Evidence, person: Annotated[Person, author]) -> Record:
        """Link evidence to a record."""
        # The same link twice is accepted and counted once.
        return hub.add_evidence(person.name, number, body.evidence)

    # A line without effect on the rules.
    @app.post("/records/{number}/relations")
    def relate(number: Number, body: Relation, person: Annotated[Person, author]) -> Record:
        """Relate two records."""
        # The same line twice is accepted and counted once.
        return hub.relate(person.name, number, body.to)

    # The only route that changes a status.
    @app.post("/records/{number}/decision")
    def decide(number: Number, body: Decision, person: Annotated[Person, approver]) -> Record:
        """Accept, reject or supersede a record."""
        # The service checks that this is the second person.
        return hub.decide(person.name, number, body.status, body.reason, body.replaced_by, body.effective_from)

    # The question of the project.
    @app.get("/in-force", dependencies=[reader])
    def in_force(
        # A moment with its zone.
        at: AwareDatetime | None = None,
        # Or the name of a release.
        release: Annotated[str | None, Query(max_length=80)] = None,
        # What the hub knew by then.
        known_at: AwareDatetime | None = None,
    ) -> dict[str, object]:
        """Return the decisions that counted at a moment or for a release."""
        # Without parameters the answer is about now.
        return hub.in_force(at, release, known_at)

    # The selector of the page.
    @app.get("/releases", dependencies=[reader])
    def releases() -> list[dict[str, object]]:
        """List the releases."""
        # Oldest first, as in the selector of the page.
        return hub.releases()

    # A pipeline can call this with the key of an author.
    @app.post("/releases", status_code=201)
    def add_release(body: Deployment, person: Annotated[Person, author]) -> list[dict[str, object]]:
        """Record a deployment."""
        # A release cannot be changed later.
        return hub.add_release(person.name, body.name, body.deployed_at)

    # The page paints this answer.
    @app.get("/graph", dependencies=[reader])
    def graph() -> Sky:
        """Return the stars and lines of the drawing."""
        # Positions are calculated on the server, in Python.
        return hub.graph()

    # The page itself has no data, so it needs no key; it comes last, or it would hide the routes above.
    app.mount("/", StaticFiles(directory=WEB, html=True))
    # Ready for the server or for a test.
    return app
