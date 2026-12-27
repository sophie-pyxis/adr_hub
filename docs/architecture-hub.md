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

## Your first visit

The first question is your language. Questions and screens then use it; English and Portuguese are written, and your LLM translates into any other. LLMs always get a dense English notation, because each token costs.

```sh
adr-hub me --language en
adr-hub me --budget nothing --serves team --limits data-in-brazil --environments three
adr-hub me --way shared-database     # you choose; the list says why each way fits or not
adr-hub deploy                       # writes the files; creates nothing in any cloud
```

Your LLM can ask the same with `arch_setup`, after it looks at what you already run.

| Way | Budget | For |
|---|---|---|
| `local` | Nothing | Only you, on this computer |
| `shared-database` | Nothing | A team, each person on their own computer, with one free Neon database |
| `web-google` | Nothing, for light use | People and LLMs over the web: Neon and Cloud Run |
| `own-server` | The server | Any Linux server, also at Magalu Cloud, Oracle or in your building |
| `web-azure`, `web-aws` | Paid by use | Who must stay inside one of these clouds |

With `dev`, `uat` and `prod`, each environment has its own database, keys and address: `adr-hub --env uat check`. Git stays on the computers that have the folders, so a hosted hub never sees your code. `ADR_HUB_KEY` and the addresses are secrets: keep them out of files.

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
| `adr-hub serve --host hub.example.org` | One address for a team: MCP at `/mcp/` with an agent key, and the screens |
| `adr-hub backup copy.dump` | Saves the whole database |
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
- The files for the clouds were checked for form only; none was run on a real cloud yet.
- A login of your company. Until then, put a gateway in front of a public address.
- The dense notation saves tokens (31% against JSON on the 74 decisions), but nobody measured yet whether an LLM answers as well with it.
- Linux and Windows were not tried.
