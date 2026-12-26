[English](../../adr/0006-readers-never-wait.md) | **Português**

# 0006: Quem lê nunca espera

**Estado:** aceita; substitui a regra sobre cópia da [0004](0004-sqlite-first.md) | **Arquiteta:** Sophie Pyxis

## Contexto

Na versão 2, toda leitura obtinha a trava de escrita. Enquanto uma pessoa escrevia, as outras esperavam dez segundos e recebiam um erro 500, inclusive na verificação de saúde.

## Decisão

Usar o write-ahead log do SQLite (WAL). As leituras abrem uma fotografia dos dados, sem trava. Uma escrita que espera mais de cinco segundos recebe a resposta 503 e pode ser repetida.

## Opções recusadas

- Um cache na frente do arquivo: uma segunda verdade para manter atualizada.

## Consequências

- Copiar o arquivo à mão deixou de ser seguro, porque as mudanças recentes ficam em um segundo arquivo. Use `python -m adr_hub backup copia.db`.
- O arquivo precisa estar em um disco local.

## Hora de mudar quando

Os dados precisam ficar em uma unidade de rede.
