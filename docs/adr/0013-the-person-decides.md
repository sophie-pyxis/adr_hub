**English** | [Português](../pt-BR/adr/0013-the-person-decides.md)

# 0013: Agents infer, and a person decides in the conversation

**Status:** accepted for version 4 | **Architect:** Sophie Pyxis

## Context

Language models read decisions fast and are sometimes wrong. A screen full of approvals is not read. A model must not approve its own work.

## Decision

The front door is MCP. What a model proposes is an inference: it is counted and never shown as a fact until another agent has checked the passage or a person has confirmed it. A question reaches the person inside their own conversation, at most five at a time, after a comparison with their own memory. Screens only show.

## Options refused

- Approve in a web screen: one more place to visit, and a way to write that must be protected.
- Trust a score of confidence: a number from the same model that made the mistake.

## Consequences

- Each answer is kept with who, when, on what basis and which revision was seen, and it is not asked again while nothing changed.
- The protocol does not prove that a human answered. Levels 4 and 5 also need a code that only the screen of the person shows.
- An agent that controls the browser of the person could still read that code.

## Time to change when

Clients can prove that a person answered.
