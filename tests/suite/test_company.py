"""The three forms, the login of a company, and the files for its cloud."""

import subprocess
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import jwt
import pytest
import yaml
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from architecture_hub import deploy, paths
from architecture_hub.db import Actor
from architecture_hub.hub import Refused
from architecture_hub.keys import create
from architecture_hub.login import CompanyLogin, from_settings
from architecture_hub.serve import make_site
from architecture_hub.welcome import ArchitectureHub

from .test_mcp import call
from .test_welcome import fill

ANA, BOT = Actor("ana@example.org"), Actor("ana@example.org", "reader", "model-a", persona="data")
OURS, OTHER = ec.generate_private_key(ec.SECP256R1()), ec.generate_private_key(ec.SECP256R1())


class Keys:
    """The address with the public keys, without a network."""

    def get_signing_key_from_jwt(self, _: str) -> Any:
        return type("Key", (), {"key": OURS.public_key()})()


@pytest.fixture
def login() -> CompanyLogin:
    made = CompanyLogin("https://login.example.org", "adr-hub-prod", "https://login.example.org/keys")
    made.__dict__["_keys"] = Keys()
    return made


def token(key: Any = OURS, **changes: Any) -> dict[str, str]:
    body = {
        "iss": "https://login.example.org",
        "aud": "adr-hub-prod",
        "exp": datetime.now(UTC) + timedelta(minutes=5),
        "email": "Ana@example.org",
    } | changes
    text = jwt.encode({k: v for k, v in body.items() if v is not None}, key, algorithm="ES256")
    return {"authorization": f"Bearer {text}"}


# ---------------------------------------------------------------------- the three forms


def test_each_form_has_a_way_that_fits() -> None:
    assert {w.form for w in paths.WAYS} == set(paths.FORMS)
    usual = {"local": ("nothing", "me"), "cloud": ("nothing", "team"), "company": ("company", "web")}
    for form, (budget, serves) in usual.items():
        fits = [f.way for f in paths.options(budget, serves, form=form) if f.fits]
        assert fits and all(w.form == form for w in fits)


def test_local_asks_nothing_else(dsn: str) -> None:
    hub = ArchitectureHub(dsn)
    with pytest.raises(Refused, match="language"):
        hub.set_form(ANA, "local")
    hub.set_language(ANA, "en")
    assert hub.next_step(ANA.person) == "form"
    assert "already runs here" in call(hub, "arch_setup", {"step": "form"}, fill(form="local"), BOT)
    assert hub.next_step(ANA.person) is None
    assert (hub.profile(ANA.person) or {})["way"] == "local"


def test_a_company_is_asked_the_rest_with_its_own_defaults(dsn: str) -> None:
    hub = ArchitectureHub(dsn)
    hub.set_language(ANA, "pt-BR")
    call(hub, "arch_setup", {"step": "form"}, fill(form="company"), BOT)
    assert hub.next_step(ANA.person) == "situation"
    with pytest.raises(Refused, match="first say"):
        hub.ways(ANA.person)
    shown: list[Any] = []

    def person(params: Any) -> Any:
        shown.append(params.requested_schema["properties"])
        return fill(budget="company", serves="web", limits=["company-login", "only-azure"], environments="three")(
            params
        )

    out = call(hub, "arch_setup", {"step": "situation"}, person, BOT)
    assert shown[0]["environments"]["default"] == "three" and shown[0]["budget"]["default"] == "company"
    assert out.startswith("company fits") and "web-azure no" in out


# ---------------------------------------------------------------------- the login


def test_a_signed_token_names_the_person(login: CompanyLogin) -> None:
    assert login.person(token()) == "ana@example.org"


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"authorization": "Bearer nonsense"},
        {"x-forwarded-email": "ana@example.org"},
        token(OTHER),
        token(aud="another-app"),
        token(iss="https://elsewhere.example.org"),
        token(exp=datetime.now(UTC) - timedelta(hours=1)),
        token(exp=None),
        token(email=None),
        token(email_verified=False),
        {"authorization": "Bearer " + jwt.encode({"email": "ana@example.org"}, "x" * 32, algorithm="HS256")},
        {"authorization": "Bearer " + jwt.encode({"email": "ana@example.org"}, "", algorithm="none")},
    ],
)
def test_everything_else_opens_nothing(login: CompanyLogin, headers: dict[str, str]) -> None:
    assert login.person(headers) is None


def test_the_screens_with_a_company_login(dsn: str, login: CompanyLogin) -> None:
    hub = ArchitectureHub(dsn)
    key = create(dsn, "bia screen", "bia", "person")
    client = TestClient(make_site(hub, ["testserver"], login), follow_redirects=False)
    assert client.get("/").status_code == 401
    # A key of the hub is no way around the company.
    assert client.post("/login", data={"key": key, "language": "en"}).status_code == 401
    assert client.get("/", headers=token()).headers["location"] == "/login"
    assert "password" not in client.get("/login", headers=token()).text
    away = token() | {"sec-fetch-site": "cross-site"}
    assert client.post("/login", data={"language": "pt-BR"}, headers=away).status_code == 403
    assert client.post("/login", data={"language": "pt-BR"}, headers=token()).status_code == 303
    assert "Nossas decisões ainda valem?" in client.get("/", headers=token()).text
    assert client.get("/").status_code == 401


def test_half_a_login_does_not_start() -> None:
    assert from_settings({}) is None
    with pytest.raises(ValueError, match="AUDIENCE, ADR_HUB_LOGIN_KEYS"):
        from_settings({"ADR_HUB_LOGIN_ISSUER": "https://a.example.org"})
    whole = {"ADR_HUB_LOGIN_ISSUER": "a", "ADR_HUB_LOGIN_AUDIENCE": "b", "ADR_HUB_LOGIN_KEYS": "http://a.example.org"}
    with pytest.raises(ValueError, match="https"):
        from_settings(whole)


# ---------------------------------------------------------------------- the files


def test_the_files_of_a_company_are_closed(tmp_path: Path) -> None:
    files = deploy.plan(paths.way("company"), "three", "en")
    assert {"kubernetes-dev.yaml", "kubernetes-uat.yaml", "kubernetes-prod.yaml", "company.sh", "SECURITY.md"} <= set(
        files
    )
    parts = {p["kind"]: p for p in yaml.safe_load_all(files["kubernetes-prod.yaml"])}
    pod = parts["Deployment"]["spec"]["template"]["spec"]
    box = pod["containers"][0]
    assert parts["Namespace"]["metadata"]["labels"]["pod-security.kubernetes.io/enforce"] == "restricted"
    assert pod["securityContext"]["runAsNonRoot"] and not pod["automountServiceAccountToken"]
    assert box["securityContext"] == {
        "allowPrivilegeEscalation": False,
        "readOnlyRootFilesystem": True,
        "capabilities": {"drop": ["ALL"]},
    }
    assert box["env"][0]["valueFrom"]["secretKeyRef"]["name"] == "adr-hub-database"
    assert parts["NetworkPolicy"]["spec"]["policyTypes"] == ["Ingress", "Egress"]
    assert "Ingress" not in parts and parts["Service"]["spec"].get("type", "ClusterIP") == "ClusterIP"
    # The names of the settings are those that the program reads.
    assert from_settings(parts["ConfigMap"]["data"])


KUBECTL = """#!/bin/sh
echo "$@" >> "$CALLS"
case "$*" in *jsonpath*) printf %s "$RUNS" ;; *apply*) cat > "$APPLIED" ;; esac
"""


def test_an_image_never_jumps_an_environment(tmp_path: Path, shell: Callable[..., Any]) -> None:
    for name, text in deploy.plan(paths.way("company"), "three", "en").items():
        (tmp_path / name).write_text(text, encoding="utf-8", newline="\n")
    good, other = "r.example.com/hub@sha256:" + "a" * 64, "r.example.com/hub@sha256:" + "b" * 64
    assert shell("dev", "r.example.com/hub:latest").returncode == 2
    assert b"example addresses" in shell("dev", good).stderr
    for file in tmp_path.glob("kubernetes-*.yaml"):
        file.write_text(file.read_text(encoding="utf-8").replace("example.org", "corp.test"), encoding="utf-8")
    assert shell("dev", good).returncode == 0
    assert good in (tmp_path / "applied").read_text(encoding="utf-8")
    assert shell("uat", good, runs=other).returncode == 3
    assert shell("uat", good, runs=good).returncode == 0
    assert shell("prod", good, runs=good, without="CONTEXT_UAT").returncode != 0


@pytest.fixture
def shell(tmp_path: Path) -> Callable[..., Any]:
    import os
    import shutil

    sh = shutil.which("sh")
    if not sh or os.name == "nt":
        pytest.skip("the script is for a shell of Unix")
    tools = tmp_path / "bin"
    tools.mkdir()
    (tools / "kubectl").write_text(KUBECTL, encoding="utf-8")
    (tools / "kubectl").chmod(0o755)

    def run(*words: str, runs: str = "", without: str = "") -> Any:
        env = {
            "PATH": f"{tools}:/usr/bin:/bin",
            "CALLS": str(tmp_path / "calls"),
            "APPLIED": str(tmp_path / "applied"),
            "RUNS": runs,
            "CONTEXT_DEV": "d",
            "CONTEXT_UAT": "u",
            "CONTEXT_PROD": "p",
        }
        env.pop(without, None)
        return subprocess.run([sh, str(tmp_path / "company.sh"), *words], env=env, capture_output=True, check=False)

    return run
