"""The login of a company: a gateway in front lets the person in, and hands us a token that the company signed."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property

import jwt

# Only signatures with a public key: a shared secret would let every holder write tokens.
SIGNATURES = ["RS256", "RS384", "RS512", "PS256", "ES256", "ES384", "EdDSA"]


@dataclass(frozen=True)
class CompanyLogin:
    """Who may sign, for whom the token is, where the public keys are, and which field names the person."""

    issuer: str
    audience: str
    keys: str
    header: str = "authorization"
    claim: str = "email"

    @cached_property
    def _keys(self) -> jwt.PyJWKClient:
        return jwt.PyJWKClient(self.keys, timeout=5)

    def person(self, headers: Mapping[str, str]) -> str | None:
        """The person of a valid token. A name in a header without a signature proves nothing and is not read."""
        given = headers.get(self.header, "").strip()
        token = given[7:].strip() if given[:7].lower() == "bearer " else given
        if not token:
            return None
        try:
            body = jwt.decode(
                token,
                self._keys.get_signing_key_from_jwt(token).key,
                algorithms=SIGNATURES,
                audience=self.audience,
                issuer=self.issuer,
                leeway=30,
                options={"require": ["exp", "iss", "aud"]},
            )
        except jwt.PyJWTError:
            return None
        if self.claim == "email" and body.get("email_verified") is False:
            return None
        name = body.get(self.claim)
        return name.strip().lower() if isinstance(name, str) and name.strip() else None


def from_settings(settings: Mapping[str, str] = os.environ) -> CompanyLogin | None:
    """Nothing when the company login is not in use; an error when it is only half described."""
    words = {name: settings.get(f"ADR_HUB_LOGIN_{name.upper()}", "").strip() for name in ("issuer", "audience", "keys")}
    if not any(words.values()):
        return None
    if missing := [f"ADR_HUB_LOGIN_{name.upper()}" for name, value in words.items() if not value]:
        raise ValueError(f"the company login also needs {', '.join(missing)}")
    if not words["keys"].startswith("https://"):
        raise ValueError("ADR_HUB_LOGIN_KEYS must be an https address")
    header = settings.get("ADR_HUB_LOGIN_HEADER", "").strip().lower() or "authorization"
    return CompanyLogin(**words, header=header, claim=settings.get("ADR_HUB_LOGIN_CLAIM", "").strip() or "email")
