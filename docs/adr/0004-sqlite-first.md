# 0004: SQLite until it hurts

**Status:** accepted | **Architect:** Sophie Pyxis

## Context

The volume is a few decisions a week.

## Decision

Use SQLite from the standard library. Triggers refuse changes to the history.

## Options refused

- PostgreSQL from the start: needed with several API instances.

## Consequences

- Backup is copying one file.
- Someone with access to the file can still replace it, so protect the disk.
