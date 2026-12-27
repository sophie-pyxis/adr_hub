"""Build the common knowledge pack from the author's public course (MIT). It reads and never writes there.

python tools/build_pack.py ../diversifica-dev-arquitetura
"""

import hashlib
import json
import re
import sys
import tomllib
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from architecture_hub.sources import check, review_by  # noqa: E402

# Levels of the course that are about architecture, and the disciplines they speak to. First steps, interviews and exercises stay out.
LEVELS = {
    "05": ["code", "devops"], "06": ["frontend"], "07": ["backend"], "08": ["data"], "09": ["data"], "10": ["devops", "architecture"], "11": ["devops"], "12": ["ai"],
    "13": ["code"], "14": ["architecture", "backend"], "15": ["architecture"], "16": ["architecture", "business"], "17": ["business"], "18": ["business"],
}  # fmt: skip
NOT_KNOWLEDGE = re.compile(r"^(ajuste|projeto|revisao|simulado|prova|final|q\d|caso\d|exercicio)")
KIND = {"cientifica": "paper", "oficial": "official", "norma": "standard", "tecnica": "big-tech", "tese": "thesis"}


def identity(*parts: str) -> str:
    return "K-" + hashlib.sha256("\n".join(("adr-hub knowledge 1", *parts)).encode()).hexdigest()[:12]


def plain(text: str) -> str:
    """Markdown marks and line breaks say nothing in one line."""
    return re.sub(r"\s+", " ", re.sub(r"\*\*|__|`", "", text)).strip()


def outline(path: Path) -> tuple[str, list[tuple[str, list[tuple[str, str, str]]]]]:
    title = ""
    blocks: list[tuple[str, list[tuple[str, str, str]]]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
        elif line.startswith("## "):
            blocks.append((line[3:].split("|")[0].strip(), []))
        elif found := re.match(r"\[(\w+)\]\s*([^|]+)\|\s*([^|]*)", line):
            blocks[-1][1].append((found[1], found[2].strip(), found[3].strip()))
    return title, blocks


def main(course: Path) -> int:
    content = course / "conteudo"
    items: list[dict[str, Any]] = []
    links: list[list[str]] = []
    refused: list[str] = []
    dropped = 0
    known: dict[str, str] = {}
    for level, disciplines in LEVELS.items():
        title_pt, blocks_pt = outline(content / "curriculo" / f"{level}.txt")
        title, blocks = outline(content / "curriculo" / "en" / f"{level}.txt")
        top = identity("level", level)
        items.append(
            {
                "id": top,
                "key": f"level/{level}",
                "kind": "topic",
                "title": title,
                "title_pt": title_pt,
                "disciplines": disciplines,
            }
        )
        names = {key: name for _, rows in blocks for key, name, _ in rows}
        for number, (block_pt, rows) in enumerate(blocks_pt):
            block = identity("block", level, str(number))
            block_en = blocks[number][0] if number < len(blocks) else block_pt
            items.append(
                {
                    "id": block,
                    "key": f"block/{level}/{number}",
                    "kind": "topic",
                    "title": block_en,
                    "title_pt": block_pt,
                    "disciplines": disciplines,
                }
            )
            links.append([block, "broader", top])
            for key, name_pt, _ in rows:
                files = (content / "aulas-en" / f"{key}.toml", content / "aulas" / f"{key}.toml")
                if NOT_KNOWLEDGE.match(key) or not all(f.exists() for f in files):
                    dropped += 1
                    continue
                english, portuguese = (tomllib.loads(f.read_text(encoding="utf-8")) for f in files)
                sources: list[dict[str, Any]] = []
                for s in english.get("fontes", []):
                    # The author's own articles explain; they do not prove.
                    if s.get("tipo") == "autora":
                        continue
                    try:
                        good = check(s["url"], s["texto"], KIND.get(s.get("tipo", ""), ""), plain(s.get("apoia", "")))
                    except ValueError as error:
                        refused.append(f"{key}: {error}")
                        continue
                    sources.append(
                        {
                            "url": good.url,
                            "title": good.title,
                            "kind": good.kind,
                            "supports": good.supports,
                            "known": good.known,
                        }
                    )
                if not sources:
                    dropped += 1
                    continue
                kinds = [s["kind"] for s in sources]
                checked = date.fromisoformat(str(english["conferido"]))
                law = "law" in kinds
                known[key] = identity("lesson", key)
                items.append(
                    {
                        "id": known[key], "key": key, "kind": "rule of law" if law else "practice" if english.get("arquitetura") else "concept",
                        "title": names.get(key, name_pt), "title_pt": name_pt, "says": plain(english["ideia"]), "says_pt": plain(portuguese["ideia"]),
                        "disciplines": disciplines, "jurisdiction": "BR" if law and any(".br" in s["url"] for s in sources if s["kind"] == "law") else None,
                        "checked_on": checked.isoformat(), "review_by": review_by(kinds, checked).isoformat(), "sources": sources,
                    }
                )  # fmt: skip
                links.append([known[key], "broader", block])
    for line in (content / "curriculo" / "prereqs.txt").read_text(encoding="utf-8").splitlines():
        if found := re.match(r"(\w+):\s*(.+)", line):
            links += [
                [known[found[1]], "requires", known[need]]
                for need in found[2].split()
                if found[1] in known and need in known and need != found[1]
            ]
    pack = {
        "pack": "common", "version": 1, "licence": "MIT, Sophie Pyxis", "built_from": "https://github.com/sophie-pyxis/diversifica-dev-arquitetura",
        "about": "Common knowledge for architects. It is not a decision and not legal advice. Each item says when it was checked and when to look again.",
        "items": items, "links": sorted(links),
    }  # fmt: skip
    target = ROOT / "src" / "architecture_hub" / "packs" / "common.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(pack, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(
        f"{len(items)} items, {len(links)} links, {target.stat().st_size // 1024} KB; {dropped} left out; {len(refused)} sources refused"
    )
    print("\n".join(refused[:12]))
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]).expanduser()))
