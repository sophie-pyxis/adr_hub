[English](../../adr/0007-search-without-accents.md) | **Português**

# 0007: A busca ignora acentos

**Estado:** aceita | **Arquiteta:** Sophie Pyxis

## Contexto

As seções eram guardadas com escapes de JSON, então uma palavra com acento nunca era encontrada. Os nomes dos campos faziam parte do texto, então "consequences" encontrava todas as decisões.

## Decisão

Guardar letras como letras. Indexar os textos com FTS5, tokenizador `unicode61` e `remove_diacritics 2`. Colocar cada palavra da pessoa entre aspas, para que nada seja um operador. Conferir no início se este Python tem FTS5 e explicar o que instalar se não tiver.

## Opções recusadas

- Só `ensure_ascii=False`: conserta "façade" e ainda perde "FAÇADE" e "facade".
- Um servidor de busca: mais um processo para algumas centenas de textos.
- Vetores para busca por significado: úteis para sinônimos, e um resultado que ninguém explica em uma auditoria.

## Consequências

- Uma palavra encontra suas formas mais longas, mas não um pedaço do meio.
- As versões do Python 3.12 e 3.15 para Windows e macOS incluem FTS5; os arquivos de compilação foram lidos. No Linux, depende do sistema.

## Hora de mudar quando

As pessoas pedem sinônimos, ou buscam em uma língua sem espaços entre as palavras.
