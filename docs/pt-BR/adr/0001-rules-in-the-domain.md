[English](../../adr/0001-rules-in-the-domain.md) | **Português**

# 0001: As regras são dados em um só módulo

**Estado:** aceita | **Arquiteta:** Sophie Pyxis

## Contexto

As regras estavam espalhadas por rotas, modelos, templates e um motor de expressões.

## Decisão

Manter níveis, seções e transições em `domain.py`, sem HTTP e sem banco de dados.

## Opções recusadas

- Regras escritas pelos usuários como expressões: flexíveis, difíceis de testar e um risco de segurança.

## Consequências

- Uma mudança de política é um commit com revisão.
- As regras podem ser testadas sem servidor e sem arquivo.

## Hora de mudar quando

Dois times precisam de regras diferentes ao mesmo tempo.
