**English** | [Português](../pt-BR/adr/0009-local-keys.md)

# 0009: Keys are shown once and stored as hashes

**Status:** accepted | **Architect:** Sophie Pyxis

## Context

Version 2 read the keys from an environment variable in plain text, and the example of the README worked as a real key.

## Decision

The first run creates one random key of 256 bits per person, prints it once and stores its SHA-256 in `var/`, which Git ignores and only the owner can read. A new key ends the old one at once.

## Options refused

- A slow password hash: needed for words that people choose, not for 256 random bits.
- Login with a session: more code, and no gain on one computer.

## Consequences

- A lost key cannot be shown again. Make a new one with `python tasks.py key bia approver`.
- Windows ignores the file mode, so the rights of the folder count there.

## Time to change when

People outside one computer need access. Then use the single sign-on of the company.
