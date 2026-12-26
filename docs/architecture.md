# Architecture: ADR Hub

## Who reads what

Organised as ISO/IEC/IEEE 42010 suggests: a reader, their concern and the view that answers it.

| Reader | Concern | View |
|---|---|---|
| Auditor | Who decided, when and why? | Life of a decision |
| Architect | What must I write? | More reach, more proof |
| Approver | When can I say yes? | Accepting a level 4 decision |
| Developer | Where do I change a rule? | Inside the service |

### Inside the service

![Rules sit in the middle and know nothing about HTTP or SQL](img/parts.svg)

## Quality attributes

Names from ISO/IEC 25010. An attribute without evidence is a wish.

| Attribute | How the design gives it | Evidence |
|---|---|---|
| Accountability | Append-only history, person from the key | `test_the_audit_trail_cannot_be_changed` |
| Security | Keys compared in constant time, three roles | `test_keys_and_roles` |
| Reliability | One transaction per change | `test_parallel_requests_get_different_numbers` |
| Maintainability | Rules apart from HTTP and SQL | `src/adr_hub/domain.py` |

## Where it sits in an enterprise method

| Document | TOGAF ADM phase |
|---|---|
| README, *In one minute* | A, Architecture Vision |
| Views above | B, C and D, Business, Information Systems and Technology |
| Decision records | E, Opportunities and Solutions |
| CI and tests | G, Implementation Governance |

