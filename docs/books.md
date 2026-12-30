**English** | [Português](pt-BR/books.md)

# Base books: what they changed here, and where this project disagrees

Eight books stand behind the guides of this repository. I own them, and each page named below was checked in my copies. Everything is in my own words. A book is a good explanation and not a proof: the papers and standards are in [Sources](references.md).

## If you have one evening

Read chapter 19 of *Fundamentals of Software Architecture*. It is about architecture decisions. Then write one decision of your team with the [decision guide](decision-guide.md).

## Which book for which question

| Your question | Book | Where | What I use from it |
|---|---|---|---|
| What belongs in a decision record? | Richards and Ford (2020), *Fundamentals of Software Architecture* | p. 286-291 | The sections, the link between old and new record, and the reason before the detail |
| Why do we decide the same thing again? | Richards and Ford (2020) | p. 281-284 | Three bad habits: to postpone out of fear, to decide without a reason, and to decide by e-mail |
| When may I decide alone? | Richards and Ford (2020) | p. 287-288 | Written limits: cost, effect on other teams, security |
| Which option is the best one? | Ford, Richards, Sadalage and Dehghani (2022), *Software Architecture: The Hard Parts* | p. 2 | None is. Look for the one whose disadvantages you can live with |
| How do I show it to people outside technology? | Ford and co-authors (2022) | p. 410-413 | The few scenarios that matter to them, and an honest list of good and bad |
| Why keep every change? | Kleppmann (2017), *Designing Data-Intensive Applications* | p. 460-461 | State is what a sequence of events adds up to; an accountant corrects with a new line |
| Can a repeated request do harm? | Hohpe and Woolf (2004), *Enterprise Integration Patterns* | p. 528-529 | The receiver must recognise a copy: the idempotency key of the hub |
| Which governance does a company need, and when? | Ross, Weill and Robertson (2006), *Enterprise Architecture as Strategy* | p. 50-51 and 102-105 | One page that managers can discuss, and a formal way to allow exceptions |
| What is a principle? | The Open Group (2022), *TOGAF Standard, 10th Edition: Introduction and Core Concepts* | section 3.8 | A few general rules that seldom change: level 5 |
| How do I get people to agree? | Larson (2020), *Staff Engineer* | "Learn to never be wrong" | Questions first, opinion later |
| Where does a strategy come from? | Larson (2020) | "Writing engineering strategy" | From what several written decisions have in common |
| Do we need a platform team? | Skelton and Pais (2019), *Team Topologies* | chapter 5 | Perhaps one page with the services that work is enough |

## Where the books and this hub disagree

Agreement is easy to list. These differences are more useful, because each one is a choice.

| The book says | The hub does | Why |
|---|---|---|
| An architect may approve small decisions alone (Richards and Ford, p. 287-288) | Version 3 asks for a second person at every level. Version 4 asks from level 4 | A second reader is cheap in a small team. With many agents and one person it is not, so version 4 moved closer to the book |
| A proposal is changed until it is accepted (p. 286) | A proposal is never changed. A new text is a new record | The history must show what people read when they agreed |
| A request for comments is a status of the decision (p. 287) | It is a record of another kind, related to the decision | One question can end in two decisions, or in none |
| A history that never forgets has limits: some data must be deleted for legal reasons (Kleppmann, p. 463-464) | The history cannot be erased | This is a real limit. Keep personal data out of the texts |
| Standards belong to a stage of maturity (Ross and co-authors, p. 104-105) | Every level exists from the first day | You can use levels 1 to 3 only, and leave 4 and 5 until somebody needs them |

## How to use a book at work

1. Bring one question of this week, not the whole book.
2. Read the pages. Close the book and explain the idea with a case of your team.
3. Look for a case where the advice fails. If you find none, you have not understood it yet.
4. Write what you will do differently as a level 1 decision.

## Editions

The pages are the printed ones of these first editions; newer editions may differ. Where my copy has no printed pages, the chapter or section is named. Links to the official pages are in [Sources](references.md).
