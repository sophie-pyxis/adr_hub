[English](../../adr/0002-second-person.md) | **Português**

# 0002: Ninguém aceita o próprio registro

**Estado:** aceita | **Arquiteta:** Sophie Pyxis

## Contexto

Com um só papel, o autor podia propor e aceitar. Na versão 2, uma pessoa também podia escrever a regra nova e aposentar a antiga, e a evidência rejeitada ainda contava.

## Decisão

A pessoa vem da chave de acesso, nunca do corpo do pedido. O autor não pode aceitar. O autor da substituta não pode aposentar o registro antigo. A partir do nível 4, é exigida evidência ligada que ainda se sustente.

## Opções recusadas

- Confiar no campo `author` do pedido: qualquer um poderia assinar por outro.
- Nomes com maiúsculas: "Ana" poderia aprovar o texto de "ana".

## Consequências

- Um time de uma pessoa não consegue aceitar as próprias decisões.

## Hora de mudar quando

A aprovação passa a exigir duas pessoas, ou um comitê, em alguns níveis.
