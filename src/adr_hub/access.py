"""Access keys: made on this computer, shown once, stored only as hashes.

What it does: creates keys, keeps their fingerprints in a private file and finds the person behind a key.
Who calls it: __main__.py to create keys, and api.py on every request.
What it returns: the new key as text, or the `Person` that a key belongs to.

    create("bia", approver) -> key on the screen, once
                            -> SHA-256 of the key -> var/access.json (owner only, outside Git)
    find(key) -> SHA-256 -> compare with each stored hash -> Person or nothing
"""

# Lets a class name another one that is defined later.
from __future__ import annotations

# SHA-256 is enough here, because the key is random and long, unlike a password.
import hashlib

# Compares without telling how many letters were right.
import hmac

# The file is small and readable.
import json

# os.open creates a file that is private from its first moment.
import os

# Names have a fixed form.
import re

# The random generator for secrets, not for games.
import secrets

# A person is a small typed record.
from dataclasses import dataclass

# Paths work the same on all systems.
from pathlib import Path

# The three roles of the domain.
from .domain import Role

# Small letters only: "Ana" and "ana" could otherwise act as two people and approve each other.
NAME = re.compile(r"[a-z][a-z0-9._-]{0,39}")


# What the rest of the program knows about a caller.
@dataclass(frozen=True)
class Person:
    """The owner of a key."""

    # Written in the history as the actor.
    name: str
    # Decides what the person may do.
    role: Role


# The book is read again on every request, so a replaced key stops working at once.
class AccessBook:
    """The file that joins hashes of keys to people."""

    # Nothing is created before the first key.
    def __init__(self, path: Path) -> None:
        """Remember where the file is."""
        # Usually var/access.json, which Git ignores.
        self.path = path

    # A second key for one person replaces the first one.
    def create(self, name: str, role: Role) -> str:
        """Give a person a new key and return it; it cannot be read again later."""
        # The name goes into the history for ever, so it is checked first.
        if not NAME.fullmatch(name):
            # The message gives the form and an example.
            raise ValueError("a name has 1 to 40 small letters, digits, dots or dashes, for example 'bia'")
        # 32 random bytes are 256 bits, which nobody can guess.
        key = secrets.token_urlsafe(32)
        # Other people keep their keys.
        people = self._read() | {name: {"role": role, "sha256": _hash(key)}}
        # A new file is written beside the old one.
        draft = self.path.with_suffix(".new")
        # A draft left by a crash is removed, or O_EXCL would refuse to work.
        draft.unlink(missing_ok=True)
        # 0o600 means that only the owner reads it; Windows uses the rights of the folder instead.
        descriptor = os.open(draft, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        # The descriptor becomes a normal text file.
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            # Indented, because a person may want to look at it.
            json.dump(people, file, indent=2)
        # One step, so a reader never sees half a file.
        os.replace(draft, self.path)
        # The only moment in which the key exists outside the head of its owner.
        return key

    # Called with whatever arrived in the header.
    def find(self, key: str) -> Person | None:
        """Return the owner of a key, or nothing."""
        # The stored form of what arrived.
        given = _hash(key)
        # Nobody is found until a hash matches.
        found: Person | None = None
        # The loop has no early exit, so the time does not depend on the position.
        for name, entry in self._read().items():
            # compare_digest takes the same time for a near miss and for a far one.
            if hmac.compare_digest(entry["sha256"], given):
                # Keep the person and go on.
                found = Person(name, Role(entry["role"]))
        # Nothing means 401 in the API.
        return found

    # True after the first run.
    def exists(self) -> bool:
        """Say whether somebody already has a key."""
        # The file is created with the first key.
        return self.path.is_file()

    # The file is tiny, so reading it each time costs less than a stale copy.
    def _read(self) -> dict[str, dict[str, str]]:
        """Return name, role and hash of everybody."""
        # Before the first key there is no file.
        if not self.exists():
            # An empty book refuses everybody.
            return {}
        # The type is known, because only this class writes the file.
        people: dict[str, dict[str, str]] = json.loads(self.path.read_text(encoding="utf-8"))
        # Name first, as in the file.
        return people


# The same function for creating and for checking.
def _hash(key: str) -> str:
    """Return the SHA-256 of a key as text."""
    # errors="replace" keeps a strange header from raising an error.
    return hashlib.sha256(key.encode("utf-8", errors="replace")).hexdigest()
