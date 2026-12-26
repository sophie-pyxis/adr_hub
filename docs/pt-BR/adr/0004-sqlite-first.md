[English](../../adr/0004-sqlite-first.md) | **Português**

# 0004: SQLite até doer

**Estado:** aceita; a regra sobre cópia foi substituída pela [0006](0006-readers-never-wait.md) | **Arquiteta:** Sophie Pyxis

## Contexto

O volume é de algumas decisões por semana.

## Decisão

Usar o SQLite da biblioteca padrão. Gatilhos recusam mudanças no histórico.

## Opções recusadas

- PostgreSQL desde o início: necessário com várias instâncias da API.

## Consequências

- Não há servidor para instalar, atualizar ou pagar.
- Quem tem o arquivo ainda pode mudá-lo. A decisão [0010](0010-sealed-history.md) torna isso visível.

## Hora de mudar quando

A API precisa de um segundo computador.
