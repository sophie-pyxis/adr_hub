# 0002: Nobody accepts their own record

**Status:** accepted | **Architect:** Sophie Pyxis

## Context

With one role, an author could propose and accept.

## Decision

The person comes from the API key, never from the body. The author cannot accept. From level 4, linked evidence is required.

## Options refused

- Trust the `author` field in the request: anyone could sign as another.

## Consequences

- A team of one cannot accept its own decisions.

## Sources

- Tyree, J. and Akerman, A. (2005). Architecture decisions: demystifying architecture. *IEEE Software*, 22(2). [Link](https://doi.org/10.1109/MS.2005.27)
- The Open Group (2022). *The TOGAF Standard, 10th Edition*. [Link](https://www.opengroup.org/togaf)
