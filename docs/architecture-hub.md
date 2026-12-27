**English** | [Português](pt-BR/architecture-hub.md)

# Architecture hub (version 4)

Decisions live in your repositories and, as twins, in the hub. Your LLM is the user: you talk to it and look at screens that change nothing.

## Prepare (macOS)

```sh
brew install postgresql@18 pgvector
python tasks.py test                 # creates the environment; the command is then .venv/bin/adr-hub
adr-hub connect ~/code/shop --project shop --disciplines backend,data
adr-hub knowledge                    # loads 1,029 items of common knowledge
adr-hub pulse
```

The hub starts its own Postgres in `~/.local/share/adr-hub`. It listens on a socket in that private folder and on no network port.

## Open the door for your LLM

```sh
adr-hub key reader --as data         # shown once; keep it in ADR_HUB_KEY
claude --plugin-dir ./plugin         # adds the MCP server, the pulse at the start, and the working rules
```

Every agent is a principal architect of one kind: enterprise, business, solution, software, data, ai, security, cloud, platform, integration, mobile or governance. It must search online when it can, in laws, standards, theses, papers, official documentation and articles by the makers. The program refuses encyclopedias, forums and open blogs. An agent that cannot search says so in the draft.

Then say: "Work as the central agent of the architecture hub." It reads decisions and proposes scope, links and rules. What it proposes is an inference until another agent has checked it or you confirm it. Two other prompts help: `principal_architect` for one view, and `architecture_board` for several views that disagree in the open.

## Commands for you

| Command | What it does |
|---|---|
| `adr-hub sync` | Compares files and twins |
| `adr-hub diff` | Shows what would be written |
| `adr-hub answer q_... yes` | Answers one question without an LLM |
| `adr-hub code q_...` | Shows the one-time code of a level 4 or 5 decision |
| `adr-hub scan shop --full` | Compares all code with the rules, and saves a report that Git ignores |
| `adr-hub infrastructure prod state.json` | Reads the output of `terraform show -json` and checks it |
| `adr-hub ci --since origin/main` | For a build: needs no server and no database, and fails when a rule breaks |
| `adr-hub knowledge "data residency"` | Searches the common knowledge, in English or Portuguese |
| `adr-hub screens` | Opens the read-only screens; `adr-hub screen-key` makes your key |
| `adr-hub verify` | Checks every seal |

## What was tried

On 27 December 2026, on temporary copies of 11 public repositories of the author:

- 74 decisions and their 74 translations were found in 9 repositories. The course, which has lessons about decision records, gave none.
- 148 files received exactly one line each. After the merge, files and twins were in step and nothing was left to write.
- The tests of this repository passed with the new lines in place.

## What it does not do yet

- Live inventories of clouds. `infrastructure` reads Terraform files only.
- Search by meaning. It finds words, also without accents, in both languages of a decision.
- Connectors to boards and business systems. An agent may record what it saw there; that never proves that something is absent.
- A measured comparison of its short notation with JSON, and of the answers of an LLM with and without the hub.
- Linux and Windows were not tried.
