**English** | [Português](../pt-BR/adr/0003-database-numbers.md)

# 0003: The database gives the number

**Status:** accepted | **Architect:** Sophie Pyxis

## Context

Numbers came from counting rows, so two requests at the same time could collide.

## Decision

Keep a sequence per prefix and take the write lock first with `BEGIN IMMEDIATE`. The number, the record, the search text and the event share one transaction.

## Options refused

- Retry on conflict: works, and hides the cause.
- Random identifiers: never collide, and nobody can cite them in a meeting.

## Consequences

- The overlap is forced in `test_a_second_request_waits_for_the_first_number`, and `test_counting_rows_repeats_a_number` shows that the same order breaks the old way.
- One write at a time, which is fine for a few decisions a day.

## Time to change when

Answers 503 appear in normal use.
