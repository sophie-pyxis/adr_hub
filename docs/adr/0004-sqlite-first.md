**English** | [Português](../pt-BR/adr/0004-sqlite-first.md)

# 0004: SQLite until it hurts

**Status:** accepted; the rule about backup was replaced by [0006](0006-readers-never-wait.md) | **Architect:** Sophie Pyxis

## Context

The volume is a few decisions a week.

## Decision

Use SQLite from the standard library. Triggers refuse changes to the history.

## Options refused

- PostgreSQL from the start: needed with several API instances.

## Consequences

- There is no server to install, to patch or to pay.
- Someone with the file can still change it. Decision [0010](0010-sealed-history.md) makes that visible.

## Time to change when

The API needs a second computer.
