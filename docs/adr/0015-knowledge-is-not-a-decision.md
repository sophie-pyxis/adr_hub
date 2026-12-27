**English** | [Português](../pt-BR/adr/0015-knowledge-is-not-a-decision.md)

# 0015: Common knowledge has sources, a date and no authority

**Status:** accepted for version 4 | **Architect:** Sophie Pyxis

## Context

Agents repeat what they learned in training, without a source and without a date. Laws and products change. A good practice is not a decision of this organisation.

## Decision

Keep knowledge apart from decisions. Each item has sources, the day it was checked and the day to look again: 180 days when it rests on law. Every agent works as a principal architect of one kind and must search strong sources: laws, standards, theses, papers, official documentation and articles by the makers. Encyclopedias, forums and open blogs are refused by the program.

## Options refused

- Let the model answer from memory: nobody can check it.
- Store knowledge as decisions: a general practice would bind people who never agreed to it.

## Consequences

- The first pack has 1,029 items and 3,003 sources, in two languages, built from the public course of the author.
- The pack was checked on 26 December 2026. It is not legal advice.
- New research counts only after a second agent has opened its sources.

## Time to change when

Regulators and standards bodies publish their texts in a form that a program can follow.
