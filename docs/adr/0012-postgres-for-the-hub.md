**English** | [Português](../pt-BR/adr/0012-postgres-for-the-hub.md)

# 0012: The hub keeps its graph in Postgres

**Status:** accepted for version 4 | **Architect:** Sophie Pyxis

## Context

Several agents and people write at the same time, and the graph must refuse a cycle also then. [0004](0004-sqlite-first.md) said that SQLite is enough until it hurts.

## Decision

Use one Postgres for decisions, links, history and knowledge. The program finds the Postgres that the system installed and starts its own server: on macOS and Linux on a socket in a private folder, with no network port; on Windows on a port that only this computer reaches, with a password. Triggers keep the history append-only and refuse cycles under a lock.

## Options refused

- SQLite with one writer: agents would wait for each other.
- A graph database and a vector database beside it: three stores to keep in step on one computer.

## Consequences

- Postgres must be installed, from the official package of each system. A small package that carries Postgres inside Python would save this step, and would bring programs of a maintainer that nobody here knows.
- Eight pairs of opposite links, each written at the same moment, always left one link and one refusal.
- Version 3 stays on SQLite, and 0004 still holds there.

## Time to change when

The graph no longer fits the memory of one computer.
