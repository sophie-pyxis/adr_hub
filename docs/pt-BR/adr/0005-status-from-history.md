[English](../../adr/0005-status-from-history.md) | **Português**

# 0005: O estado é lido do histórico

**Estado:** aceita | **Arquiteta:** Sophie Pyxis

## Contexto

A versão 2 guardava o estado no registro e o histórico em outra tabela. O texto de uma decisão, o estado e as ligações podiam mudar sem um evento: 7 de 9 tentativas diretas funcionaram.

## Decisão

Registros e eventos só crescem. Estado, período e grafo são views SQL sobre os eventos. Cada tabela recusa UPDATE, DELETE e também REPLACE, que remove uma linha sem acionar o gatilho de exclusão.

## Opções recusadas

- Uma coluna de estado com um gatilho: duas fontes para um fato.
- Um framework de event sourcing: aqui bastam duas views.

## Consequências

- Substituir uma decisão acrescenta um evento e não edita nada.
- Uma correção é um registro novo. O texto antigo fica, com o seu erro.

## Hora de mudar quando

Ler o estado de todos os registros demora mais do que as pessoas aceitam.
