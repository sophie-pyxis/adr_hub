"""The difference report: for people, for Git and for code scanning."""

from __future__ import annotations

import difflib
import json
from collections.abc import Mapping, Sequence

from .checks import Difference
from .notation import one_line


def markdown(title: str, found: Sequence[Difference], notes: Sequence[str] = ()) -> str:
    lines = [f"# Differences between code and decisions: {title}", "", *[f"- {n}" for n in notes], ""]
    if not found:
        lines.append("Nothing differs from the decisions that can be checked.")
    for n, d in enumerate(found, 1):
        where = f"{d.path}:{d.line}" + (f"-{d.end}" if d.end > d.line else "")
        fence = "````" if "```" in d.found + (d.instead or "") else "```"
        lines += [
            f"## {n} of {len(found)} | {d.certainty} | {where}",
            "",
            f"**{d.label}** ({d.decision}): {one_line(d.says, 300)}",
            "",
        ]
        if d.why:
            lines += [one_line(d.why, 400), ""]
        lines += [
            f"{fence}diff",
            *[f"- {row}" for row in d.found.splitlines() or [""]],
            *[f"+ {row}" for row in (d.instead or "").splitlines()],
            fence,
            "",
        ]
        lines += ["Choose: fix the code | record an exception | replace the decision", ""]
    return "\n".join(lines).rstrip() + "\n"


def patch(found: Sequence[Difference], files: Mapping[str, str]) -> str:
    """Only for cases with a proposed text whose old text is really there, once."""
    changed: dict[str, str] = {}
    for d in found:
        text = changed.get(d.path, files.get(d.path, ""))
        if d.instead is not None and text.count(d.found) == 1:
            changed[d.path] = text.replace(d.found, d.instead)
    out = []
    for path, after in changed.items():
        for line in difflib.unified_diff(
            files[path].splitlines(True), after.splitlines(True), f"a/{path}", f"b/{path}"
        ):
            out.append(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n")
    return "".join(out)


def sarif(found: Sequence[Difference], version: str = "4.0.0") -> str:
    rules = {
        d.rule: {"id": d.rule, "name": one_line(d.label, 100), "shortDescription": {"text": one_line(d.says, 300)}}
        for d in found
    }
    results = [
        {
            "ruleId": d.rule,
            "level": "error" if d.certainty == "broken by rule" else "note",
            "message": {
                "text": f"{one_line(d.label, 200)} ({d.decision}): {one_line(d.says, 300)} Certainty: {d.certainty}."
            },
            "locations": [
                {
                    "physicalLocation": {
                        "artifactLocation": {"uri": d.path},
                        "region": {"startLine": d.line, "endLine": max(d.end, d.line)},
                    }
                }
            ],
            "partialFingerprints": {"adrHub/v1": d.key},
        }
        for d in found
    ]
    driver = {"name": "adr-hub", "version": version, "rules": list(rules.values())}
    body = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{"tool": {"driver": driver}, "results": results}],
    }
    return json.dumps(body, indent=1, ensure_ascii=False) + "\n"
