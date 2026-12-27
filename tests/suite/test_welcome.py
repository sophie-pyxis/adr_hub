"""The first visit, two languages, the ways to run the hub, and the shared address."""

import json
import re
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx2
import pytest
import yaml
from fastapi.testclient import TestClient
from mcp_types import ElicitResult

from architecture_hub import deploy, paths, texts
from architecture_hub.db import Actor, transaction
from architecture_hub.hub import Refused
from architecture_hub.keys import create
from architecture_hub.serve import make_site
from architecture_hub.welcome import ArchitectureHub

from .conftest import Work, adr
from .test_mcp import call, question

ANA, BOT = Actor("ana"), Actor("ana", "reader", "model-a", persona="data")
A = "docs/adr/0001-a.md"
SOURCE = Path(texts.__file__).parent


@pytest.fixture
def hub(dsn: str, work: Callable[[str], Work]) -> ArchitectureHub:
    one = work("loja")
    one.commit({A: adr("0001", "Uma tabela")})
    hub = ArchitectureHub(dsn)
    hub.connect(one.path, ANA)
    return hub


def fill(**content: Any) -> Callable[[Any], ElicitResult]:
    return lambda _: ElicitResult(action="accept", content=content)


# ---------------------------------------------------------------------- language


def test_a_new_person_is_asked_for_the_language_first(hub: ArchitectureHub) -> None:
    out = call(hub, "arch_pulse", {}, actor=BOT)
    assert "arch_setup(step=language)" in out and "adopt" not in out
    shown: list[Any] = []

    def person(params: Any) -> ElicitResult:
        shown.append(params)
        return ElicitResult(action="accept", content={"language": "pt-BR"})

    assert "lang=pt-BR" in call(hub, "arch_setup", {"step": "language"}, person, BOT)
    assert "Em que língua" in shown[0].message
    assert "lang=pt-BR" in call(hub, "arch_pulse", {}, actor=BOT)


def test_the_llm_reads_dense_english_and_the_person_full_portuguese(hub: ArchitectureHub) -> None:
    hub.set_language(ANA, "pt-BR")
    seen: list[Any] = []

    def person(params: Any) -> ElicitResult:
        seen.append(params)
        return ElicitResult(action="accept", content={"answer": "Sim"})

    key = question(hub, "adopt")
    dense = call(hub, "arch_pulse", {}, actor=BOT)
    assert f"?{key} adopt loja; 1 accepted [yes|no]" in dense
    assert "confirmed" in call(hub, "arch_decide", {"questions": [key]}, person, BOT)
    assert seen[0].message == "loja diz que tem 1 aceitas. Estes gêmeos estão certos?"
    assert seen[0].requested_schema["properties"]["answer"]["oneOf"][0] == {"const": "yes", "title": "Sim"}


def test_another_language_shows_the_translation_and_keeps_the_original(hub: ArchitectureHub) -> None:
    hub.set_language(ANA, "ja")
    seen: list[str] = []

    def person(params: Any) -> ElicitResult:
        seen.append(params.message)
        return ElicitResult(action="decline")

    call(
        hub, "arch_decide", {"questions": [question(hub, "adopt")], "translated": "この双子は正しいですか"}, person, BOT
    )
    assert seen[0].startswith("この双子は正しいですか") and "Are these twins right?" in seen[0]


@pytest.mark.parametrize(
    ("given", "tag"), [("Português (Brasil)", "pt-BR"), ("PT-br", "pt-BR"), ("fr-ca", "fr-CA"), ("english", "en")]
)
def test_a_language_by_name_or_tag(given: str, tag: str) -> None:
    assert texts.valid(given) == tag


@pytest.mark.parametrize("given", ["", "<script>", "a language that does not exist", "x"])
def test_a_wrong_language_is_refused(given: str) -> None:
    with pytest.raises(ValueError, match="name a language"):
        texts.valid(given)


def test_every_question_exists_in_both_languages_with_the_same_facts() -> None:
    assert texts.QUESTIONS.keys() == texts.PORTUGUESE.keys()
    for kind, sentence in texts.QUESTIONS.items():
        assert set(re.findall(r"{(\w+)}", sentence)) == set(re.findall(r"{(\w+)}", texts.PORTUGUESE[kind])), kind


def test_no_sentence_of_the_screens_misses_its_translation() -> None:
    known = json.loads((SOURCE / "screens.pt-BR.json").read_text(encoding="utf-8"))
    code = (SOURCE / "web.py").read_text(encoding="utf-8") + (SOURCE / "views.py").read_text(encoding="utf-8")
    used = set(re.findall(r'(?<![\w.])(?:t|say)\(\s*"((?:[^"\\]|\\.)+)"', code)) | set(
        re.findall(r"(?<![\w.])(?:t|say)\(\s*'([^'{]+)'", code)
    )
    used |= {
        name for call in re.findall(r"heads\(([^)]*)\)", code) for name in re.findall(r"[\"']([^\"']+)[\"']", call)
    }
    assert len(used) > 60
    assert sorted(used - known.keys()) == []
    for english, portuguese in known.items():
        assert set(re.findall(r"{(\w+)}", english)) == set(re.findall(r"{(\w+)}", portuguese)), english


def test_the_screens_speak_the_language_of_the_person(hub: ArchitectureHub) -> None:
    client = TestClient(make_site(hub, ["testserver"]))
    key = create(hub.dsn, "ana screen", "ana", "person")
    assert "Quem é você?" in client.get("/login", headers={"accept-language": "pt-PT,pt;q=0.9"}).text
    client.post("/login", data={"key": key, "language": "pt-BR"})
    text = client.get("/").text
    assert "Nossas decisões ainda valem?" in text and 'lang="pt-BR"' in text and "Como ler" in text
    assert "loja diz que tem 1 aceitas" in client.get("/pulse").text
    client.post("/login", data={"key": key, "language": "en"})
    assert "Do our decisions still hold?" in client.get("/").text


# ---------------------------------------------------------------------- the ways


def test_the_person_describes_the_situation_and_chooses(hub: ArchitectureHub) -> None:
    hub.set_language(ANA, "pt-BR")
    situation = fill(budget="nothing", serves="web", limits=["data-in-brazil"], environments="three")
    out = call(hub, "arch_setup", {"step": "situation", "seen": "terraform with google provider"}, situation, BOT)
    assert "web-google fits" in out and "web-aws no: costs more than you said" in out
    shown: list[str] = []

    def person(params: Any) -> ElicitResult:
        shown.append(params.message)
        return ElicitResult(action="accept", content={"way": "web-google"})

    assert "nothing was created" in call(hub, "arch_setup", {"step": "way"}, person, BOT)
    assert "Banco gratuito e Google Cloud Run" in shown[0] and "não serve: custa mais do que você disse" in shown[0]
    row = hub.profile("ana")
    assert row and row["way"] == "web-google" and row["situation"]["today"] == "terraform with google provider"
    assert hub.next_step("ana") is None


def test_an_agent_alone_cannot_choose(hub: ArchitectureHub) -> None:
    assert "cannot ask the person" in call(hub, "arch_setup", {"step": "language"}, actor=BOT)
    assert hub.profile("ana") is None


CASES = [
    ("nothing", "me", [], ["local", "shared-database", "web-google"]),
    ("nothing", "team", ["no-new-vendor"], []),
    ("nothing", "me", ["stay-on-my-computer"], ["local"]),
    ("small", "team", ["own-servers-only", "data-in-brazil"], ["own-server"]),
    ("company", "web", ["only-aws"], ["own-server", "web-aws", "company"]),
    ("company", "web", ["only-azure", "always-on"], ["own-server", "web-azure", "company"]),
    ("nothing", "web", ["always-on"], []),
    ("company", "web", ["company-login"], ["company"]),
]


@pytest.mark.parametrize(("budget", "serves", "limits", "expected"), CASES)
def test_which_ways_fit(budget: str, serves: str, limits: list[str], expected: list[str]) -> None:
    found = paths.options(budget, serves, limits)
    assert [f.way.id for f in found if f.fits] == expected
    # Nothing is hidden: what does not fit says why, in both languages.
    assert len(found) == len(paths.WAYS)
    assert all(f.fits or all(len(r) == 2 and all(r) for r in f.reasons) for f in found)


def test_prices_have_an_official_source() -> None:
    for way in paths.WAYS:
        for url in way.sources:
            assert re.match(
                r"https://(neon\.com|(docs\.)?cloud\.google\.com|kubernetes\.io|oauth2-proxy\.github\.io|learn\.microsoft\.com|docs\.aws\.amazon\.com)/",
                url,
            )
        assert way.vendors == () or way.sources, way.id


# ---------------------------------------------------------------------- files and environments


@pytest.mark.parametrize("name", [w.id for w in paths.WAYS])
@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_the_files_of_every_way(name: str, language: str, tmp_path: Path) -> None:
    files = deploy.plan(paths.way(name), "three", language)
    assert files["README.md"].startswith("# Hub de arquitetura" if language == "pt-BR" else "# Architecture hub")
    for file, text in files.items():
        assert not re.search(r"postgres(ql)?://\S+:\S+@|password=[^$ ]", text), file
        if file.endswith(".sh"):
            (tmp_path / file).write_text(text, encoding="utf-8")
            subprocess.run(["sh", "-n", str(tmp_path / file)], check=True)
        if file == "compose.yaml":
            body = yaml.safe_load(text)
            assert {"db-dev", "hub-uat", "hub-prod", "caddy"} <= body["services"].keys()


def test_an_environment_names_a_variable_and_never_holds_the_address(monkeypatch: pytest.MonkeyPatch) -> None:
    assert deploy.address(None) is None
    deploy.SETTINGS.write_text(deploy.environments_toml(["dev", "prod"]), encoding="utf-8")
    with pytest.raises(ValueError, match="ADR_HUB_DEV_DSN is empty"):
        deploy.address("dev")
    monkeypatch.setenv("ADR_HUB_DEV_DSN", "postgresql://u@db.example.org/x?sslmode=require")
    with pytest.raises(ValueError, match="verify-full"):
        deploy.address("dev")
    monkeypatch.setenv("ADR_HUB_DEV_DSN", "postgresql://u@db.example.org/x?sslmode=verify-full")
    assert "sslrootcert=system" in str(deploy.address("dev"))
    with pytest.raises(ValueError, match="no environment 'uat'"):
        deploy.address("uat")


def test_a_hub_without_the_folder_answers_and_says_where_to_sync(
    hub: ArchitectureHub, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    with transaction(hub.dsn) as db:
        folder = str(hub.source(db, "loja")["path"])
    shutil.move(folder, tmp_path / "elsewhere")
    assert "Uma tabela" in call(hub, "arch_ask", {"question": "tabela"}, actor=BOT)
    with pytest.raises(Refused, match="not on this computer"):
        hub.sync("loja", ANA)
    assert "twins confirmed" in hub.confirm(ANA, question(hub, "adopt"), "yes", channel="test")
    # The same repository in another folder of another person: only their own map changes.
    hub.connect(tmp_path / "elsewhere", ANA, name="loja")
    assert hub.sync("loja", ANA).quiet


# ---------------------------------------------------------------------- one address for a team


def test_the_shared_address_knows_each_agent(hub: ArchitectureHub) -> None:
    hub.set_language(ANA, "en")
    ana = create(hub.dsn, "reader", "ana", "agent", "data")
    bia = create(hub.dsn, "guard", "bia", "agent", "security")
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "arch_pulse", "arguments": {}}}

    def ask(client: TestClient, key: str) -> httpx2.Response:
        headers = {"accept": "application/json, text/event-stream", "mcp-protocol-version": "2025-06-18"} | (
            {"authorization": f"Bearer {key}"} if key else {}
        )
        return client.post("/mcp/", json=body, headers=headers)

    with TestClient(make_site(hub, ["testserver"])) as client:
        assert client.get("/health").text == "ok"
        assert ask(client, "").status_code == 401
        assert ask(client, create(hub.dsn, "ana screen", "ana", "person")).status_code == 401
        first, second = ask(client, ana), ask(client, bia)
        assert "lang=en" in first.text, first.text
        assert "new person" in second.text
        assert client.get("/pulse", follow_redirects=False).headers["location"] == "/login"


def test_the_cookie_stays_on_https_when_the_address_is_public(hub: ArchitectureHub) -> None:
    client = TestClient(make_site(hub, ["hub.example.org"]), base_url="https://hub.example.org")
    answer = client.post(
        "/login", data={"key": create(hub.dsn, "ana screen", "ana", "person"), "language": "en"}, follow_redirects=False
    )
    cookie = answer.headers["set-cookie"].lower()
    assert "secure" in cookie and "httponly" in cookie and "samesite=strict" in cookie
    token = cookie.split("ah_session=")[1].split(";")[0]
    with transaction(hub.dsn) as db:
        assert token not in str(db.execute("SELECT * FROM session").fetchall()).lower()


def test_a_decision_opens_in_the_edition_of_the_reader(dsn: str, work: Callable[[str], Work]) -> None:
    one = work("two-tongues")
    one.commit({A: adr("0001", "One table"), "docs/pt-BR/adr/0001-a.md": adr("0001", "Uma tabela só")})
    hub = ArchitectureHub(dsn)
    hub.connect(one.path, ANA)
    client = TestClient(make_site(hub, ["testserver"]))
    key = create(hub.dsn, "ana screen", "ana", "person")
    with transaction(hub.dsn) as db:
        page = f"/decisions/{hub.decision(db, 'two-tongues:1')['id']}"
    for language, title in (("pt-BR", "Uma tabela só"), ("en", "One table"), ("de", "One table")):
        client.post("/login", data={"key": key, "language": language})
        assert f"<h1>{title}</h1>" in client.get(page).text
