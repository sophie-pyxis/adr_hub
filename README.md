**English** | [Português](README.pt-BR.md)

![At night, an observatory lights the one card that is in force, above a wall of card drawers](docs/img/hero.svg)

# ADR Hub

Find the architecture decision that was in force on a given day, with a history that the API cannot edit.

<!-- portfolio:top -->
[![Interactive page](https://raw.githubusercontent.com/sophie-pyxis/sophie-pyxis/main/assets/house/interactive-page.svg)](https://sophie-pyxis.github.io/adr_hub/)
[![Em português](https://raw.githubusercontent.com/sophie-pyxis/sophie-pyxis/main/assets/house/em-portugues.svg)](https://sophie-pyxis.github.io/adr_hub/pt/)
[![Tests](https://img.shields.io/github/actions/workflow/status/sophie-pyxis/adr_hub/ci.yml?branch=main&style=for-the-badge&label=tests&labelColor=0b0a09)](https://github.com/sophie-pyxis/adr_hub/actions/workflows/ci.yml)
[![MIT licence](https://raw.githubusercontent.com/sophie-pyxis/sophie-pyxis/main/assets/house/mit-licence.svg)](LICENSE)

<img src="https://raw.githubusercontent.com/sophie-pyxis/sophie-pyxis/main/assets/house/divider.svg" width="100%" alt="">
<!-- /portfolio:top -->

> **Open-source project** by Sophie Pyxis, written for my own practice and for mentoring architects. I have 12+ years in data, including research, and have led and hired data teams.

> **Why this repository was rebuilt.** It replaces an earlier version of mine. In 2026 I rebuilt the architecture, code, tests and documentation with the standards I learned in practice and now teach as a mentor. The result is a case to study, present and discuss.

**[Open the interactive page](https://sophie-pyxis.github.io/adr_hub/)**: pick a day, replace a decision, and search with and without the accent bug.

> **New: version 4, used by LLMs first.** Decisions live in your repositories and have twins in the hub. It runs on your computer (Windows, macOS or Linux), in any cloud on a free or cheap plan, or in the cloud of a company. [Install it](docs/architecture-hub.md). It is in development, and the text below describes version 3.

## In one minute

A customer reports a wrong screen. The ticket says which version was running. The archive holds three decisions about that screen. Which one should the app have followed?

The newest document is a tempting answer, and it can be wrong. A decision is approved on one day and counts from another. In the sample year of this repository, the newest approved decision was not in force on 76 of 365 days, and two of five releases went out inside such a gap.

ADR Hub keeps both dates, links each decision to the one that it replaces, and answers for a day or for a release. A wider reach asks for more proof, and a second person always approves.

![Three versions of one rule over a year, with the gaps between approval and effect](docs/img/timeline.svg)

## Run it

You need Python 3.12 or newer. There is no account, no container and no cloud.

```sh
git clone https://github.com/sophie-pyxis/adr_hub.git && cd adr_hub
make up                  # without make, also on Windows: python tasks.py up
```

The first run installs the locked packages, creates a sample year and prints three access keys, once. Open <http://127.0.0.1:8000> and paste one of them. The page speaks English and Portuguese. If port 8000 is taken: `python tasks.py up --port 8124`.

| Command | What it does |
|---|---|
| `python tasks.py test` | Runs all tests, without the internet |
| `python tasks.py lint` | Checks style, types and that every line has an explanation |
| `python tasks.py demo` | Measures the results below again |
| `python tasks.py docs` | Draws the figures and builds both pages |
| `python tasks.py verify` | Checks the seals of the history |
| `python tasks.py key bia approver` | Gives one person a new key |

Propose a decision with the key of an author:

```sh
curl http://127.0.0.1:8000/records -H "x-api-key: $KEY" -H "content-type: application/json" \
  -d '{"level": 1, "title": "Name branches after the ticket", "sections": {"context": "Nobody finds old work.", "decision": "The name starts with the ticket.", "consequences": "Every branch needs a ticket."}}'
```

## The life of a decision

![Proposed, approved, in force and superseded, with the date between approval and effect](docs/img/states.svg)

## How much to write

The level is the reach of a decision. A wider reach asks for more proof.

![Five levels: from three sections inside one team to six sections and linked evidence for the whole organisation](docs/img/levels.svg)

New to decision records? The [decision guide](docs/decision-guide.md) helps you pick the level, the approver and the words, and has one page to copy. The [review guide](docs/review-guide.md) is for the person who prepares the meeting.

## Results

Every number comes from `python tasks.py demo`, which writes [docs/results.json](docs/results.json). A test compares this table with that file.

| Measure | Result |
|---|---|
| Days on which the newest approved decision was not in force | 76 of 365 |
| Releases deployed inside such a gap | 2 of 5 |
| Words with accents found, version 2 | 0 of 10 |
| Words with accents found, version 3 | 10 of 10 |
| Attempts to change the past accepted, version 2 | 7 of 9 |
| Attempts to change the past accepted, version 3 | 0 of 9 |
| Different numbers for parallel proposals | 200 of 200 |

Speed depends on the computer. On an Apple M4 with 10,000 accepted decisions, a search for two words took 2.3 ms, one record 0.5 ms and the list of 10,000 decisions in force 16 ms (`python -m adr_hub.demo volume` inside the environment).

## Decisions

| ADR | Decision | Why |
|---|---|---|
| [0001](docs/adr/0001-rules-in-the-domain.md) | Rules are data in one module. | They can be read without the API. |
| [0002](docs/adr/0002-second-person.md) | Nobody accepts their own record. | A decision needs a second look. |
| [0003](docs/adr/0003-database-numbers.md) | The database gives the number. | Counting rows gives one number twice. |
| [0004](docs/adr/0004-sqlite-first.md) | SQLite until it hurts. | One file, and no server to run. |
| [0005](docs/adr/0005-status-from-history.md) | Status is read from the history. | A stored status can disagree with it. |
| [0006](docs/adr/0006-readers-never-wait.md) | Readers never wait. | A slow writer must not stop the readers. |
| [0007](docs/adr/0007-search-without-accents.md) | Search ignores accents. | People type one word in many ways. |
| [0008](docs/adr/0008-two-dates.md) | Approval and effect are two dates. | The newest document is not always the rule. |
| [0009](docs/adr/0009-local-keys.md) | Keys are shown once and stored as hashes. | A copied file must not open the door. |
| [0010](docs/adr/0010-sealed-history.md) | Each event seals the ones before. | Triggers stop code, not people with the file. |
| [0011](docs/adr/0011-decisions-as-twins.md) | A decision lives in its repository and in the hub. | Files are where people edit; the hub is where people ask. |
| [0012](docs/adr/0012-postgres-for-the-hub.md) | The hub of version 4 uses Postgres. | Many agents write at the same time. |
| [0013](docs/adr/0013-the-person-decides.md) | Agents infer; a person decides in the conversation. | A model must not approve its own work. |
| [0014](docs/adr/0014-never-more-certain-than-the-evidence.md) | No answer is more certain than what was seen. | A green light on partial data is a guess. |
| [0015](docs/adr/0015-knowledge-is-not-a-decision.md) | Knowledge has sources and a date, and binds nobody. | Laws and products change. |
| [0016](docs/adr/0016-two-readers-two-languages.md) | LLMs read dense English; people read their own language. | A token costs, and a person needs full sentences. |
| [0017](docs/adr/0017-the-person-chooses-where-it-runs.md) | The person chooses where the hub runs. | Budgets and limits differ. |

## Version 4: used by LLMs first

In development, in [src/architecture_hub](src/architecture_hub). Version 3, described above, still runs as before.

| Part | What it does |
|---|---|
| Twins | Each decision is one file in its repository and one record in the hub, with one identity. |
| Pulse | At the start of a session, your LLM brings at most five questions that really need you. |
| Scope | A decision counts everywhere, in an area, a project, a repository or a path, for some disciplines or for all. |
| Differences | A scan compares all code with the rules and shows each difference, with the decision beside it. |
| Knowledge | 1,029 items with 3,003 sources inform the agents. Each says when to look again. |
| Principal architects | Every agent works as a principal architect of one kind, and searches laws, standards, theses and papers. |
| Two languages | The first question is your language. LLMs get a dense notation instead. |
| Where it runs | On your computer (Windows, macOS or Linux), in any cloud on a free or cheap plan, or in the cloud of a company. You choose. |

Start here: [Architecture hub](docs/architecture-hub.md). What it does not do yet is in the same document.

## Limits

- Keys are fine for one team on one computer. A company needs single sign-on and HTTPS.
- Seals show a change; they do not prevent it. A file rewritten as a whole is found only with a seal kept elsewhere.
- A decision has no field for system or channel. If two rules cover one subject, the hub shows both.
- Search finds the start of words, not the middle, and it knows no synonyms.
- One writer at a time, on one computer. This mode of SQLite does not work on a network drive.
- History cannot be erased, so keep personal data out of the texts.
- The bank, the people and the decisions are invented. The counts show the mechanism, not a market average.
- This version does not read a file from version 2. It refuses the file and leaves it untouched.
- Each push runs the tests on Linux, macOS and Windows. Alpine and Windows on ARM were not tried.

## Reading order of the code

1. [domain.py](src/adr_hub/domain.py): the rules, as data.
2. [store.py](src/adr_hub/store.py): facts that only grow, and views that read them.
3. [service.py](src/adr_hub/service.py): one transaction per use case.
4. [text.py](src/adr_hub/text.py) and [sky.py](src/adr_hub/sky.py): safe search, and the place of each star.
5. [api.py](src/adr_hub/api.py) and [access.py](src/adr_hub/access.py): the border.
6. [test_concurrency.py](tests/test_concurrency.py): how to force a race instead of hoping for one.

## Study it

| Document | For |
|---|---|
| [Decision guide](docs/decision-guide.md) | Which level, who approves, what to write |
| [Review guide](docs/review-guide.md) | Agenda, disagreement, exceptions and what to measure |
| [Base books](docs/books.md) | Eight books: which pages for which question, and where the hub disagrees |
| [Architecture](docs/architecture.md) | Views by reader, quality attributes with evidence |
| [Decisions](docs/adr) | Context, options refused and the sign that it is time to change |
| [Mentoring guide](docs/mentoring.md) | Questions for senior, principal engineer and principal architect, and the same ideas in other repositories |
| [Sources](docs/references.md) | Papers, a thesis, books, standards and official documentation |
| [Article in Portuguese](https://dev.to/sophie-pyxis/architecture-repository-no-togaf-encontre-a-decisao-que-vale-para-a-versao-em-producao-1k3m) | The question behind this project, on an invented bank |

<!-- portfolio:bottom -->
<img src="https://raw.githubusercontent.com/sophie-pyxis/sophie-pyxis/main/assets/house/divider.svg" width="100%" alt="">

## More from this portfolio

<table><tr>
<td width="33%" valign="top"><a href="https://github.com/sophie-pyxis/sopa-ontology-graph"><img src="https://raw.githubusercontent.com/sophie-pyxis/sopa-ontology-graph/main/docs/img/hero.svg" width="100%" alt="At night by a harbour, papers fall into a glowing pot of letter soup, and the steam becomes a constellation of linked facts"></a><br><b><a href="https://github.com/sophie-pyxis/sopa-ontology-graph">SOPA Ontology Graph</a></b></td>
<td width="33%" valign="top"><a href="https://github.com/sophie-pyxis/azure-architecture-reference"><img src="https://raw.githubusercontent.com/sophie-pyxis/azure-architecture-reference/main/docs/img/hero.svg" width="100%" alt="Four floating islands, one per architecture; the harbour goes dark and comes back"></a><br><b><a href="https://github.com/sophie-pyxis/azure-architecture-reference">Azure reference architectures</a></b></td>
<td width="33%" valign="top"><a href="https://github.com/sophie-pyxis/sopa-architecture-formation"><img src="https://raw.githubusercontent.com/sophie-pyxis/sopa-architecture-formation/main/assets/img/trilha.svg" width="100%" alt="A coloured ring with one arc for each of nine career steps, and a staircase from Intern to Director"></a><br><b><a href="https://github.com/sophie-pyxis/sopa-architecture-formation">Sopa Architecture Formation</a></b></td>
</tr></table>

[All projects](https://github.com/sophie-pyxis#featured-projects) · [Website](https://sophie-pyxis.github.io/) · [LinkedIn](https://www.linkedin.com/in/sophie-pyxis/) · [Articles](https://dev.to/sophie-pyxis)
<!-- /portfolio:bottom -->

## Licence and credits

[MIT](LICENSE). The icons have [their own notices](THIRD-PARTY-NOTICES.md). Written by Sophie Pyxis. The bank, the people and the decisions of the sample are invented.
