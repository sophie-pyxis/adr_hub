"""Rules that a program can check. No database and no network, so a pipeline can run them too."""

from __future__ import annotations

import ast
import json
import re
import tomllib
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import asdict, dataclass
from pathlib import PurePosixPath
from typing import Any

from .scope import _matches

RULES_FILE = ".adr-hub/rules.json"
CHECKS = ("forbid-text", "require-text", "forbid-import", "forbid-dependency", "resource")
LONGEST_LINE = 2000
SKIP_NAMES = re.compile(
    r"(^|/)(\.env[^/]*|id_[a-z0-9]+|[^/]*\.(pem|key|p12|pfx|jks|lock|min\.js|map|svg|png|jpe?g|gif|webp|ico|pdf|zip|gz|woff2?))$",
    re.I,
)
SKIP_FOLDERS = {".git", "node_modules", "vendor", "dist", "build", ".venv", "__pycache__", ".adr-hub"}


@dataclass(frozen=True)
class Rule:
    """One checkable sentence of a decision."""

    id: str
    decision: str
    label: str
    says: str
    check: str
    paths: tuple[str, ...] = ("**",)
    pattern: str = ""
    names: tuple[str, ...] = ()
    fields: tuple[str, ...] = ()
    equals: Any = None

    def __post_init__(self) -> None:
        if self.check not in CHECKS:
            raise ValueError(f"check must be one of: {', '.join(CHECKS)}")
        if self.check.endswith("-text"):
            if not self.pattern or len(self.pattern) > 300:
                raise ValueError("a text rule needs a pattern of at most 300 characters")
            try:
                re.compile(self.pattern)
            except re.error as error:
                raise ValueError(f"the pattern is not valid: {error}") from None
            # Nested repetition can take for ever on one line.
            if re.search(r"\([^()]*[+*][^()]*\)[+*{]", self.pattern):
                raise ValueError("the pattern repeats a repetition; write it in a simpler way")
        elif self.check in ("forbid-import", "forbid-dependency") and not self.names:
            raise ValueError("this rule needs names")
        elif self.check == "resource" and not (self.fields and all("=" in f for f in self.fields)):
            raise ValueError("a resource rule needs fields such as aws_ebs_volume=encrypted, one for each type")


@dataclass(frozen=True)
class Difference:
    """One place where the code and a decision say different things."""

    rule: str
    decision: str
    label: str
    says: str
    path: str
    line: int
    end: int
    found: str
    certainty: str = "broken by rule"
    instead: str | None = None
    why: str = ""

    @property
    def key(self) -> str:
        """Stays the same when lines move, so an exception or an answer still fits."""
        return f"{self.rule}|{self.path}|{' '.join(self.found.split())}"


def make_rule(id: str, decision: str, label: str, says: str, body: Mapping[str, Any]) -> Rule:
    """Build a rule from JSON: lists become tuples, and an unknown part is refused."""
    own = {"check", "paths", "pattern", "names", "fields", "equals"}
    if unknown := body.keys() - own:
        raise ValueError(f"unknown part of a rule: {', '.join(sorted(unknown))}; use {', '.join(sorted(own))}")
    clean: dict[str, Any] = {
        k: tuple(v) if isinstance(v, list | tuple) and k != "equals" else v for k, v in body.items()
    }
    return Rule(id, decision, label, says, **clean)


def readable(path: str) -> bool:
    return not SKIP_NAMES.search(path) and not SKIP_FOLDERS & set(PurePosixPath(path).parts)


def covers(rule: Rule, path: str) -> bool:
    return any(p == "**" or _matches(p, path) or _star(p, path) for p in rule.paths)


def _star(pattern: str, path: str) -> bool:
    """`src/**/*.py`: any number of folders in the middle, also none."""
    expression = re.escape(pattern).replace(r"\*\*/", "(?:.*/)?").replace(r"\*\*", ".*").replace(r"\*", "[^/]*")
    return re.fullmatch(expression, path) is not None


def _text(rule: Rule, path: str, text: str) -> Iterator[tuple[int, int, str]]:
    expression = re.compile(rule.pattern)
    lines = text.splitlines()
    hits = [n for n, line in enumerate(lines, 1) if expression.search(line[:LONGEST_LINE])]
    if rule.check == "forbid-text":
        yield from ((n, n, lines[n - 1].strip()) for n in hits)
    elif not hits:
        yield 1, 1, f"nothing matches {rule.pattern}"


def _imports(rule: Rule, path: str, text: str) -> Iterator[tuple[int, int, str]]:
    def forbidden(name: str) -> bool:
        return any(name == n or name.startswith(n + ".") for n in rule.names)

    if path.endswith(".py"):
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            return
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names = [node.module, *(f"{node.module}.{a.name}" for a in node.names)]
            if any(map(forbidden, names)):
                assert isinstance(node, ast.stmt)
                yield node.lineno, node.end_lineno or node.lineno, ast.get_source_segment(text, node) or ""
    elif path.endswith((".js", ".ts", ".tsx", ".jsx", ".mjs")):
        for n, line in enumerate(text.splitlines(), 1):
            for name in re.findall(r"""(?:from|import|require\()\s*["']([^"']+)["']""", line[:LONGEST_LINE]):
                if any(name == f or name.startswith(f + "/") for f in rule.names):
                    yield n, n, line.strip()


def _plain(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.strip()).lower()


def _dependencies(rule: Rule, path: str, text: str) -> Iterator[tuple[int, int, str]]:
    name = PurePosixPath(path).name
    found: list[str] = []
    try:
        if name == "pyproject.toml":
            project = tomllib.loads(text).get("project", {})
            found = [
                *project.get("dependencies", []),
                *(d for group in project.get("optional-dependencies", {}).values() for d in group),
            ]
        elif name == "package.json":
            package = json.loads(text)
            found = [d for key in ("dependencies", "devDependencies") for d in package.get(key, {})]
        elif re.fullmatch(r"requirements[^/]*\.(txt|in)", name):
            found = [line for line in text.splitlines() if line.strip() and not line.lstrip().startswith(("#", "-"))]
    except (ValueError, AttributeError):
        return
    wanted = {_plain(n) for n in rule.names}
    for item in found:
        clean = re.split(r"[\s<>=!~;\[@]", item.strip(), maxsplit=1)[0] if not item.startswith("@") else item
        if _plain(clean) in wanted:
            line = next((n for n, row in enumerate(text.splitlines(), 1) if clean in row), 1)
            yield line, line, text.splitlines()[line - 1].strip()


CHECKERS = {"forbid-text": _text, "require-text": _text, "forbid-import": _imports, "forbid-dependency": _dependencies}


def check(rules: Iterable[Rule], files: Mapping[str, str]) -> list[Difference]:
    """Run every text rule on every file that it covers."""
    found = []
    for rule in rules:
        if checker := CHECKERS.get(rule.check):
            for path, text in files.items():
                if covers(rule, path):
                    for line, end, shown in checker(rule, path, text):
                        found.append(
                            Difference(rule.id, rule.decision, rule.label, rule.says, path, line, end, shown[:500])
                        )
    return sorted(found, key=lambda d: (d.path, d.line, d.rule))


def value_at(values: Any, field: str) -> list[Any]:
    """`rule.apply.sse_algorithm` walks through objects and lists. Nothing found gives an empty list."""
    here = [values]
    for step in field.split("."):
        opened = [x for item in here for x in (item if isinstance(item, list) else [item])]
        here = [item[step] for item in opened if isinstance(item, dict) and item.get(step) is not None]
    return [x for item in here for x in (item if isinstance(item, list) else [item])]


def check_resources(rules: Iterable[Rule], resources: Iterable[Mapping[str, Any]]) -> list[Difference]:
    """One rule for many clouds: each type names its own field. A missing value breaks the rule too."""
    found = []
    listed = list(resources)
    for rule in rules:
        if rule.check != "resource":
            continue
        fields = dict(f.split("=", 1) for f in rule.fields)
        for r in listed:
            if field := fields.get(r["type"]):
                values = value_at(r["values"], field)
                if not values or (rule.equals is not None and any(v != rule.equals for v in values)):
                    shown = f"{r['address']}: {field} is {json.dumps(values[0]) if values else 'not set'}"
                    found.append(
                        Difference(
                            rule.id, rule.decision, rule.label, rule.says, r.get("path", r["address"]), 1, 1, shown
                        )
                    )
    return found


def dump(rules: Iterable[Rule], exceptions: Iterable[Mapping[str, Any]] = ()) -> str:
    """The file that travels to pipelines. Sorted, so Git shows only real changes."""
    body = {
        "version": 1,
        "rules": [
            {k: v for k, v in asdict(r).items() if v not in ("", (), None)} for r in sorted(rules, key=lambda r: r.id)
        ],
        "exceptions": sorted((dict(e) for e in exceptions), key=lambda e: (e["rule"], e["path"])),
    }
    return json.dumps(body, indent=1, ensure_ascii=False, sort_keys=True) + "\n"


def load(text: str) -> tuple[list[Rule], list[dict[str, Any]]]:
    body = json.loads(text)
    if body.get("version") != 1:
        raise ValueError("this rules file has another version; update adr-hub")
    rules = []
    for r in body["rules"]:
        rest = {k: v for k, v in r.items() if k not in ("id", "decision", "label", "says")}
        rules.append(make_rule(r["id"], r["decision"], r["label"], r["says"], rest))
    return rules, body.get("exceptions", [])


def excused(difference: Difference, exceptions: Iterable[Mapping[str, Any]], today: str) -> bool:
    """An exception names a rule and a path, and it ends on a day."""
    return any(
        e["rule"] == difference.rule and _star(e["path"], difference.path) and e["until"] >= today for e in exceptions
    )
