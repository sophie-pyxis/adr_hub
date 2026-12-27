**English** | [Português](../pt-BR/adr/0016-two-readers-two-languages.md)

# 0016: An LLM reads dense English, and a person reads their own language

**Status:** accepted for version 4 | **Architect:** Sophie Pyxis

## Context

The same words cannot serve both readers. An LLM pays for every token, and a person needs full sentences in a language they know.

## Decision

Inside, every tool, legend and answer uses a dense English notation. A person chooses a language on the first visit, before anything else. Questions and screens then use it. Texts are written in English and Portuguese; for another language the LLM translates, and the original stays below the translation.

## Options refused

- One friendly text for both: the LLM would spend more tokens on every call.
- Translate everything by machine inside the hub: nobody would have checked the sentence that a person approves.

## Consequences

- On the 74 decisions of the trial, the notation used 31% fewer tokens than compact JSON with the same facts. On 200 items of knowledge it used 27% fewer.
- Whether an LLM answers as well from the notation as from JSON was not measured yet.
- A test fails when a sentence of the screens has no translation.

## Time to change when

A measured comparison shows that LLMs make more mistakes with the notation.
