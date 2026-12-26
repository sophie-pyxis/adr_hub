[English](../../adr/0010-sealed-history.md) | **Português**

# 0010: Cada evento sela os anteriores

**Estado:** aceita | **Arquiteta:** Sophie Pyxis

## Contexto

Gatilhos param programas. Uma pessoa com o arquivo e uma ferramenta de banco pode removê-los.

## Decisão

Cada evento guarda o SHA-256 do selo anterior, de si mesmo e do seu registro. `python tasks.py verify` recalcula a cadeia e aponta o primeiro evento que não bate.

## Opções recusadas

- Assinaturas com chave privada: a chave ficaria ao lado do arquivo que protege.
- Uma árvore de hashes: provas mais rápidas para milhões de eventos, desnecessária para milhares.

## Consequências

- A verificação lê tudo: 20.000 eventos levaram 0,10 s em um Apple M4.
- Um arquivo refeito desde o primeiro evento tem selos válidos. Guarde o último selo em outro lugar, por exemplo em um chamado.
- As versões publicadas só crescem, mas ficam fora da cadeia.

## Hora de mudar quando

Um auditor pede uma prova que não dependa deste arquivo.
