# Architecture hub (version 4): start here

Decisions live in your repositories and, as twins, in the hub. Your LLM is the user; you talk to it and look at screens.

## Prepare (macOS)

```sh
brew install postgresql@18 pgvector
python tasks.py test            # creates the environment; the command is then .venv/bin/adr-hub
adr-hub connect ~/code/shop --project shop --disciplines backend,data
adr-hub pulse
```

The hub starts its own Postgres in `~/.local/share/adr-hub`. It listens on a socket in that private folder and on no network port.

## Give your LLM the door

```sh
adr-hub key reader              # shown once; keep it in ADR_HUB_KEY
claude --plugin-dir ./plugin    # adds the MCP server, the pulse at the start, and the working rules
```

Then say: "Work as the central agent of the architecture hub." It reads decisions and proposes scope, links and rules. What it proposes is an inference until it is checked or you confirm it.

## Commands for you

| Command | What it does |
|---|---|
| `adr-hub sync` | Compares files and twins |
| `adr-hub diff` | Shows what would be written |
| `adr-hub answer q_... yes` | Answers one question without an LLM |
| `adr-hub code q_...` | Shows the one-time code of a level 4 or 5 decision |
| `adr-hub scan shop --full` | Compares all code with the rules, and saves a report that Git ignores |
| `adr-hub infrastructure prod state.json` | Reads `terraform show -json` and checks it |
| `adr-hub ci --since origin/main` | For a build: needs no server and no database; fails when a rule breaks |
| `adr-hub screens` | Opens the read-only screens; `adr-hub screen-key` makes your key |
| `adr-hub verify` | Checks every seal |

## What it does not do yet

- Live inventories of clouds. `infrastructure` reads Terraform files only.
- Search by meaning. It finds words, also without accents, in both languages of a decision.
- Connectors to boards and business systems. An agent may record what it saw there; that never proves that something is absent.
- The visual engine is copied whole; its writing guides are not ported yet.
