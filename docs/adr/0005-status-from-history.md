**English** | [Português](../pt-BR/adr/0005-status-from-history.md)

# 0005: Status is read from the history

**Status:** accepted | **Architect:** Sophie Pyxis

## Context

Version 2 stored the status in the record and the history in another table. The text of a decision, its status and its links could change without an event: 7 of 9 direct attempts worked.

## Decision

Records and events only grow. Status, period and graph are SQL views over the events. Each table refuses UPDATE, DELETE and also REPLACE, which removes a row without waking a delete trigger.

## Options refused

- A status column with a trigger: two sources for one fact.
- A framework for event sourcing: two views are enough here.

## Consequences

- Superseding a decision adds one event and edits nothing.
- A correction is a new record. The old text stays, with its mistake.

## Time to change when

Reading the state of all records takes longer than people accept.
