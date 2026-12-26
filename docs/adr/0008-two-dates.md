**English** | [Português](../pt-BR/adr/0008-two-dates.md)

# 0008: Approval and effect are two dates

**Status:** accepted | **Architect:** Sophie Pyxis

## Context

A decision is approved on one day and counts from another. The newest document looks right and can be wrong: in the sample, on 76 of 365 days.

## Decision

An acceptance carries a start date, today or later. The start is included and the end is not. The end of a decision is the start of its replacement. A question may give two moments: the day of the case, and the day until which the hub's knowledge is used.

## Options refused

- One date column: cannot tell a plan from a rule.
- Start dates in the past: people would seem to have followed a rule that nobody had approved.
- An end date typed by hand: opens days with no rule or with two.

## Consequences

- A release stands for its moment of deployment, so an incident can start from the version.
- If the replacement is recorded after it has started, both rules count until that moment, and the answer shows both.

## Time to change when

Exceptions for one channel or one group become common. Then a decision needs a scope.
