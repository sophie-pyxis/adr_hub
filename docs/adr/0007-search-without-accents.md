**English** | [Português](../pt-BR/adr/0007-search-without-accents.md)

# 0007: Search ignores accents

**Status:** accepted | **Architect:** Sophie Pyxis

## Context

Sections were stored with JSON escapes, so a word with an accent was never found. The names of the fields were part of the text, so "consequences" found every decision.

## Decision

Store letters as letters. Index the texts with FTS5, tokeniser `unicode61` and `remove_diacritics 2`. Put every word of the person inside quotes, so nothing is an operator. Check at the start that this Python has FTS5, and explain what to install if not.

## Options refused

- Only `ensure_ascii=False`: repairs "façade" and still misses "FAÇADE" and "facade".
- A search server: one more process for a few hundred texts.
- Vectors for search by meaning: useful for synonyms, and a result that nobody can explain in an audit.

## Consequences

- A word finds its longer forms, but not a part in its middle.
- The Windows and macOS builds of Python 3.12 and 3.15 include FTS5; their build files were read. On Linux it depends on the system.

## Time to change when

People ask for synonyms, or search in a language without spaces between words.
