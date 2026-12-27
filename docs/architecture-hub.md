**English** | [Português](pt-BR/architecture-hub.md)

# Architecture hub (version 4)

Decisions live in your repositories and, as twins, in the hub. Your LLM is the user: you talk to it and look at screens that change nothing.

## Three ways to have it

| Form | Where it runs | Cost | For |
|---|---|---|---|
| `local` | Your computer: Windows, macOS or Linux | Nothing | You. Nothing leaves the computer |
| `cloud` | Any cloud, on a free or cheap plan | Nothing, or the price of a small server | You or a team |
| `company` | The Kubernetes of your company, in any cloud | Your company pays | Company login, private network, `dev`, `uat` and `prod` |

Everybody starts with `local`. It uses no service of a cloud, so there is nothing to emulate. The other two forms start from it.

## Install on your computer

You need Git, Postgres 15 or newer, and Python 3.12 or newer. `uv` brings Python by itself.

**Windows** (PowerShell; open a new window afterwards)

```powershell
winget install --exact --id Git.Git
winget install --exact --id astral-sh.uv
winget install --exact --id PostgreSQL.PostgreSQL.18
```

**macOS**

```sh
brew install git uv postgresql@18
```

**Linux**

```sh
sudo apt install git postgresql pipx          # Debian, Ubuntu
sudo dnf install git postgresql-server pipx   # Fedora, Red Hat
```

Then, on every system:

```sh
git clone --branch v4 https://github.com/sophie-pyxis/adr_hub
cd adr_hub
uv tool install .                    # or: pipx install .
adr-hub check                        # says what it found, or the command for what is missing
```

If the shell does not find `adr-hub`, run `uv tool update-shell` (or `pipx ensurepath`) and open a new window.

```sh
adr-hub me --language en --form local
adr-hub connect ../shop --project shop --disciplines backend,data
adr-hub knowledge                    # loads 1,029 items of common knowledge
adr-hub pulse
```

The hub finds the Postgres of your system and starts its own copy of it, with its data in `.local/share/adr-hub` inside your home folder. On macOS and Linux it listens on a socket in that private folder and on no network port. On Windows it uses a port that only your computer reaches, with a password of its own. The service that the installer of Postgres may leave running is not used; you can turn it off.

- Do not run it as root: Postgres refuses.
- `ADR_HUB_PG_BIN` names the `bin` folder of a Postgres in another place.
- Alpine and Windows on ARM were not tried.

## Choose the form

The first question is your language. Questions and screens then use it; English and Portuguese are written, and your LLM translates into any other. LLMs always get a dense English notation, because each token costs. The second question is the form, and `local` ends there.

```sh
adr-hub me --language en
adr-hub me --form cloud
adr-hub me --budget nothing --serves team --limits data-in-brazil --environments three
adr-hub me --way shared-database     # you choose; the list says why each way fits or not
adr-hub deploy                       # writes the files; creates nothing in any cloud
```

Your LLM can ask the same with `arch_setup`, after it looks at what you already run.

| Form | Way | Budget | What it is |
|---|---|---|---|
| `local` | `local` | Nothing | Only you, on this computer |
| `cloud` | `shared-database` | Nothing | A team, each person on their own computer, with one free Neon database |
| `cloud` | `web-google` | Nothing, for light use | People and LLMs over the web: Neon and Cloud Run |
| `cloud` | `own-server` | The server | Any Linux server of any provider, such as Magalu Cloud, Oracle or Alibaba |
| `cloud` | `web-azure`, `web-aws` | Paid by use | Who prefers one of these clouds. For AWS there is no script yet |
| `company` | `company` | The company | Kubernetes of any provider |

With `dev`, `uat` and `prod`, each environment has its own database, keys and address: `adr-hub --env uat check`. Git stays on the computers that have the folders, so a hosted hub never reads your repositories. `ADR_HUB_KEY` and the addresses are secrets: keep them out of files.

### In a company

```sh
adr-hub me --form company
adr-hub me --budget company --serves web --limits company-login --environments three
adr-hub me --way company
adr-hub deploy
```

- `SECURITY.md` answers the questions of a security review, and says what is missing.
- `kubernetes-dev.yaml`, `-uat` and `-prod` run the hub without root and without rights in the cluster. The network lets in only your gateway, and out only to the database and the login.
- People come in with the company login. The gateway sends a signed token, and the hub checks it at each request. A name without a signature opens nothing.
- `company.sh` puts an image in `uat` only when `dev` runs the same one, and in `prod` only when `uat` does. It accepts a digest and refuses a tag.

## Open the door for your LLM

```sh
adr-hub key reader --as data         # shown once
claude --plugin-dir ./plugin         # adds the MCP server, the pulse at the start, and the working rules
```

Between the two commands, put the key in `ADR_HUB_KEY`: `export ADR_HUB_KEY=...` on macOS and Linux, `$env:ADR_HUB_KEY = "..."` in PowerShell. It lasts until you close the window.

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
- The company login was checked with invented tokens, not with a real company. The load balancer of AWS signs in another form and is not supported.
- Roles inside the hub, an end date for agent keys, and a limit of calls.
- The dense notation saves tokens (31% against JSON on the 74 decisions), but nobody measured yet whether an LLM answers as well with it.
- Alpine and Windows on ARM. Each push installs and uses the hub on Windows, macOS, Ubuntu and Fedora: [results](https://github.com/sophie-pyxis/adr_hub/actions/workflows/ci.yml?query=branch%3Av4).
