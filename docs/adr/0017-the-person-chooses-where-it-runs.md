**English** | [Português](../pt-BR/adr/0017-the-person-chooses-where-it-runs.md)

# 0017: The person chooses where the hub runs, from ways that are ready

**Status:** accepted for version 4 | **Architect:** Sophie Pyxis

## Context

People differ in what they may spend and in what binds them. A default cloud would be wrong for most of them, and a blank page helps nobody.

## Decision

Ask first for one of three forms: this computer, any cloud on a free or cheap plan, or the cloud of a company. On this computer nothing else is asked. For the others, ask for the budget, the users, the limits and the environments. Show every ready way: those that fit first, the cheapest first, and the reason against each of the others. The person chooses. The hub then writes the files and creates nothing. Git stays on the computers that have the folders, so a hosted hub needs no access to code.

## Options refused

- Choose the provider for the person: it hides the price and the lock-in.
- Give the hosted hub access to the repositories: one stolen key would open all of them.

## Consequences

- Who has no preference sees the free ways first: this computer, or one free database for a team.
- Prices and limits were read on official pages on 27 December 2026, and they change.
- The files were checked for form only. They were not run on a real cloud yet.
- A company gets files for any Kubernetes, a login by signed token, and an image that cannot jump an environment. It still lacks roles inside the hub.

## Time to change when

Most people choose the same way, or one of the free plans ends.
