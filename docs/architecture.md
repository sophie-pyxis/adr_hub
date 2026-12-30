**English** | [Português](pt-BR/architecture.md)

# Architecture

## Who reads what

Organised as ISO/IEC/IEEE 42010 suggests: a reader, their concern and the view that answers it.

| Reader | Concern | View |
|---|---|---|
| Support | Which rule counted when it happened? | [Timeline](img/timeline.svg) |
| Sponsor | Who uses it, and what leaves the computer? | [Context](img/context.svg) |
| Developer | Where do I change a rule? | [Modules](img/containers.svg) |
| Author | What happens to my proposal? | [States](img/states.svg) |
| Author | How much must I write? | [Levels](img/levels.svg) |
| Approver | When can I say yes? | [Decision tree](img/acceptance.svg) |
| Facilitator | What do I bring to the review? | [Review](img/review.svg) |
| Data architect | What is stored, and what is calculated? | [Data model](img/data-model.svg) |
| Auditor | Can somebody change the past? | [Failure and recovery](img/tampering.svg) |

### Modules

![The rules sit in the middle and know nothing about the web or the database](img/containers.svg)

The rules are apart from storage because a policy changes for other reasons than a table, and because an auditor can read one page. Storage is not hidden behind an interface: there is one database, and a second one would be a new decision.

### Data

![Records and events are facts; status and graph are views](img/data-model.svg)

### Two requests at the same moment

![The second request waits for the lock and then receives the next number](img/overlap.svg)

## Quality attributes

An attribute without evidence is a wish.

| Attribute | How the design gives it | Evidence |
|---|---|---|
| Correct answer for a day | Two dates; start included, end not included | `test_every_day_has_one_account_rule`, `test_the_change_happens_in_one_instant` |
| Accountability | Append-only facts, person from the key | `test_the_past_cannot_be_changed`: 0 of 9 attempts accepted |
| Integrity | Each event seals the ones before | `test_an_edited_file_is_noticed`, `test_a_kept_seal_shows_a_shortened_history` |
| Unique numbers | Write lock before the first read | `test_a_second_request_waits_for_the_first_number`, 200 of 200 in parallel |
| Availability of reads | Snapshots without a lock | `test_readers_do_not_wait_for_a_writer` |
| Findability | Index without accents | `test_accented_words_in_sections_are_found`, 10 of 10 words |
| Confidentiality | Three roles, hashes of keys, private files | `test_no_data_without_a_key`, `test_the_disk_keeps_only_hashes` |
| Safe retries | Idempotency key per author | `test_a_retry_creates_one_record` |
| Recovery | One transaction per use case; copy while running | `test_a_failure_half_way_leaves_nothing`, `test_a_backup_is_complete` |

## Where it sits in an enterprise method

The phases are those of the TOGAF Architecture Development Method. The mapping is mine.

| TOGAF ADM phase | What this repository offers |
|---|---|
| Preliminary | Levels and required sections: what must be written, and by whom |
| E and F, solutions and migration | Decisions with options, cost and evidence |
| G, implementation governance | Releases joined to the decisions that counted at deployment |
| H, change management | Replacement with a start date, and the old answer still available |

## What one computer does not reproduce

- **People.** The keys show how roles work. They do not prove who holds a key.
- **Network.** There is no HTTPS, because the server answers only to this computer.
- **Several servers.** One writer at a time is a property of the file, not of the rules.
- **Cost.** Nothing here is billed, so no cost is claimed.

## A path to a shared service

This path is a plan. Nobody has run it.

1. Replace the keys by the single sign-on of the company, and keep the three roles.
2. Move the tables to PostgreSQL. The sequence, the views and the triggers have equivalents there; the search needs another index.
3. Write the last seal every day to storage that the operators of the database cannot change.
4. Let the deployment pipeline call `POST /releases`.
