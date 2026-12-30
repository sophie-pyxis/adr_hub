**English** | [Português](pt-BR/mentoring.md)

# Mentoring guide

Open the [page](https://sophie-pyxis.github.io/adr_hub/), choose release 1.5.0 and explain the answer aloud. Then take the questions of your level. Answer alone first, and compare with the decision records afterwards.

## Senior engineer

1. **Why does the search for "façade" return nothing in version 2, and why is there no error?**
   Look for: Names the JSON escape, shows it with one line of Python, and says why silence is worse than an error. Mentions capitals and the fields that were searched by accident.

2. **Two requests arrive together. Prove that they cannot receive one number, without running the test a thousand times.**
   Look for: Stops the first request in the middle and watches the second one wait. Also shows that the same order breaks the old code, or the test proves nothing.

3. **The history has a trigger against DELETE. Remove a line of it anyway.**
   Look for: Finds REPLACE, explains why the trigger does not run, and guards every unique rule of the table.

## Principal engineer

1. **Status is a view and not a column. When is that a mistake?**
   Look for: Compares two sources of one fact with the cost of each read, gives a measured limit, and describes a stored copy that can be built again from the events.

2. **The hub grows a hundred times and gets a second server. What breaks first?**
   Look for: The single writer and the local file, before the search. Orders the work, keeps the rules untouched, and says how the seals stay in one sequence.

3. **What do the seals prove, and what do they not prove?**
   Look for: They show an edit, not who did it. A file rewritten from the start passes, unless the last seal is kept elsewhere.

## Principal architect

1. **Release 1.5.0 is under investigation. Which decision do you show, and who confirms it?**
   Look for: Separates approval, effect and deployment. Shows the rule in force on that day, names the approved one that was waiting, and says who owns the answer.

2. **The approver is on holiday and the deadline is today. What should the tool allow?**
   Look for: Keeps the second person, names a deputy in advance, and records the exception with an end date. Does not ask for a button that skips the rule.

3. **A director wants every decision in the tool. What do you leave out, and how do you measure if it helps?**
   Look for: Uses the reach as the limit. Measures if a person from outside finds the right rule for a day, how long it takes and how often help is needed, and not the number of documents.

4. **When does an exception need its own record?**
   Look for: When it has another group, another period or another owner. Explains that this version has no scope field, and what adding it would force on other teams.

5. **A team asks for level 1, and you see level 3. How do you say it?**
   Look for: Asks which other teams will notice, and lets the answer pick the level. Explains that the level shares the decision and does not grade it. Offers help with the options section.

6. **Two directors want opposite solutions and both ask for your support. What do you write?**
   Look for: One record with both options, described with the same care, and a criterion agreed before the winner. Says who decides and by when. Speaks to both with the same words.

7. **Teams stopped bringing decisions to the review. What do you change first?**
   Look for: Counts how long a decision takes and sends levels 1 and 2 back to the teams. Turns the most common answer into a template. Does not add a rule that forces people to come.

## After the questions

Read the pages behind your weakest answer: [Base books](books.md) says which ones. Then practise with a real decision and the [decision guide](decision-guide.md), or lead a review with the [review guide](review-guide.md).

## The same idea in other repositories

Read the two decisions side by side. The idea is the same, and the reasons are not.

| Idea | Here | There |
|---|---|---|
| When it held is not when it was written | [0008](adr/0008-two-dates.md) | [SOPA: two clocks for every fact](https://github.com/sophie-pyxis/sopa-ontology-graph/blob/main/docs/data-schema.md#two-clocks) |
| A machine proposes, a person decides | [0013](adr/0013-the-person-decides.md) | [Star rating: texts in doubt go to a person](https://github.com/sophie-pyxis/case-review-rating-nlp/blob/main/docs/adr/0008-abstain-when-in-doubt.md) |
| A replaced decision stays readable | [0005](adr/0005-status-from-history.md) | [Discount test: a rule replaced by two others](https://github.com/sophie-pyxis/case-promotion-experiment/blob/main/docs/adr/0003-full-price-by-default.md) |
| A check of the record, without a server | [Decision guide](decision-guide.md) | [SOPA: the guide for architects](https://github.com/sophie-pyxis/sopa-ontology-graph/blob/main/docs/architect-practice.md) |

**Compare.** Take one decision of another repository, such as the ones above, and give it a level with the decision guide. Who would approve it in your company?

The free course [Sopa Architecture Formation](https://sophie-pyxis.github.io/sopa-architecture-formation/#casos) lists the lessons that use this repository.
