**English** | [Português](../pt-BR/adr/0010-sealed-history.md)

# 0010: Each event seals the ones before

**Status:** accepted | **Architect:** Sophie Pyxis

## Context

Triggers stop programs. A person with the file and a database tool can remove them.

## Decision

Each event stores the SHA-256 of the previous seal, of itself and of its record. `python tasks.py verify` calculates the chain again and names the first event that does not match.

## Options refused

- Signatures with a private key: the key would live beside the file that it protects.
- A tree of hashes: faster proofs for millions of events, not needed for thousands.

## Consequences

- The check reads everything: 20,000 events took 0.10 s on an Apple M4.
- A file rewritten from the first event has valid seals. Keep the last seal in another place, for example in a ticket.
- Releases are append-only, but they are outside the chain.

## Time to change when

An auditor asks for proof that does not depend on this file.
