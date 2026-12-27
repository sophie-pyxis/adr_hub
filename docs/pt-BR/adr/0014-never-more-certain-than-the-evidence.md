[English](../../adr/0014-never-more-certain-than-the-evidence.md) | **Português**

# 0014: A resposta nunca é mais certa do que o que foi visto

**Estado:** aceita para a versão 4 | **Arquiteta:** Sophie Pyxis

## Contexto

Um arquivo de infraestrutura declarada diz o que alguém pediu, e não o que existe. Um agente que olhou uma página viu uma parte. Uma luz verde sobre esses dados é um palpite.

## Decisão

As regras são pequenas e rodam sem modelo. Uma checagem responde quebrada, vale, vale como declarado, ou não se sabe. Só um inventário completo e recente permite dizer que vale. As regras aceitas também viajam em um arquivo, e assim um build as roda sem servidor e sem banco.

## Opções recusadas

- Perguntar a um modelo se a infraestrutura segue a decisão: em um estudo com 980 registros, infraestrutura foi o maior grupo de julgamentos errados.
- Uma resposta só, sim ou não: ela esconde o que ninguém olhou.

## Consequências

- Uma mesma regra rodou sobre volumes da AWS e da Magalu Cloud e uma conta de armazenamento do Azure, em arquivos inventados.
- Sem regra em vigor, a tela mostra uma interrogação, e não zero.
- Inventários ao vivo ainda não estão ligados; hoje a melhor resposta é vale como declarado.

## Hora de mudar quando

Um inventário dos sistemas em funcionamento pode ser lido todo dia.
