**English** | [Português](../pt-BR/adr/0006-readers-never-wait.md)

# 0006: Readers never wait

**Status:** accepted; replaces the rule about backup in [0004](0004-sqlite-first.md) | **Architect:** Sophie Pyxis

## Context

In version 2 every read took the write lock. While one person wrote, everybody else waited ten seconds and received an error 500, the health check included.

## Decision

Use the write-ahead log of SQLite (WAL). Reads open a snapshot without a lock. A write that waits more than five seconds gets the answer 503 and may be repeated.

## Options refused

- A cache in front of the file: a second truth to keep fresh.

## Consequences

- Copying the file by hand is no longer safe, because recent changes sit in a second file. Use `python -m adr_hub backup copy.db`.
- The file must be on a local disk.

## Time to change when

The data must live on a network drive.
