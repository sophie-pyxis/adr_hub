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

## Sources

- Jansen, A. and Bosch, J. (2005). Software architecture as a set of architectural design decisions. *WICSA 2005*. [Link](https://doi.org/10.1109/WICSA.2005.61)
- Zimmermann, O. (2009). *An architectural decision modeling framework for service-oriented architecture design*. PhD thesis, University of Stuttgart. [Link](https://elib.uni-stuttgart.de/items/20cb62fd-ce2d-4c3f-b5a7-b5fbfd14f967)
