**English** | [Português](../pt-BR/adr/0002-second-person.md)

# 0002: Nobody accepts their own record

**Status:** accepted | **Architect:** Sophie Pyxis

## Context

With one role, an author could propose and accept. In version 2, one person could also write a new rule and retire the old one, and rejected evidence still counted.

## Decision

The person comes from the access key, never from the body. The author cannot accept. The author of a replacement cannot retire the old record. From level 4, linked evidence that still stands is required.

## Options refused

- Trust the `author` field in the request: anyone could sign as another.
- Names with capitals: "Ana" could approve the text of "ana".

## Consequences

- A team of one cannot accept its own decisions.

## Time to change when

Approval needs two people, or a named board, for some levels.
