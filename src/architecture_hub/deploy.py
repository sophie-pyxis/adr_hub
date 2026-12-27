"""The files for the way that a person chose. This module writes text; it creates nothing in any cloud."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

from . import company
from .paths import ENVIRONMENTS, Way
from .texts import written

SETTINGS = Path(os.environ.get("ADR_HUB_SETTINGS", "~/.config/adr-hub/environments.toml")).expanduser()

DOCKERFILE = """# The hub without repositories: it answers and shows. Reading and writing Git stays where the folders are.
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml requirements.lock README.md LICENSE THIRD-PARTY-NOTICES.md ./
COPY src ./src
RUN pip install --no-cache-dir --require-hashes -r requirements.lock && pip install --no-cache-dir --no-deps . \\
 && useradd --create-home --uid 10001 hub
USER hub
ENV PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "exec adr-hub serve --bind 0.0.0.0 --port ${PORT} --host ${ADR_HUB_HOST}"]
"""


def environments_toml(names: list[str]) -> str:
    lines = [
        "# Which database each environment uses. The address is a secret, so only the name of its variable is here.",
        f'default = "{names[-1]}"',
        "",
    ]
    for name in names:
        lines += [f"[{name}]", f'address_from = "ADR_HUB_{name.upper()}_DSN"', ""]
    return "\n".join(lines)


def compose(names: list[str]) -> str:
    lines = ["# One database and one hub for each environment, and Caddy in front for HTTPS.", "services:"]
    for name in names:
        up = name.upper()
        lines += [
            f"  db-{name}:",
            "    image: pgvector/pgvector:pg18",
            "    restart: unless-stopped",
            f"    environment: {{ POSTGRES_USER: adr_hub, POSTGRES_DB: adr_hub, POSTGRES_PASSWORD: '${{{up}_PASSWORD:?set it in .env}}' }}",
            f"    volumes: ['db-{name}:/var/lib/postgresql']",
            "    healthcheck: { test: ['CMD-SHELL', 'pg_isready -U adr_hub'], interval: 5s, retries: 20 }",
            f"  hub-{name}:",
            "    build: { context: .., dockerfile: deploy/Dockerfile }",
            "    restart: unless-stopped",
            f"    environment: {{ ADR_HUB_DSN: 'host=db-{name} dbname=adr_hub user=adr_hub password=${{{up}_PASSWORD}}', ADR_HUB_HOST: '${{{up}_HOST:?set it in .env}}', ADR_HUB_PRIVATE_NETWORK: 'yes' }}",
            f"    depends_on: {{ db-{name}: {{ condition: service_healthy }} }}",
        ]
    lines += [
        "  caddy:",
        "    image: caddy:2",
        "    restart: unless-stopped",
        "    ports: ['80:80', '443:443']",
        "    configs: [{ source: caddyfile, target: /etc/caddy/Caddyfile }]",
        "    volumes: ['caddy:/data']",
        "configs:",
        "  caddyfile:",
        "    content: |",
        *[f"      ${{{n.upper()}_HOST}} {{\n        reverse_proxy hub-{n}:8080\n      }}" for n in names],
        "volumes:",
        *[f"  db-{n}:" for n in names],
        "  caddy:",
    ]
    return "\n".join(lines) + "\n"


def google(names: list[str]) -> str:
    return f"""#!/bin/sh
# Creates or updates one Cloud Run service. Read it before you run it: it acts on your account.
# Usage: PROJECT=my-project ./google.sh {"|".join(names)}
set -eu
ENVIRONMENT="$1"
case "$ENVIRONMENT" in {"|".join(names)}) ;; *) echo "unknown environment" >&2; exit 2 ;; esac
REGION="${{REGION:-southamerica-east1}}"
SERVICE="adr-hub-$ENVIRONMENT"
HOST="$SERVICE-$(gcloud projects describe "$PROJECT" --format='value(projectNumber)').$REGION.run.app"
# Before the first run: printf '%s' "$ADDRESS" | gcloud secrets create "$SERVICE-dsn" --project "$PROJECT" --data-file=-
#   and: gcloud artifacts repositories create adr-hub --project "$PROJECT" --location "$REGION" --repository-format docker
IMAGE="$REGION-docker.pkg.dev/$PROJECT/adr-hub/hub:$(git rev-parse --short HEAD)"
docker build --platform linux/amd64 -f deploy/Dockerfile -t "$IMAGE" . && docker push "$IMAGE"
# One instance at most, and none while nobody asks: this keeps light use inside the free amount.
gcloud run deploy "$SERVICE" --project "$PROJECT" --region "$REGION" --image "$IMAGE" \\
  --min-instances 0 --max-instances 1 --cpu 1 --memory 512Mi --allow-unauthenticated \\
  --set-env-vars "ADR_HUB_HOST=$HOST" --set-secrets "ADR_HUB_DSN=$SERVICE-dsn:latest"
"""


def azure(names: list[str]) -> str:
    return f"""#!/bin/sh
# Creates or updates one container app. Read it before you run it: it acts on your account.
# Usage: GROUP=my-group REGISTRY=myregistry ./azure.sh {"|".join(names)}
set -eu
ENVIRONMENT="$1"
case "$ENVIRONMENT" in {"|".join(names)}) ;; *) echo "unknown environment" >&2; exit 2 ;; esac
APP="adr-hub-$ENVIRONMENT"
IMAGE="$REGISTRY.azurecr.io/adr-hub:$(git rev-parse --short HEAD)"
az acr build --registry "$REGISTRY" --image "adr-hub:$(git rev-parse --short HEAD)" --file deploy/Dockerfile .
# ADR_HUB_DSN must be in the shell: it becomes a secret of the app and is not written to any file.
az containerapp up --name "$APP" --resource-group "$GROUP" --location "${{REGION:-brazilsouth}}" --image "$IMAGE" --ingress external --target-port 8080
HOST="$(az containerapp show --name "$APP" --resource-group "$GROUP" --query properties.configuration.ingress.fqdn --output tsv)"
az containerapp secret set --name "$APP" --resource-group "$GROUP" --secrets "dsn=$ADR_HUB_DSN" --output none
az containerapp update --name "$APP" --resource-group "$GROUP" --min-replicas 0 --max-replicas 1 --set-env-vars "ADR_HUB_HOST=$HOST" "ADR_HUB_DSN=secretref:dsn"
"""


def guide(chosen: Way, names: list[str], language: str | None) -> str:
    pt = written(language) == "pt-BR"
    n = 1 if pt else 0
    steps = {
        "local": (["Nothing to do: the hub already runs here."], ["Nada a fazer: o hub já roda aqui."]),
        "shared-database": (
            [
                "Create a Neon account and one project for each environment. Choose the region São Paulo (`aws-sa-east-1`) if the data must stay in Brazil.",
                "Put `environments.toml` in `~/.config/adr-hub/`.",
                "Keep each address in the variable that the file names, with `sslmode=verify-full`.",
                "Run `adr-hub --env dev check`, then the same for the others.",
                "Everybody in the team repeats the last three steps with the same addresses.",
            ],
            [
                "Crie uma conta na Neon e um projeto para cada ambiente. Escolha a região São Paulo (`aws-sa-east-1`) se os dados precisam ficar no Brasil.",
                "Ponha o `environments.toml` em `~/.config/adr-hub/`.",
                "Guarde cada endereço na variável que o arquivo indica, com `sslmode=verify-full`.",
                "Rode `adr-hub --env dev check` e repita para os outros.",
                "Cada pessoa do time repete os três últimos passos com os mesmos endereços.",
            ],
        ),
    }
    web = (
        [
            "Create the databases first and check them with `adr-hub --env dev check`.",
            "Read the script for your provider, then run it for `dev`. On Windows, use Git Bash, which comes with Git.",
            "Open the screens, enter with your key, and check that they answer.",
            "Repeat for the next environment only when the one before works.",
            "Reading and writing Git stays on the computers that have the folders: run `adr-hub sync` there, or in your pipeline.",
        ],
        [
            "Crie primeiro os bancos e confira com `adr-hub --env dev check`.",
            "Leia o script do seu provedor e rode para `dev`. No Windows, use o Git Bash, que vem com o Git.",
            "Abra as telas, entre com a sua chave e veja se elas respondem.",
            "Passe ao próximo ambiente só quando o anterior funcionar.",
            "Ler e gravar no Git continua nos computadores que têm as pastas: rode `adr-hub sync` ali, ou na sua esteira.",
        ],
    )
    steps["company"] = company.STEPS
    chosen_steps = steps.get(chosen.id, web)[n]
    head = (
        (
            "Hub de arquitetura",
            "Passos",
            "Atenção",
            "Fontes, lidas em 27 de dezembro de 2026",
            "Estes arquivos ainda não foram executados no serviço real. Comece por dev.",
        )
        if pt
        else (
            "Architecture hub",
            "Steps",
            "Watch",
            "Sources, read on 27 December 2026",
            "These files were not run on the real service yet. Start with dev.",
        )
    )
    lines = [f"# {head[0]}: {chosen.name[n]}", "", chosen.cost[n], ""]
    lines += [f"**{head[4]}**", ""] if chosen.id != "local" else []
    lines += [
        f"## {head[1]}",
        "",
        *[f"{i}. {s}" for i, s in enumerate(chosen_steps, 1)],
        "",
        f"## {head[2]}",
        "",
        *[f"- {w[n]}" for w in chosen.watch],
        "",
    ]
    if len(names) > 1:
        lines += [
            (
                "Cada ambiente tem banco, chaves e endereço próprios. Uma versão nova passa por "
                if pt
                else "Each environment has its own database, keys and address. A new version goes through "
            )
            + ", ".join(names)
            + ("." if pt else "."),
            "",
        ]
    if chosen.sources:
        lines += [f"## {head[3]}", "", *[f"- {s}" for s in chosen.sources], ""]
    return "\n".join(lines)


def plan(chosen: Way, environments: str, language: str | None) -> dict[str, str]:
    """File name and text, for the way and the environments of one person."""
    names = ENVIRONMENTS[environments]
    makers = {
        "environments.toml": environments_toml,
        "compose.yaml": compose,
        "google.sh": google,
        "azure.sh": azure,
        "company.sh": company.promote,
    }
    out = {"README.md": guide(chosen, names, language)}
    for file in chosen.files:
        if file == "kubernetes":
            out |= {f"kubernetes-{name}.yaml": company.kubernetes(name) for name in names}
            continue
        if file == "SECURITY.md":
            out[file] = company.SECURITY[1 if written(language) == "pt-BR" else 0]
            continue
        out[file] = DOCKERFILE if file == "Dockerfile" else makers[file](names)
    if "compose.yaml" in chosen.files:
        out[".env.example"] = "".join(f"{n.upper()}_HOST=hub-{n}.example.org\n{n.upper()}_PASSWORD=\n" for n in names)
    return out


def address(environment: str | None) -> str | None:
    """The database of one environment, from the settings file and the variable that it names."""
    if not environment and not SETTINGS.exists():
        return None
    if not SETTINGS.exists():
        raise ValueError(f"there is no {SETTINGS}; `adr-hub deploy` writes one")
    body = tomllib.loads(SETTINGS.read_text(encoding="utf-8"))
    name = environment or body.get("default", "")
    if name not in body or not isinstance(body[name], dict):
        raise ValueError(f"{SETTINGS} has no environment '{name}'")
    variable = body[name]["address_from"]
    found = os.environ.get(variable)
    if not found:
        raise ValueError(f"the variable {variable} is empty; it holds the address of the database of {name}")
    return safe_address(found)


def safe_address(dsn: str) -> str:
    """A database on another computer needs a connection that is encrypted and checked."""
    from psycopg.conninfo import conninfo_to_dict, make_conninfo

    parts = conninfo_to_dict(dsn)
    host = str(parts.get("host") or "")
    if (
        host.startswith("/")
        or host in ("", "localhost", "127.0.0.1", "::1")
        or os.environ.get("ADR_HUB_PRIVATE_NETWORK") == "yes"
    ):
        return dsn
    if parts.get("sslmode") != "verify-full":
        raise ValueError(
            "a database on another computer needs `sslmode=verify-full`, so that nobody can stand in between"
        )
    kept = {k: str(v) for k, v in parts.items() if v is not None}
    return make_conninfo("", **{"sslrootcert": "system", **kept})
