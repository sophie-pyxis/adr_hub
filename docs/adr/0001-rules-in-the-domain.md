**English** | [Português](../pt-BR/adr/0001-rules-in-the-domain.md)

# 0001: Rules are data in one module

**Status:** accepted | **Architect:** Sophie Pyxis

## Context

Rules were spread over routes, models, templates and an expression engine.

## Decision

Keep levels, sections and transitions in `domain.py`, with no HTTP and no database.

## Options refused

- Rules written by users as expressions: flexible, hard to test and a security risk.

## Consequences

- A change of policy is a commit with a review.
- The rules can be tested without a server and without a file.

## Time to change when

Two teams need different rules at the same time.
