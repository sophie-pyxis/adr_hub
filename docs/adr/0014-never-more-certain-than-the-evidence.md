**English** | [Português](../pt-BR/adr/0014-never-more-certain-than-the-evidence.md)

# 0014: An answer is never more certain than what was seen

**Status:** accepted for version 4 | **Architect:** Sophie Pyxis

## Context

A file of declared infrastructure says what somebody asked for, and not what exists. An agent that looked at one page saw a part. A green light on such data is a guess.

## Decision

Rules are small and run without a model. A check says broken, holds, holds as declared, or unknown. Only a complete and fresh inventory allows holds. Accepted rules also travel in a file, so a build can run them with no server and no database.

## Options refused

- Ask a model whether the infrastructure follows a decision: in a study of 980 records, infrastructure was the largest group of wrong judgements.
- One answer, yes or no: it hides what nobody looked at.

## Consequences

- One rule ran over volumes of AWS and Magalu Cloud and a storage account of Azure, on invented files.
- Without a rule in force the screen shows a question mark, and not zero.
- Live inventories are not connected yet, so today the best answer is holds as declared.

## Time to change when

An inventory of the running systems can be read every day.
