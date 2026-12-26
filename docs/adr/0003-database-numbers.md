# 0003: The database gives the number

**Status:** accepted | **Architect:** Sophie Pyxis

## Context

Numbers came from counting rows, so two requests at the same time could collide.

## Decision

Keep a sequence per prefix and take the write lock first. The number, the record and the event share one transaction.

## Options refused

- Retry on conflict: works, and hides the cause.

## Consequences

- Tested with 40 parallel requests.
- One write at a time, which is fine for this volume.
