"""Two languages for two readers. LLMs get dense English; a person gets full sentences in the language that they chose."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from importlib.resources import files
from typing import Any

# Languages with texts written and checked here. In any other language the LLM of the person translates.
WRITTEN = ("en", "pt-BR")
NAMES = {
    "en": "English", "pt-BR": "Português (Brasil)", "es": "Español", "fr": "Français", "de": "Deutsch", "it": "Italiano", "ja": "日本語", "zh": "中文", "hi": "हिन्दी", "ar": "العربية",
}  # fmt: skip
WELCOME = (
    "Which language do you want to use here? / Em que língua você quer usar o hub? / ¿En qué idioma quieres usarlo?"
)

QUESTIONS = {
    "doubtful": "Is {repo}/{path} an architecture decision?",
    "adopt": "{repo} says that it has {counts}. Are these twins right?",
    "part": "{repo}: {a} ({at}) replaces a part of {b} ({bt}). Which part?",
    "conflict": "{label} changed in the file and in the hub. Which text stays?",
    "missing": "{label} is gone from the repository. Restore the file or retire the decision?",
    "scope": "I read the scope of {n} decisions of {repo}. Is it right?",
    "write": "May I write {n} files in {repo}, on the branch {branch}?",
    "accept": "Accept {label}, level {level}?{replaces}",
    "recheck": "{label} belongs to {old}, which was replaced. Does it still hold?",
    "rule": "Check this rule for {label}? {what} Today it finds {found}.",
    "exception": "Allow {where} to differ from {label} until {until}? Reason: {reason}",
    "difference": "Does {where} differ from {label}? {why}",
    "path": "Run the hub this way: {name}? {cost}",
}
PORTUGUESE = {
    "doubtful": "{repo}/{path} é uma decisão de arquitetura?",
    "adopt": "{repo} diz que tem {counts}. Estes gêmeos estão certos?",
    "part": "{repo}: {a} ({at}) substitui uma parte de {b} ({bt}). Qual parte?",
    "conflict": "{label} mudou no arquivo e no hub. Qual texto fica?",
    "missing": "{label} sumiu do repositório. Restaurar o arquivo ou aposentar a decisão?",
    "scope": "Li o escopo de {n} decisões de {repo}. Está certo?",
    "write": "Posso gravar {n} arquivos em {repo}, no branch {branch}?",
    "accept": "Aceitar {label}, nível {level}?{replaces}",
    "recheck": "{label} pertence a {old}, que foi substituída. Ela ainda vale?",
    "rule": "Checar esta regra de {label}? {what} Hoje ela encontra {found}.",
    "exception": "Permitir que {where} fique diferente de {label} até {until}? Motivo: {reason}",
    "difference": "{where} está diferente de {label}? {why}",
    "path": "Rodar o hub deste jeito: {name}? {cost}",
}
STATUS_PT = {
    "accepted": "aceitas",
    "superseded": "substituídas",
    "proposed": "propostas",
    "rejected": "rejeitadas",
    "deprecated": "obsoletas",
    "unknown": "sem status claro",
}
ANSWERS = {
    "en": {
        "yes": "Yes",
        "no": "No",
        "file": "The text of the file",
        "hub": "The text of the hub",
        "restore": "Restore the file",
        "retire": "Retire the decision",
        "accept": "Accept",
        "reject": "Reject",
    },
    "pt-BR": {
        "yes": "Sim",
        "no": "Não",
        "file": "O texto do arquivo",
        "hub": "O texto do hub",
        "restore": "Restaurar o arquivo",
        "retire": "Aposentar a decisão",
        "accept": "Aceitar",
        "reject": "Rejeitar",
    },
}
_PAGES: dict[str, str] = {}


def written(language: str | None) -> str:
    """The closest language that has texts here."""
    wanted = (language or "en").lower()
    return "pt-BR" if wanted.split("-")[0] == "pt" else "en"


def valid(language: str) -> str:
    """A language tag such as `pt-BR`, or its usual name."""
    clean = language.strip()
    for tag, name in NAMES.items():
        if clean.lower() in (tag.lower(), name.lower()):
            return tag
    parts = clean.split("-")
    if not (
        2 <= len(parts[0]) <= 3
        and all(p.isalnum() and p.isascii() and len(p) <= 8 for p in parts)
        and parts[0].isalpha()
        and len(clean) <= 20
    ):
        raise ValueError("name a language, such as English, Português (Brasil), es or fr-CA")
    return "-".join([parts[0].lower(), *(p.upper() if len(p) == 2 else p for p in parts[1:])])


def counts(pairs: Sequence[Sequence[Any]], language: str) -> str:
    return ", ".join(f"{n} {STATUS_PT.get(s, s) if language == 'pt-BR' else s}" for s, n in pairs)


def question(kind: str, facts: Mapping[str, Any], language: str | None = None) -> str:
    """A question as a person reads it."""
    tongue = written(language)
    known = dict(facts)
    if kind == "adopt":
        known["counts"] = counts(known["counts"], tongue)
    if kind == "accept":
        old = known.get("old")
        known["replaces"] = "" if not old else f" Ela substitui {old}." if tongue == "pt-BR" else f" It replaces {old}."
    if tongue == "pt-BR":
        known |= {name: known[f"{name}_pt"] for name in ("what", "found", "name", "cost") if f"{name}_pt" in known}
    return (PORTUGUESE if tongue == "pt-BR" else QUESTIONS)[kind].format(**known)


def dense(kind: str, facts: Mapping[str, Any]) -> str:
    """The same question for an LLM: only what differs, in the order of the template."""
    skip = {"what_pt", "found_pt", "name_pt", "cost_pt"}
    values = [
        counts(v, "en") if k == "counts" else str(v) for k, v in facts.items() if k not in skip and v not in (None, "")
    ]
    return f"{kind} {'; '.join(values)}"


def answer_of(options: Sequence[str], given: str) -> str:
    """`Sim`, `Yes` and `yes` are one answer."""
    clean = given.strip()
    for option in options:
        if clean.lower() in {option.lower(), *(words.get(option, option).lower() for words in ANSWERS.values())}:
            return option
    return clean


def choices(options: Sequence[str], language: str | None) -> list[dict[str, str]]:
    words = ANSWERS[written(language)]
    return [{"const": o, "title": words.get(o, o)} for o in options]


def page_text(text: str, language: str | None) -> str:
    """A fixed sentence of the screens. Every sentence has its translation; a test looks for gaps."""
    if written(language) == "en":
        return text
    if not _PAGES:
        _PAGES.update(json.loads(files("architecture_hub").joinpath("screens.pt-BR.json").read_text(encoding="utf-8")))
    return _PAGES.get(text, text)
