**English** | [Português](../pt-BR/adr/0011-decisions-as-twins.md)

# 0011: Each decision lives in its repository and in the hub

**Status:** accepted for version 4 | **Architect:** Sophie Pyxis

## Context

Decisions are written where the code is, and nobody finds them there. A hub that keeps its own copy goes out of date. In 9 public repositories of the author, 74 decisions had no identity that a program could follow.

## Decision

The file and the hub hold the same decision as twins. The identity is a hash of the first commit and the first path, written in the file as one line that does not show. A change on one side reaches the other. If both sides changed, a person chooses, and both texts stay in the history.

## Options refused

- The hub as the only place: people edit files anyway, and the review of code happens there.
- The files as the only place: who confirmed, on what basis and when has no home.

## Consequences

- On copies of the 9 repositories, 148 files received exactly one line each, and the tests of this repository still passed.
- A repository that grew out of another has the same first commit. The hub compares their addresses to tell them apart.
- The hub commits on its own branch. It never pushes and never merges.

## Time to change when

Teams keep decisions in a tool that is not a Git repository.
