"""Which sources may support a statement: law, standards, research, and the makers of a technology. Never an encyclopedia or a forum."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import urlsplit

KINDS = ("law", "standard", "thesis", "paper", "book", "official", "big-tech")
# How long a statement may rest on each kind before somebody looks again.
REVIEW = {"law": 180, "official": 365, "big-tech": 540, "standard": 730, "book": 1460, "paper": 1460, "thesis": 1460}
REFUSED = (
    *(
        "wikipedia.org",
        "wikimedia.org",
        "wikiwand.com",
        "wikidata.org",
        "fandom.com",
        "medium.com",
        "dev.to",
        "stackoverflow.com",
        "stackexchange.com",
    ),
    *(
        "reddit.com",
        "quora.com",
        "blogspot.com",
        "wordpress.com",
        "substack.com",
        "hashnode.dev",
        "geeksforgeeks.org",
        "w3schools.com",
        "tutorialspoint.com",
    ),
    *(
        "towardsdatascience.com",
        "linkedin.com",
        "facebook.com",
        "x.com",
        "twitter.com",
        "youtube.com",
        "tiktok.com",
        "chatgpt.com",
        "scribd.com",
    ),
)
KNOWN = {
    "law": ("planalto.gov.br", "camara.leg.br", "senado.leg.br", "in.gov.br", "bcb.gov.br", "gov.br", "cvm.gov.br", "eur-lex.europa.eu", "legislation.gov.uk", "govinfo.gov", "ecfr.gov"),
    "standard": (
        *("iso.org", "iec.ch", "ieee.org", "nist.gov", "w3.org", "rfc-editor.org", "ietf.org", "oasis-open.org", "omg.org", "opengroup.org", "bian.org", "bis.org", "owasp.org"),
        *("pcisecuritystandards.org", "abnt.org.br", "ecma-international.org", "whatwg.org", "opentelemetry.io", "openapis.org", "modelcontextprotocol.io", "finops.org"),
    ),
    "thesis": ("teses.usp.br", "repositorio.unicamp.br", "bdtd.ibict.br", "repositorio.unb.br", "lume.ufrgs.br", "proquest.com", "ethos.bl.uk", "ndltd.org"),
    "paper": ("doi.org", "arxiv.org", "acm.org", "usenix.org", "springer.com", "sciencedirect.com", "vldb.org", "neurips.cc", "mlr.press", "aclanthology.org", "openreview.net", "scielo.br", "pubmed.ncbi.nlm.nih.gov", "sol.sbc.org.br", "jstor.org"),
    "big-tech": (
        *("research.google", "sre.google", "ai.google", "engineering.fb.com", "ai.meta.com", "netflixtechblog.com", "uber.com", "aws.amazon.com", "builder.aws.com", "amazon.science"),
        *("microsoft.com", "anthropic.com", "openai.com", "databricks.com", "snowflake.com", "ibm.com", "engineering.linkedin.com", "dora.dev", "martinfowler.com", "thoughtworks.com", "sei.cmu.edu"),
    ),
    "official": (
        *("docs.aws.amazon.com", "learn.microsoft.com", "cloud.google.com", "docs.cloud.google.com", "docs.databricks.com", "docs.snowflake.com", "docs.oracle.com", "help.sap.com"),
        *("developer.salesforce.com", "tdn.totvs.com", "kubernetes.io", "postgresql.org", "python.org", "apache.org", "hashicorp.com", "docs.github.com", "developer.mozilla.org", "c4model.com"),
    ),
}  # fmt: skip


@dataclass(frozen=True)
class Source:
    url: str
    title: str
    kind: str
    supports: str = ""
    known: bool = True


def _under(host: str, name: str) -> bool:
    return host == name or host.endswith("." + name)


def host_of(url: str) -> str:
    parts = urlsplit(url.strip())
    if parts.scheme not in ("https", "http") or not parts.hostname or "@" in parts.netloc:
        raise ValueError(f"a source needs a full web address, not {url[:60]!r}")
    return parts.hostname.lower().removeprefix("www.")


def kind_of(url: str) -> str | None:
    """The kind that the address itself shows. The most exact name wins: docs.aws.amazon.com is official, aws.amazon.com is big-tech."""
    host = host_of(url)
    hits = [(len(name), kind) for kind, names in KNOWN.items() for name in names if _under(host, name)]
    return max(hits)[1] if hits else None


def check(url: str, title: str, stated: str = "", supports: str = "") -> Source:
    """Accept a source or say why not. An unknown address needs a stated kind and stays marked as unknown."""
    host = host_of(url)
    if any(_under(host, name) for name in REFUSED):
        raise ValueError(
            f"{host} is not a source here; look for a law, a standard, a thesis, a paper, official documentation or a technical article of its maker"
        )
    shown = kind_of(url)
    if stated and stated not in KINDS:
        raise ValueError(f"kind must be one of: {', '.join(KINDS)}")
    if not shown and not stated:
        raise ValueError(f"say which kind of source {host} is: {', '.join(KINDS)}")
    if len(title.strip()) < 4:
        raise ValueError("a source needs its title")
    # A thesis or a paper may live on any university server, so what was stated wins, except against a law or a standard.
    kind = shown if shown in ("law", "standard") or not stated else stated
    return Source(
        url.strip(),
        re.sub(r"\s+", " ", title).strip()[:300],
        kind or stated,
        re.sub(r"\s+", " ", supports).strip()[:600],
        shown is not None,
    )


def review_by(kinds: list[str], checked: date) -> date:
    """The day when the statement must be looked at again: the shortest life among its sources."""
    return checked + timedelta(days=min((REVIEW[k] for k in kinds), default=180))
