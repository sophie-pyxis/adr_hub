# Twins and Pulse (milestone 1a) Implementation Plan

**Goal:** Connect a repository, give each ADR an identity and a digital twin, ask the owner only what is needed, write the answer to the source, and serve all of it through MCP.

**Architecture:** A new package, `src/architecture_hub`, beside version 3. Pure modules read and render text; one module talks to Git, one to Postgres; `hub.py` joins them; `server.py` and `cli.py` are thin borders.

**Tech Stack:** Python 3.12, psycopg 3, Postgres 18, the MCP Python SDK 2.x, pytest.

**Spec:** `docs/superpowers/specs/2026-12-26-architecture-suite-slice-1-design.md`, sections 3.1 to 3.3, 7, 8 and 10.

**Execution:** native, in one session, test first. Commits are local, on the branch `v4`.

## Global Constraints

- No employer or client name, text or data. Nothing is ported from another project in this plan.
- The hub never pushes and never merges. It writes to a repository only after a person's yes.
- An inferred fact is never written to a file and never becomes a precedent.
- A person's open files are never touched in `branch` mode.
- Tests need no network and no cloud account.

## Review Focus

1. An ADR with Windows line ends or no final newline: the identifier is added and no other byte changes.
2. An identifier copied into a second ADR: the later file gets a new identity.
3. A shallow clone: refused with the command that fixes it, because its first commit is not the true one.
4. Two processes that add opposite `child_of` links at once: one is refused.
5. A title or passage that contains instructions or protocol characters: returned as quoted data on one line.

## Files

| File | Responsibility |
|---|---|
| `identity.py` | Hashes: `decision_identity(root, first_path)`, `normalise(text)`, `revision_hash(text, previous)` |
| `adrfile.py` | `parse(text) -> AdrFile`, `stamp(text, marker) -> str`, `Marker` |
| `relations.py` | `stated_relations(status) -> list[Stated]` from free words |
| `gitrepo.py` | `GitRepo`: `root_commit`, `head`, `files`, `read`, `history`, `changed_since`, `commit_files` |
| `discover.py` | `discover(files) -> Discovery(decisions, doubtful)`, editions joined |
| `scope.py` | `Scope`, `Place`, `applies`, `inside`, `level_for` |
| `schema.sql`, `db.py` | Tables, append-only and no-cycle triggers, sealed events |
| `hub.py` | Connect, sync, twin states, links, tree, scope, questions, confirmations, writing |
| `mapfile.py` | `render(...)`, `parse(...)` for `.adr-hub/map` |
| `notation.py` | Compact lines with a token budget |
| `server.py`, `cli.py` | MCP tools and commands |

## Tasks

Each task: failing test, code, passing test, lint, commit.

- [ ] **1. Identity and ADR text.** Same root and path give the same `D-` value; an edit changes only `r-`; the identifier line does not change `r-`; stamping is idempotent and keeps line ends.
- [ ] **2. Stated relations.** All status-line forms found in the published repositories: whole, part, `completes`, passive forms, one replaced by two, and a part without a name, which must become a question.
- [ ] **3. Git and discovery.** 74 decisions with 74 editions; the course repository gives none; shallow clone refused; a moved file keeps its first path.
- [ ] **4. Store.** Sealed events; tampering found; one live parent; cycles refused in parallel; numbering and append-only guarantees.
- [ ] **5. Twins.** All five states; a second sync writes nothing; no edit lost from either side.
- [ ] **6. Scope.** Expected list for a table of files and decisions; level proposed from reach.
- [ ] **7. Questions and confirmations.** At most five at once; no repeat while revisions are unchanged; memory settles scope and links and never a decision; private pointers never reach a file.
- [ ] **8. Writing and map.** `branch` leaves the working folder unchanged; `direct` refuses a dirty folder; the map rebuilds; everyday check reads only changed files.
- [ ] **9. Notation and MCP.** Budget respected; quoted data; an agent key cannot decide; the person's answer is recorded with who, when, basis and revisions seen.
- [ ] **10. Real data.** The nine published repositories, in temporary clones, from connection to written identifiers, with each repository's own tests.
