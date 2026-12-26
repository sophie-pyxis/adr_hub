![Records leave a hall of columns, receive a seal and reach the gavel](docs/img/hero.svg)

# ADR Hub

Architecture decisions with rules, owners and a history that the API cannot edit.

> **Open-source project** by Sophie Pyxis, written for my own practice and for mentoring architects. I have 12+ years in data, including research, and have led and hired data teams.

## In one minute

Architecture decisions tend to live in folders that nobody opens. When an auditor or a new architect asks *why do we do it this way?*, the answer is archaeology. ADR Hub is a small REST API that applies the rules: **important decisions need more sections, evidence and a second person**, and every change stays in the history.

### Life of a decision

![A decision is replaced, never erased](docs/img/states.svg)

### More reach, more proof

![The wider the reach, the more a decision must show](docs/img/levels.svg)

## Decisions

| ADR | Decision | Why |
|---|---|---|
| [0001](docs/adr/0001-rules-in-the-domain.md) | Rules are data in one module | They can be read without reading the API |
| [0002](docs/adr/0002-second-person.md) | Nobody accepts their own record | A decision needs a second look |
| [0003](docs/adr/0003-database-numbers.md) | The database gives the number | Counting rows gives two records the same number |
| [0004](docs/adr/0004-sqlite-first.md) | SQLite until it hurts | One file, no server to run |

### Accepting a level 4 decision

![Without evidence and a second person, the answer is no](docs/img/accept.svg)

## Results

Version 2 fixes what blocked version 1: creating a record failed for every type, two teams could receive the same number, and there was no authentication.

| Rule | Proof |
|---|---|
| 40 proposals at the same time get 40 numbers | `test_parallel_requests_get_different_numbers` |
| Nobody accepts their own record | `test_nobody_accepts_their_own_record` |
| Level 4 needs evidence | `test_level_four_needs_evidence` |
| History refuses update and delete | `test_the_audit_trail_cannot_be_changed` |

## Run it

```sh
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
export ADR_HUB_USERS='{"change-me-author-key": {"name": "ana", "role": "author"}, "change-me-approver-key": {"name": "bia", "role": "approver"}}'
uvicorn --factory adr_hub.api:app_from_environment   # docs at http://localhost:8000/docs
pytest
```

## Limits

- API keys are fine for one team. Use single sign-on for a company.
- Version 2 is a rewrite with a smaller API. It does not read databases from version 1.
- It records decisions. The discussion still happens between people.

## Study it

| Document | For |
|---|---|
| [Architecture](docs/architecture.md) | Views by reader, C4 levels and quality attributes |
| [Decisions](docs/adr) | Context, decision, options refused and consequences |
| [Mentoring guide](docs/mentoring.md) | Questions for engineers and architects |
| [Sources](docs/references.md) | Papers, theses, books and standards behind the choices |

## Licence and credits

[MIT](LICENSE). Written by Sophie Pyxis. Work goes straight to `main` in small commits, and CI checks each one.
