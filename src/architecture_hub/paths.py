"""Ready ways to run the hub, by what a person can spend and what binds them. The person chooses; the hub only shows what fits and why."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date

CHECKED = date(2026, 12, 27)
# The three forms. The person picks one first, and only the questions that matter for it follow.
FORMS = {
    "local": (
        "On my computer: free, and nothing leaves it (Windows, macOS or Linux)",
        "No meu computador: grátis, e nada sai dele (Windows, macOS ou Linux)",
    ),
    "cloud": ("In any cloud, on a free or cheap plan", "Em qualquer nuvem, em plano grátis ou barato"),
    "company": (
        "In the cloud of my company: its login, private network and several environments",
        "Na nuvem da minha empresa: login dela, rede privada e vários ambientes",
    ),
}
BUDGETS = {"nothing": 0, "small": 1, "medium": 2, "company": 3}
BUDGET_WORDS = {
    "nothing": ("Nothing: only free plans", "Nada: só planos gratuitos"),
    "small": ("A little: about the price of a streaming service", "Pouco: mais ou menos o preço de um streaming"),
    "medium": ("Some: a small server or a managed database", "Algum: um servidor pequeno ou um banco gerenciado"),
    "company": ("The company pays, with its own process", "A empresa paga, com o processo dela"),
}
LIMITS = {
    "stay-on-my-computer": ("Nothing may leave my computer", "Nada pode sair do meu computador"),
    "own-servers-only": ("Only servers that we run ourselves", "Só servidores que nós mesmos operamos"),
    "data-in-brazil": ("Data must be stored in Brazil", "Os dados precisam ficar guardados no Brasil"),
    "only-aws": ("Only AWS is allowed", "Só a AWS é permitida"),
    "only-azure": ("Only Azure is allowed", "Só o Azure é permitido"),
    "only-gcp": ("Only Google Cloud is allowed", "Só o Google Cloud é permitido"),
    "no-new-vendor": ("No new supplier without a purchase process", "Nenhum fornecedor novo sem processo de compra"),
    "always-on": ("It must answer at once, at any hour", "Precisa responder na hora, a qualquer hora"),
    "company-login": ("People must enter with the company login", "As pessoas precisam entrar com o login da empresa"),
}
NEEDS = {
    "me": ("Only me", "Só eu"),
    "team": ("My team, each on their own computer", "Meu time, cada pessoa no próprio computador"),
    "web": ("People and LLMs that reach it over the web", "Pessoas e LLMs que acessam pela web"),
}
ENVIRONMENTS = {"one": ["prod"], "two": ["dev", "prod"], "three": ["dev", "uat", "prod"]}


@dataclass(frozen=True)
class Way:
    """One way that is ready, with its price, its limits and where each number was read."""

    id: str
    name: tuple[str, str]
    serves: tuple[str, ...]
    budget: str
    cost: tuple[str, str]
    vendors: tuple[str, ...]
    clouds: tuple[str, ...]
    watch: tuple[tuple[str, str], ...]
    sources: tuple[str, ...]
    brazil: bool = False
    sleeps: bool = False
    own: bool = False
    login: bool = False
    form: str = "cloud"
    tested: str = "not run on the real service yet"
    files: tuple[str, ...] = field(default=())


NEON = ("https://neon.com/faqs/free-plan-limits-and-quotas", "https://neon.com/docs/introduction/regions")
NEON_LIMIT = (
    "Neon Free: 100 projects, 1 GB for each, 100 compute hours a month for each, asleep after 5 minutes, 6 hours of restore",
    "Neon Free: 100 projetos, 1 GB cada, 100 horas de computação por mês cada, dorme após 5 minutos, 6 horas de restauração",
)
WAYS = (
    Way(
        *("local", ("On my computer", "No meu computador"), ("me",), "nothing", ("Free. Nothing leaves the computer.", "Gratuito. Nada sai do computador.")),
        *((), (), (("Back it up yourself: `adr-hub backup`", "Faça a sua cópia: `adr-hub backup`"),), ()),
        brazil=True,
        own=True,
        form="local",
        tested="used in the tests of this repository",
    ),
    Way(
        *("shared-database", ("One free database for the team", "Um banco gratuito para o time"), ("me", "team"), "nothing", ("Free inside the limits of the plan.", "Gratuito dentro dos limites do plano.")),
        *(("Neon",), ("aws",), (NEON_LIMIT, ("Each person runs `adr-hub` with the same address", "Cada pessoa roda `adr-hub` com o mesmo endereço")), NEON),
        brazil=True,
        sleeps=True,
        files=("environments.toml",),
    ),
    Way(
        *("web-google", ("Free database and Google Cloud Run", "Banco gratuito e Google Cloud Run"), ("me", "team", "web"), "nothing", ("Free for light use; beyond that you pay for use.", "Gratuito para uso leve; acima disso, paga-se pelo uso.")),
        *(("Neon", "Google Cloud"), ("aws", "gcp"), (NEON_LIMIT, ("Cloud Run free each month: 2 million requests, 180,000 vCPU-seconds, 360,000 GiB-seconds", "Cloud Run gratuito por mês: 2 milhões de requisições, 180.000 vCPU-segundos, 360.000 GiB-segundos"))),
        (*NEON, "https://cloud.google.com/run/pricing"),
        brazil=True,
        sleeps=True,
        files=("environments.toml", "Dockerfile", "google.sh"),
    ),
    Way(
        *("web-azure", ("Azure Container Apps", "Azure Container Apps"), ("me", "team", "web"), "medium", ("The app has a free grant; the database in Azure is paid.", "O app tem cota gratuita; o banco no Azure é pago.")),
        *(("Azure",), ("azure",), (("Container Apps free each month: 2 million requests, 180,000 vCPU-seconds, 360,000 GiB-seconds", "Container Apps gratuito por mês: 2 milhões de requisições, 180.000 vCPU-segundos, 360.000 GiB-segundos"), ("Ask the calculator for the price of the database first", "Consulte antes o preço do banco na calculadora"))),
        ("https://learn.microsoft.com/azure/container-apps/billing",),
        brazil=True,
        files=("environments.toml", "Dockerfile", "azure.sh"),
    ),
    Way(
        *("web-aws", ("AWS: Aurora that sleeps, and ECS Express Mode", "AWS: Aurora que dorme, e ECS Express Mode"), ("me", "team", "web"), "medium", ("Paid by use. Ask the calculator first.", "Pago pelo uso. Consulte a calculadora antes.")),
        *(("AWS",), ("aws",), (("App Runner no longer takes new customers; AWS points to ECS Express Mode", "O App Runner não aceita clientes novos; a AWS indica o ECS Express Mode"), ("Aurora can pause at 0 capacity and takes about 15 seconds to wake", "O Aurora pode pausar em capacidade 0 e leva cerca de 15 segundos para acordar"))),
        ("https://docs.aws.amazon.com/apprunner/latest/dg/what-is-apprunner.html", "https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2-auto-pause.html"),
        brazil=True,
        sleeps=True,
        files=("environments.toml", "Dockerfile"),
    ),
    Way(
        *("own-server", ("One server of ours, with containers", "Um servidor nosso, com contêineres"), ("me", "team", "web"), "small", ("The price of the server; nothing if you have one.", "O preço do servidor; nada se você já tem um.")),
        *((), ("aws", "azure", "gcp"), (("Works on any Linux server, also at Magalu Cloud, Oracle or in your building", "Funciona em qualquer servidor Linux, também na Magalu Cloud, na Oracle ou no seu prédio"), ("You keep it updated and backed up", "Você cuida das atualizações e das cópias"))),
        (),
        brazil=True,
        own=True,
        files=("environments.toml", "Dockerfile", "compose.yaml"),
    ),
    Way(
        *("company", ("The cloud of my company: Kubernetes of any provider", "A nuvem da minha empresa: Kubernetes de qualquer provedor"), ("me", "team", "web"), "company", ("Your company pays for a small share of a cluster and one Postgres for each environment.", "A empresa paga uma pequena parte de um cluster e um Postgres para cada ambiente.")),
        *((), ("aws", "azure", "gcp"), (
            ("Your platform and security teams must take part: start with `SECURITY.md`", "Os times de plataforma e de segurança precisam participar: comece pelo `SECURITY.md`"),
            ("Everybody who comes in reads every decision of that hub", "Quem entra lê todas as decisões daquele hub"),
            ("Works with a gateway that sends a signed token with public keys at an address, as Google IAP and OpenID Connect proxies do. The load balancer of AWS signs in another form and needs such a proxy", "Funciona com um portão que envia um token assinado e publica as chaves em um endereço, como o Google IAP e os proxies de OpenID Connect. O balanceador da AWS assina de outra forma e precisa de um proxy desses"),
        )),
        ("https://kubernetes.io/docs/concepts/security/pod-security-standards/", "https://docs.cloud.google.com/iap/docs/signed-headers-howto", "https://oauth2-proxy.github.io/oauth2-proxy/configuration/overview/"),
        brazil=True,
        own=True,
        login=True,
        form="company",
        files=("environments.toml", "Dockerfile", "kubernetes", "company.sh", "SECURITY.md"),
    ),
)  # fmt: skip


@dataclass(frozen=True)
class Fit:
    way: Way
    fits: bool
    reasons: tuple[tuple[str, str], ...]


def judge(way: Way, budget: str, serves: str, limits: Sequence[str], form: str = "") -> Fit:
    """Every reason against a way, in both languages. No reason means that it fits."""
    against: list[tuple[str, str]] = []
    bound = set(limits)
    if form and way.form != form:
        against.append(("is not the form that you chose", "não é a forma que você escolheu"))
    if serves not in way.serves:
        against.append(("does not serve that many people", "não atende essas pessoas"))
    if BUDGETS[way.budget] > BUDGETS[budget]:
        against.append(("costs more than you said", "custa mais do que você disse"))
    if "stay-on-my-computer" in bound and way.id != "local":
        against.append(("data leaves your computer", "os dados saem do seu computador"))
    if "own-servers-only" in bound and not way.own:
        against.append(("runs on servers of others", "roda em servidores de terceiros"))
    if "data-in-brazil" in bound and not way.brazil:
        against.append(("has no place in Brazil", "não tem local no Brasil"))
    if "no-new-vendor" in bound and "Neon" in way.vendors:
        against.append(("brings a new supplier: Neon", "traz um fornecedor novo: Neon"))
    for name in ("aws", "azure", "gcp"):
        if f"only-{name}" in bound and way.id != "local" and (name not in way.clouds or "Neon" in way.vendors):
            against.append((f"is not inside {name.upper()} alone", f"não fica só dentro de {name.upper()}"))
    if "always-on" in bound and way.sleeps:
        against.append(
            ("sleeps when nobody uses it, and wakes in seconds", "dorme quando ninguém usa, e acorda em segundos")
        )
    if "company-login" in bound and serves == "web" and not way.login:
        against.append(
            (
                "these files do not connect the company login",
                "estes arquivos não ligam o login da empresa",
            )
        )
    return Fit(way, not against, tuple(against))


def options(budget: str = "nothing", serves: str = "me", limits: Sequence[str] = (), form: str = "") -> list[Fit]:
    """All ways: those that fit first, the cheapest first. Nothing is hidden, so the person may still disagree."""
    if budget not in BUDGETS or serves not in NEEDS:
        raise ValueError(f"budget is one of {', '.join(BUDGETS)}; serves is one of {', '.join(NEEDS)}")
    if unknown := set(limits) - LIMITS.keys():
        raise ValueError(f"unknown limit: {', '.join(sorted(unknown))}; use {', '.join(LIMITS)}")
    if form and form not in FORMS:
        raise ValueError(f"the form is one of {', '.join(FORMS)}")
    judged = [judge(w, budget, serves, limits, form) for w in WAYS]
    return sorted(judged, key=lambda f: (not f.fits, len(f.reasons), BUDGETS[f.way.budget], WAYS.index(f.way)))


def way(name: str) -> Way:
    found = next((w for w in WAYS if w.id == name), None)
    if not found:
        raise ValueError(f"no such way; choose one of {', '.join(w.id for w in WAYS)}")
    return found
