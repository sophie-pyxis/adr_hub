"""Code and infrastructure against decisions, with seeded breaks."""

import json
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from architecture_hub.checks import Difference, check, make_rule, readable
from architecture_hub.db import Actor, transaction
from architecture_hub.hub import Refused
from architecture_hub.report import patch
from architecture_hub.scans import ScanHub, pipeline
from architecture_hub.terraform import resources

from .conftest import Work, adr

ANA, BOT = Actor("ana"), Actor("ana", "reader", "model-a")
A = "docs/adr/0001-a.md"
SAYS = "Do No pickles."
BAD = "import json\n\nfrom pickle import load\n\ndata = load(open('x', 'rb'))\n"


@pytest.fixture
def shop(work: Callable[[str], Work]) -> Work:
    one = work("shop")
    one.commit(
        {
            A: adr("0001", "No pickles"),
            "src/bad.py": BAD,
            "src/good.py": "import json\n",
            "tests/a.py": "import pickle\n",
        }
    )
    return one


@pytest.fixture
def hub(dsn: str, shop: Work) -> ScanHub:
    hub = ScanHub(dsn)
    hub.connect(shop.path, ANA)
    return hub


def answer(hub: ScanHub, kind: str, text: str = "yes") -> str:
    with transaction(hub.dsn) as db:
        row = db.execute(
            "SELECT id FROM question WHERE kind = %s AND state = 'open' ORDER BY asked_at DESC", (kind,)
        ).fetchone()
    assert row, kind
    return hub.confirm(ANA, row["id"], text, channel="test")


def ruled(hub: ScanHub, body: dict[str, Any] | None = None) -> str:
    said = hub.propose_rule(
        BOT, "shop:1", SAYS, body or {"check": "forbid-import", "names": ["pickle"], "paths": ["src/**"]}
    )
    answer(hub, "rule")
    return said.split()[1].rstrip(";")


CASES = [
    (
        {"check": "forbid-import", "names": ["pickle"]},
        {"a.py": "import os, pickle.x\n", "b.py": "x = 'import pickle'\n", "c.py": "import pickled\n"},
        [("a.py", 1)],
    ),
    (
        {"check": "forbid-import", "names": ["left-pad"]},
        {"a.ts": 'import x from "left-pad/lib"\n', "b.ts": 'import x from "left-padder"\n'},
        [("a.ts", 1)],
    ),
    (
        {"check": "forbid-text", "pattern": r"read_csv\("},
        {"a.py": "a\nread_csv(x)\n", "b.py": "read_csvs\n"},
        [("a.py", 2)],
    ),
    (
        {"check": "require-text", "pattern": "^-- owner:", "paths": ["sql/*.sql"]},
        {"sql/a.sql": "-- owner: x\n", "sql/b.sql": "select 1\n", "b.sql": "\n"},
        [("sql/b.sql", 1)],
    ),
    (
        {"check": "forbid-dependency", "names": ["Left_Pad"]},
        {
            "package.json": '{\n"dependencies": {\n"left-pad": "1"}}',
            "requirements.txt": "left.pad==1 # x\nleft-padder\n",
            "pyproject.toml": '[project]\ndependencies = ["left-pad>=1"]\n',
        },
        [("package.json", 3), ("pyproject.toml", 2), ("requirements.txt", 1)],
    ),
]


@pytest.mark.parametrize(("body", "files", "expected"), CASES)
def test_each_check_finds_its_breaks_and_nothing_else(
    body: dict[str, Any], files: dict[str, str], expected: list[tuple[str, int]]
) -> None:
    found = check([make_rule("R", "D", "l", "s", body)], files)
    assert [(d.path, d.line) for d in found] == expected


@pytest.mark.parametrize(
    "body",
    [
        {"check": "forbid-text", "pattern": "("},
        {"check": "forbid-text", "pattern": "(a+)+$"},
        {"check": "x"},
        {"check": "forbid-import"},
        {"check": "resource", "fields": ["x"]},
        {"check": "forbid-text", "pattern": "a", "run": "rm"},
    ],
)
def test_a_bad_rule_is_refused(body: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="."):
        make_rule("R", "D", "l", "s", body)


@pytest.mark.parametrize("path", [".env", "a/.env.local", "keys/id_rsa", "x.pem", "node_modules/a.js", "a.lock"])
def test_secret_and_generated_files_are_not_read(path: str) -> None:
    assert not readable(path)


def test_a_full_scan_finds_the_seeded_break_with_file_and_line(hub: ScanHub, shop: Work) -> None:
    ruled(hub)
    result = hub.scan(BOT, "shop", full=True, write=True)
    assert [(d.path, d.line, d.certainty) for d in result.found] == [("src/bad.py", 3, "broken by rule")]
    folder = Path(result.folder)
    text = (folder / "differences.md").read_text(encoding="utf-8")
    assert "src/bad.py:3" in text and "- from pickle import load" in text and "record an exception" in text
    sarif = json.loads((folder / "results.sarif").read_text(encoding="utf-8"))
    assert sarif["version"] == "2.1.0" and sarif["runs"][0]["results"][0]["level"] == "error"
    assert shop.git("status", "--porcelain") == ""


def test_the_question_about_a_rule_says_what_it_finds_today(hub: ScanHub) -> None:
    hub.propose_rule(BOT, "shop:1", SAYS, {"check": "forbid-import", "names": ["pickle"]})
    assert "Today it finds 2 differences in shop" in hub.pulse(ANA)["questions"][-1]["prompt"] or any(
        "2 differences in shop" in q["prompt"] for q in hub.pulse(ANA)["questions"]
    )
    assert hub.scan(BOT, "shop", full=True).rules == 0
    with pytest.raises(Refused, match="word for word"):
        hub.propose_rule(BOT, "shop:1", "invented", {"check": "forbid-import", "names": ["x"]})


def test_the_everyday_check_reads_only_what_changed(hub: ScanHub, shop: Work) -> None:
    ruled(hub)
    with pytest.raises(Refused, match="full scan"):
        hub.scan(BOT, "shop")
    answer(hub, "adopt")
    answer(hub, "write")
    shop.git("merge", "-q", "adr-hub/sync")
    start = shop.git("rev-parse", "HEAD").strip()
    shop.commit({"src/new.py": "import pickle\n"})
    result = hub.scan(BOT, "shop", since=start)
    assert (result.files, [d.path for d in result.found]) == (1, ["src/new.py"])


def test_an_exception_has_an_end_and_an_approver(hub: ScanHub) -> None:
    rule = ruled(hub)
    soon = (datetime.now(UTC) + timedelta(days=30)).date().isoformat()
    with pytest.raises(Refused, match="within one year"):
        hub.ask_exception(BOT, rule, "shop", "src/bad.py", "an old import job", "2099-01-01")
    hub.ask_exception(BOT, rule, "shop", "src/bad.py", "an old import job", soon)
    assert len(hub.scan(BOT, "shop", full=True).found) == 1
    answer(hub, "exception")
    result = hub.scan(BOT, "shop", full=True)
    assert (len(result.found), result.excused) == (0, 1)


def test_a_suspicion_stays_one_until_a_person_says_yes(hub: ScanHub) -> None:
    line = "data = load(open('x', 'rb'))"
    with pytest.raises(Refused, match="character for character"):
        hub.suspect(BOT, "shop:1", "shop", "src/bad.py", "data = other", "why")
    hub.suspect(BOT, "shop:1", "shop", "src/bad.py", line, "loads a pickle", "data = json.load(open('x'))")
    found = hub.scan(BOT, "shop", full=True, write=True)
    assert [(d.certainty, d.line) for d in found.found] == [("suspected", 5)]
    fixes = (Path(found.folder) / "fixes.patch").read_text(encoding="utf-8")
    assert f"-{line}" in fixes and "+data = json.load(open('x'))" in fixes
    answer(hub, "difference", "no")
    assert hub.scan(BOT, "shop", full=True).found == []
    assert "reported before" in hub.suspect(BOT, "shop:1", "shop", "src/bad.py", line, "again")


def test_the_patch_applies(shop: Work) -> None:
    d = Difference("R", "D", "l", "s", "src/bad.py", 3, 3, "from pickle import load", instead="from json import load")
    subprocess.run(
        ["git", "-C", str(shop.path), "apply", "-"], input=patch([d], {"src/bad.py": BAD}), encoding="utf-8", check=True
    )
    assert "from json import load" in (shop.path / "src/bad.py").read_text(encoding="utf-8")


def test_a_build_checks_without_server_or_database(hub: ScanHub, shop: Work, monkeypatch: pytest.MonkeyPatch) -> None:
    ruled(hub)
    answer(hub, "adopt")
    answer(hub, "write")
    shop.git("merge", "-q", "adr-hub/sync")
    with monkeypatch.context() as no_database:
        no_database.setattr("psycopg.connect", lambda *a, **k: pytest.fail("the pipeline must not need a database"))
        found, _ = pipeline(shop.path)
    assert [(d.path, d.line) for d in found] == [("src/bad.py", 3)]
    shop.commit({"src/bad.py": "import json\n"})
    assert pipeline(shop.path) == ([], 0)


def test_a_private_decision_does_not_travel(dsn: str, shop: Work, work: Callable[[str], Work]) -> None:
    hub = ScanHub(dsn)
    hub.connect(shop.path, ANA, private=True, central=True)
    other = work("open")
    other.commit({A: adr("0001", "Open one"), "a.py": "import pickle\n"})
    hub.connect(other.path, ANA)
    hub.infer(BOT, [{"decision": "shop:1", "kind": "scope", "where": "everything"}])
    ruled(hub, {"check": "forbid-import", "names": ["pickle"]})
    with transaction(hub.dsn) as db:
        db.execute("UPDATE decision SET confirmed = true")
    assert "pickle" not in "".join(new for _, new in hub.plan("open").values())
    assert [d.path for d in hub.scan(ANA, "open", full=True).found] == ["a.py"]


# ---------------------------------------------------------------------- infrastructure

SECRET = "planted-SECRET-9x"
FIELDS = [
    "aws_ebs_volume=encrypted",
    "azurerm_storage_account=infrastructure_encryption_enabled",
    "mgc_block_storage_volumes=encrypted",
]
CLOUD = {"check": "resource", "fields": FIELDS, "equals": True}


def state(**broken: bool) -> str:
    def one(kind: str, provider: str, values: dict[str, Any], marks: dict[str, Any] | None = None) -> dict[str, Any]:
        return {
            "address": f"{kind}.a",
            "mode": "managed",
            "type": kind,
            "name": "a",
            "provider_name": f"registry.terraform.io/{provider}",
            "values": values,
            "sensitive_values": marks or {},
        }

    rows = [
        one(
            "aws_ebs_volume", "hashicorp/aws", {"encrypted": not broken.get("aws"), "size": 8, "tags": {"note": SECRET}}
        ),
        one(
            "azurerm_storage_account",
            "hashicorp/azurerm",
            {"infrastructure_encryption_enabled": True, "name": "a", "primary_access_key": SECRET},
            {"primary_access_key": True},
        ),
        one(
            "aws_db_instance",
            "hashicorp/aws",
            {"engine": "postgres", "password": SECRET, "name": SECRET},
            {"name": True},
        ),
    ]
    magalu = one(
        "mgc_block_storage_volumes",
        "magalucloud/mgc",
        {"name": "v"} if broken.get("magalu") else {"name": "v", "encrypted": True},
    )
    return json.dumps(
        {
            "format_version": "1.0",
            "values": {"root_module": {"resources": rows, "child_modules": [{"resources": [magalu]}]}},
        }
    )


def test_one_rule_for_three_clouds(hub: ScanHub) -> None:
    ruled(hub, CLOUD)
    assert [v.answer for v in hub.verify("demo")] == ["unknown"]
    hub.observe(ANA, "file", "demo", resources(state()), complete=False)
    good = hub.verify("demo")[0]
    assert (good.answer, good.why.split()[0]) == ("holds as declared", "3")
    hub.observe(ANA, "file", "demo", resources(state(aws=True, magalu=True)), complete=False)
    bad = hub.verify("demo")[0]
    assert (bad.answer, [d.found for d in bad.found]) == (
        "broken",
        ["aws_ebs_volume.a: encrypted is false", "mgc_block_storage_volumes.a: encrypted is not set"],
    )


def test_certainty_follows_what_was_seen(hub: ScanHub) -> None:
    ruled(hub, CLOUD)
    seen = resources(state())
    hub.observe(BOT, "agent", "talk", seen, complete=False)
    assert hub.verify("talk")[0].answer == "unknown"
    hub.observe(BOT, "agent", "talk", resources(state(aws=True)), complete=False)
    assert hub.verify("talk")[0].answer == "broken"
    hub.observe(ANA, "live", "prod", seen, complete=True)
    assert hub.verify("prod")[0].answer == "holds"
    assert hub.verify("prod", now=datetime.now(UTC) + timedelta(days=8))[0].answer == "unknown"
    with pytest.raises(Refused, match="never complete"):
        hub.observe(BOT, "agent", "talk", seen, complete=True)
    with pytest.raises(Refused, match="read by the hub"):
        hub.observe(BOT, "live", "prod", seen, complete=True)


def test_a_secret_in_the_state_never_arrives(hub: ScanHub) -> None:
    hub.observe(ANA, "file", "demo", resources(state()), complete=False)
    with transaction(hub.dsn) as db:
        kept = str(db.execute("SELECT resources FROM observation").fetchall()) + str(
            db.execute("SELECT detail FROM event").fetchall()
        )
    assert SECRET not in kept
    assert "note" in kept


def test_a_build_checks_a_plan(hub: ScanHub, shop: Work) -> None:
    ruled(hub, CLOUD)
    answer(hub, "adopt")
    answer(hub, "write")
    shop.git("merge", "-q", "adr-hub/sync")
    plan = json.loads(state(aws=True))
    plan["planned_values"] = plan.pop("values")
    assert [d.found for d in pipeline(shop.path, json.dumps(plan))[0]] == ["aws_ebs_volume.a: encrypted is false"]
