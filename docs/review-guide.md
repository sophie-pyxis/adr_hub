**English** | [Português](pt-BR/review-guide.md)

# Review guide: decide together without slowing the teams

For the person who prepares the architecture review. It works for three people as well as for a formal board.

![A review in five steps, each with what the hub gives: open proposals, what is in force, the options, a start date and the history](img/review.svg)

## Who comes

| Role | Why | When |
|---|---|---|
| Facilitator | Agenda, time, notes. Does not defend a proposal in this meeting | Always |
| Author | Presents in five minutes | For their record |
| Approver | Accepts or refuses, with a reason. Never the author | Always |
| Engineering and operations | Say what it costs to build and to run | Always |
| Business owner | Speaks for budget and users | From level 4 |
| Security, privacy or legal | Speak for the risk | When data, access or law is touched, and at level 5 |

If the facilitator wrote the record, somebody else leads that item.

## The rhythm

| When | What | In the hub |
|---|---|---|
| One week before | Send the agenda. Nobody reads a record for the first time in the room | `GET /records?status=proposed` |
| First 10 minutes | What was decided last time, and what happened since | `GET /in-force` |
| 30 to 40 minutes | Each record: 5 minutes to present, 10 to compare the options, then the decision | `GET /records/{number}` |
| 15 minutes | Open risks, and evidence that is still missing | `GET /records?text=...` |
| Last 10 minutes | Read each decision aloud, with its start date | `POST /records/{number}/decision` |
| Within 24 hours | Notes with the links, owner and date of each action | `GET /records/{number}/markdown` |

Every two weeks is a good start. Cancel the meeting when nothing is open.

**Levels 1 and 2 do not come here.** The team decides, and a second person of the team accepts. A board that reads everything becomes the reason to avoid the board.

## When people do not agree

1. **Write both options with the same care.** The person who prefers the other one checks the text.
2. **Agree the criterion before the winner:** cost, time, risk or freedom for the teams.
3. **Ask for the price of the favourite.** An option without a disadvantage was not studied enough.
4. **No agreement?** Ask for one missing piece of evidence, name who brings it and set the date. Then decide on that date.
5. **Overruled?** The refused option and its reason stay in the record. That is the fair answer to "I told you so", for both sides.

What sounds technical is sometimes about something else: a team that fears to lose its freedom, or two areas with an old conflict. Ask. Do not guess, and do not write the guess down.

## Sentences that help

| Situation | Say |
|---|---|
| "You are blocking us" | "Which part costs you time? Let us fix that part." |
| "This is too small to record" | "Then it is level 1: three short sections, and your team accepts it." |
| Somebody criticises a colleague | "Which rule would have avoided this?" |
| "Just approve it, the deadline is today" | "I can look at it now. The author still cannot accept it. Who is the deputy?" |
| "The architect said so" | "The record says so. It has a reason and a date." |

## Make the right way the easy way

When the third team asks the same question, stop writing answers and build a **golden path**: a template or a working example that already follows the decision.

- Start with one page that lists what teams can use. It may be enough.
- Put the rule inside the template, so that following it costs nothing. In version 4, `adr-hub ci` checks such rules in a build.
- Measure it by voluntary use. Many exceptions mean that the path is wrong before they mean that the teams are.
- Give it an owner. An old template is worse than none.

## Does the review help? Measure this

| Measure | How | A bad sign |
|---|---|---|
| Time to decide | From the proposal to the closing event, by level | Level 3 takes longer than a month |
| Decisions found | Ask a newcomer which rule counted on a given day | They ask a person, not the hub |
| Reversed soon | Replaced within three months | Often: people decide too early |
| Exceptions | Records with an end date, by rule | One rule has most of them: change the rule |

**Do not count records.** A target on their number gives you records, not decisions.

## Limits of this guide

The times and the rhythm come from practice, not from a study. Change them after your third review. What the hub does by itself is in [the architecture](architecture.md); the rest depends on people.

Next: [which level, who approves, what to write](decision-guide.md) or [the books behind this](books.md). For the weekly rhythm, maps and the first 90 days of an architect, see the [guide for architects](https://github.com/sophie-pyxis/sopa-ontology-graph/blob/main/docs/architect-practice.md) of SOPA, my open-source memory for assistants.
