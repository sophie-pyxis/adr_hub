[English](../../adr/0003-database-numbers.md) | **Português**

# 0003: O banco de dados dá o número

**Estado:** aceita | **Arquiteta:** Sophie Pyxis

## Contexto

Os números vinham da contagem de linhas, então dois pedidos ao mesmo tempo podiam colidir.

## Decisão

Manter uma sequência por prefixo e obter antes a trava de escrita com `BEGIN IMMEDIATE`. O número, o registro, o texto de busca e o evento dividem uma transação.

## Opções recusadas

- Repetir em caso de conflito: funciona, e esconde a causa.
- Identificadores aleatórios: nunca colidem, e ninguém consegue citá-los em uma reunião.

## Consequências

- A sobreposição é forçada em `test_a_second_request_waits_for_the_first_number`, e `test_counting_rows_repeats_a_number` mostra que a mesma ordem quebra o jeito antigo.
- Uma escrita por vez, o que basta para algumas decisões por dia.

## Hora de mudar quando

Respostas 503 aparecem no uso normal.
