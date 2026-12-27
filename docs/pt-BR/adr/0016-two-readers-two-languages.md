[English](../../adr/0016-two-readers-two-languages.md) | **Português**

# 0016: Um LLM lê inglês denso, e uma pessoa lê a própria língua

**Estado:** aceita para a versão 4 | **Arquiteta:** Sophie Pyxis

## Contexto

As mesmas palavras não servem aos dois leitores. Um LLM paga por cada token, e uma pessoa precisa de frases completas em uma língua que conhece.

## Decisão

Por dentro, toda ferramenta, legenda e resposta usa uma notação densa em inglês. A pessoa escolhe a língua na primeira visita, antes de qualquer outra coisa. As perguntas e as telas passam a usá-la. Os textos estão escritos em inglês e português; em outra língua, o LLM traduz, e o original fica abaixo da tradução.

## Opções recusadas

- Um texto amigável para os dois: o LLM gastaria mais tokens em cada chamada.
- Traduzir tudo por máquina dentro do hub: ninguém teria conferido a frase que a pessoa aprova.

## Consequências

- Nas 74 decisões do teste, a notação usou 31% menos tokens que JSON compacto com os mesmos fatos. Em 200 itens de conhecimento, 27% menos.
- Ainda não foi medido se um LLM responde tão bem com a notação quanto com JSON.
- Um teste falha quando uma frase das telas não tem tradução.

## Hora de mudar quando

Uma comparação medida mostrar que os LLMs erram mais com a notação.
