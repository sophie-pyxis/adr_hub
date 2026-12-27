"""Read an ADR in any common format, and write its identifier without touching anything else."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .identity import without_marker

SECTIONS = {
    "context": ("context", "contexto", "contexte", "kontext", "problem"),
    "decision": ("decision", "decisao", "décision", "entscheidung", "decision outcome"),
    "consequences": ("consequences", "consequencias", "consecuencias", "conséquences", "folgen"),
    "options": ("options refused", "considered options", "options", "alternatives", "opcoes recusadas", "opciones"),
}
STATUSES = {
    "accepted": ("accepted", "aceita", "aceito", "aceptada", "approved", "aprovada", "aprovado"),
    "proposed": ("proposed", "proposta", "draft", "rascunho", "propuesta"),
    "rejected": ("rejected", "rejeitada", "recusada", "rechazada"),
    "superseded": ("superseded", "substituida", "replaced", "reemplazada"),
    "deprecated": ("deprecated", "obsoleta", "descontinuada"),
}
_STATUS = re.compile(r"^\s*(?:[-*]\s+)?\*{0,2}(?:Status|Estado|Situação)\s*:?\*{0,2}\s*:?\s*(.+?)\s*$", re.I | re.M)
_TITLE = re.compile(r"^#\s+(.+?)\s*$", re.M)
_NUMBER = re.compile(r"^(?:ADR[-_ ]?)?(\d{1,5})\s*[:.\-–—]\s*(.+)$", re.I)
_MARKER = re.compile(r"^<!-- adr-hub ([^\n]*?) ?-->\r?$", re.M)
_FRONT = re.compile(r"\A---\r?\n(.*?\r?\n)---[ \t]*(?:\r?\n|\Z)", re.S)
_FRONT_MARKER = re.compile(r'^adr_hub:[ \t]*"([^"\r\n]*)"\r?$', re.M)
_FOLD = str.maketrans("ãâáàçéêíóôõúü", "aaaaceeiooouu")


@dataclass(frozen=True)
class Marker:
    """The confirmed facts that travel inside the file."""

    id: str
    scope: str | None = None
    disciplines: tuple[str, ...] = ()
    child_of: str | None = None
    supersedes: tuple[str, ...] = ()

    def fields(self) -> str:
        parts = [f"id={self.id}"]
        if self.scope:
            parts.append(f"scope={self.scope}")
        if self.disciplines:
            parts.append("disciplines=" + ",".join(self.disciplines))
        if self.child_of:
            parts.append(f"child_of={self.child_of}")
        if self.supersedes:
            parts.append("supersedes=" + ",".join(self.supersedes))
        return " ".join(parts)

    @classmethod
    def read(cls, fields: str) -> Marker | None:
        found = dict(part.split("=", 1) for part in fields.split() if "=" in part)
        if not re.fullmatch(r"D-[0-9a-f]{12,64}", found.get("id", "")):
            return None

        def many(name: str) -> tuple[str, ...]:
            return tuple(x for x in found.get(name, "").split(",") if x)

        return cls(found["id"], found.get("scope"), many("disciplines"), found.get("child_of"), many("supersedes"))


@dataclass(frozen=True)
class AdrFile:
    """What a file says about itself."""

    title: str
    number: str | None
    status: str | None
    status_line: str
    sections: dict[str, str] = field(default_factory=dict)
    marker: Marker | None = None


def fold(text: str) -> str:
    return text.strip().lower().translate(_FOLD)


def _status(line: str) -> str | None:
    words = fold(line)
    # The first status word wins: "accepted, supersedes 0002" is accepted.
    hits = [(words.find(form), name) for name, forms in STATUSES.items() for form in forms if form in words]
    return min(hits)[1] if hits else None


def _front(text: str) -> dict[str, str]:
    block = _FRONT.match(text)
    pairs = re.findall(r"^([A-Za-z_-]+):[ \t]*(.*?)[ \t]*\r?$", block.group(1), re.M) if block else []
    return {key.lower(): value.strip("\"'") for key, value in pairs}


def parse(text: str) -> AdrFile:
    text = text.removeprefix("\ufeff")
    front = _front(text)
    inside, outside = _FRONT_MARKER.search(text), _MARKER.search(text)
    found = inside or outside
    marker = Marker.read(found.group(1)) if found else None
    body = without_marker(text.replace("\r\n", "\n"))
    if front:
        body = body[body.index("\n---", 3) + 4 :]
    # Code is an example of text, not text of the decision.
    prose = re.sub(r"^(```|~~~).*?^\1[ \t]*$", "", body, flags=re.S | re.M)
    heading = _TITLE.search(prose)
    title = heading.group(1) if heading else front.get("title", "")
    numbered = _NUMBER.match(title)
    number = numbered.group(1) if numbered else None
    if numbered:
        title = numbered.group(2)
    if number is None and (known := re.search(r"(\d{3,5})", front.get("id", ""))):
        number = known.group(1)
    sections: dict[str, str] = {}
    pieces = re.split(r"^#{2,3}[ \t]+(.+?)[ \t]*$", prose, flags=re.M)
    for name, content in zip(pieces[1::2], pieces[2::2], strict=True):
        plain = fold(name).rstrip(":")
        for key, forms in SECTIONS.items():
            if plain in [fold(form) for form in forms]:
                sections.setdefault(key, content.strip())
    line = front.get("status", "")
    if not line and (stated := _STATUS.search(prose.split("\n## ", 1)[0])):
        line = stated.group(1).split(" | ", 1)[0]
    if not line and (under := re.search(r"^##[ \t]+(?:Status|Estado)[ \t]*\n+(.+)$", prose, re.M | re.I)):
        line = under.group(1)
    return AdrFile(title.strip(), number, _status(line), line.strip(), sections, marker)


def stamp(text: str, marker: Marker) -> str:
    """Put the identifier in the file. Every other byte stays as it was."""
    ends = "\r\n" if "\r\n" in text else "\n"
    front = _FRONT.match(text)
    if front:
        line = f'adr_hub: "{marker.fields()}"'
        block = front.group()
        if _FRONT_MARKER.search(block):
            return (
                _FRONT_MARKER.sub(lambda _: line, block.replace("\r\n", "\n")).replace("\n", ends) + text[front.end() :]
            )
        cut = front.end(1)
        return text[:cut] + line + ends + text[cut:]
    line = f"<!-- adr-hub {marker.fields()} -->"
    if _MARKER.search(text):
        return re.sub(r"^<!-- adr-hub [^\r\n]*-->", lambda _: line, text, count=1, flags=re.M)
    heading = _TITLE.search(text)
    if not heading:
        return line + ends + text
    after = text.find("\n", heading.start())
    if after < 0:
        return text + ends + line
    return text[: after + 1] + line + ends + text[after + 1 :]
