"""What a new person does on a clean computer, from the first command to a connected LLM. Runs on every system.

python tests/suite/first_run.py [the installed command, adr-hub by default]
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from anyio import run as run_async
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ADR = "# 0001: Uma decisão\n\n**Status:** accepted\n\n## Context\n\nPor quê.\n\n## Decision\n\nFazer.\n"


def main(command: str) -> None:
    # The commands run in another folder, so a path from here would be lost.
    command = os.path.abspath(shutil.which(command) or sys.exit(f"{command} was not found"))
    home = Path(tempfile.mkdtemp(prefix="ah-first-", dir="/tmp" if os.name == "posix" else None))
    env = os.environ | {
        "ADR_HUB_HOME": str(home / "hub data"),
        "ADR_HUB_PLACES": str(home / "places.json"),
        "ADR_HUB_SETTINGS": str(home / "environments.toml"),
    }

    def hub(*words: str) -> str:
        began = time.monotonic()
        done = subprocess.run([command, *words], env=env, cwd=home, capture_output=True, encoding="utf-8", check=False)
        print(
            f"$ adr-hub {' '.join(words)}  ({time.monotonic() - began:.1f}s)\n{done.stdout[:600]}{done.stderr}",
            flush=True,
        )
        if done.returncode:
            sys.exit(f"failed: {done.returncode}")
        return done.stdout

    shop = home / "my shop"
    (shop / "docs" / "adr").mkdir(parents=True)
    (shop / "docs" / "adr" / "0001-uma-decisao.md").write_text(ADR, encoding="utf-8")
    for words in (
        ["init", "-q"],
        ["add", "-A"],
        ["-c", "user.name=T", "-c", "user.email=t@example.invalid", "commit", "-qm", "one"],
    ):
        subprocess.run(["git", "-C", str(shop), *words], check=True)
    try:
        assert "ok: Postgres" in hub("check")
        assert "company" in hub("me", "--language", "pt-BR")
        assert "* local" in hub("me", "--form", "local")
        assert "1 new decisions" in hub("connect", str(shop))
        hub("knowledge")
        assert "my shop" in hub("pulse")
        assert json.loads(hub("pulse", "--hook"))["hookSpecificOutput"]
        hub("backup", "copy.dump")
        assert "every seal matches" in hub("verify")
        key = subprocess.run(
            [command, "key", "reader", "--as", "data"], env=env, capture_output=True, encoding="utf-8", check=True
        ).stdout.strip()

        async def talk() -> None:
            server = StdioServerParameters(command=command, args=["mcp"], env=env | {"ADR_HUB_KEY": key})
            async with stdio_client(server) as (read, write), ClientSession(read, write) as session:
                await session.initialize()
                names = [t.name for t in (await session.list_tools()).tools]
                said = await session.call_tool("arch_ask", {"question": "decisão"})
                assert "Uma decisão" in str(said), said
                print(f"mcp: {len(names)} tools, and it answers", flush=True)

        run_async(talk)
        screens = subprocess.Popen([command, "screens", "--port", "8931"], env=env, stdout=subprocess.DEVNULL)
        try:
            for _ in range(60):
                try:
                    with urllib.request.urlopen("http://127.0.0.1:8931/login", timeout=2) as answer:
                        assert answer.status == 200
                    print("screens: open", flush=True)
                    break
                except OSError:
                    time.sleep(0.5)
            else:
                sys.exit("the screens did not open")
        finally:
            screens.terminate()
            screens.wait(20)
        hub("stop")
        assert "ok: Postgres" in hub("check")
    finally:
        subprocess.run([command, "stop"], env=env, check=False)
        shutil.rmtree(home, ignore_errors=True)
    print("FIRST RUN OK")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "adr-hub")
