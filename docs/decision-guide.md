**English** | [Português](pt-BR/decision-guide.md)

# Decision guide: which level, who approves, what to write

For the person who has to write a decision today. The rules come from [domain.py](../src/adr_hub/domain.py); the advice around them comes from practice and from [the base books](books.md).

![Five levels: from three sections inside one team to six sections and linked evidence for the whole organisation](img/levels.svg)

## 1. Does it need a record?

Write one when at least one answer is yes:

- Will another team notice the change?
- Is it expensive or slow to undo?
- Does it change cost, security or personal data?
- Did somebody already ask twice why it is like this?

If all answers are no, a comment in the code is enough. When in doubt, a level 1 record takes three short sections. In six months nobody will remember why.

## 2. Pick the level by its reach

| Level | How far it reaches | Example | A good approver |
|---|---|---|---|
| 1 | One team, one part | How to name branches | Another engineer of the team |
| 2 | One repository or system | How two modules talk | The tech lead |
| 3 | Several teams | One way to sign in | An architect from another team |
| 4 | A business area | A new cloud provider for payments | An architect and the owner of the budget |
| 5 | The whole organisation | Personal data stays in the country | Architecture, business and legal together |

- Take the widest true answer. Between two levels, take the higher one.
- **The level is not a rank of importance.** It says how much proof is due, and who has a right to be heard.
- The column "a good approver" is advice. Version 3 of the hub asks for one approver who is not the author, at every level. If your company wants two, both write their reason, and the second one accepts.
- In version 4 the level follows from the scope: a path is 1, a repository 2, a project 3, an area 4 and everything 5. There, a second person is required from level 4.

Agree the limits before you need them: above which cost, and for which risks, an architect may not decide alone. Richards and Ford give the same advice, with cost, effect on other teams and security as the three tests (p. 287-288).

## 3. Fill the sections

| Section | From level | A good answer | A sign of trouble |
|---|---|---|---|
| Context | 1 | What forces a choice now, with a number | "To modernise the platform" |
| Decision | 1 | One sentence with a verb: "We store X in Y" | "We should probably consider" |
| Consequences | 1 | Also what gets worse | Only good news |
| Options | 3 | At least two, each with the reason it lost | One real option and one nobody wanted |
| Cost | 4 | Three years, with people included | The price of the licence only |
| Privacy | 4 | Whose data, where, who reads it, for how long | "Handled securely" |

From level 4 the hub also asks for **evidence**: a test, a measure or an audit, as a record of its own. Rejected evidence does not count.

Three habits help more than a longer text:

1. **Say why, not only what.** People can read what from the code.
2. **Give the business reason too.** If no cost, time, risk or user gains anything, ask whether the decision is needed at all.
3. **Name the sign that it is time to change.** Every [decision of this repository](adr) ends with one.

## 4. Ask before you decide

For level 3 and above, open a question first, with kind `rfc`. Put the closing date in its text. A question without a date stays open for ever.

```sh
curl http://127.0.0.1:8000/records -H "x-api-key: $KEY" -H "content-type: application/json" \
  -d '{"kind": "rfc", "title": "One way to sign in?", "sections": {"context": "Three teams wrote three. Comments until 15 February 2027."}}'
```

When it closes, write the decision and relate the two records.

## 5. Approve it, with a start date

Another person accepts it and says from when it counts: today or later, never the past. Use the number that your proposal received. Approval and effect are two dates: see [decision 0008](adr/0008-two-dates.md).

```sh
curl http://127.0.0.1:8000/records/ADR-L3-0004/decision -H "x-api-key: $APPROVER_KEY" -H "content-type: application/json" \
  -d '{"status": "accepted", "reason": "Two teams tried it for a month.", "effective_from": "2027-03-01T00:00:00Z"}'
```

Then tell the people it touches, and only them. The message carries the link. The text of the decision stays in one place.

## 6. Change it without rewriting it

An accepted record is never edited. Write a new one, get it accepted, and let it replace the old one. The old one still answers for its own days. A lower level cannot replace a higher one.

**An exception** is a decision too, with an end date in its text. Without an end date it is a change of the rule, so propose that change.

## One page to copy

```text
Title: a verb and an object
Level: 1 2 3 4 5, because it reaches ...
Context: today ..., and by ... we must choose because ...
Decision: we ...
Consequences: better ...; worse ...; the risk we accept is ...
Options (3+): A lost because ...; B lost because ...
Cost (4+): ... in three years, people included
Privacy (4+): whose data ..., where ..., who reads ..., until ...
Evidence (4+): EVIDENCE-...
Time to change when: ...
```

Next: [run a review](review-guide.md) or [see where the advice comes from](books.md).
