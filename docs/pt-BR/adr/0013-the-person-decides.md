[English](../../adr/0013-the-person-decides.md) | **Português**

# 0013: Agentes inferem, e uma pessoa decide na conversa

**Estado:** aceita para a versão 4 | **Arquiteta:** Sophie Pyxis

## Contexto

Modelos de linguagem leem decisões depressa e às vezes erram. Uma tela cheia de aprovações não é lida. Um modelo não pode aprovar o próprio trabalho.

## Decisão

A porta de entrada é o MCP. O que um modelo propõe é uma inferência: ela é contada e nunca aparece como fato até outro agente conferir o trecho ou uma pessoa confirmar. A pergunta chega à pessoa dentro da própria conversa, no máximo cinco por vez, depois de uma comparação com a memória dela. As telas só mostram.

## Opções recusadas

- Aprovar em uma tela: mais um lugar para visitar, e um caminho de escrita para proteger.
- Confiar em uma nota de confiança: um número dado pelo mesmo modelo que errou.

## Consequências

- Cada resposta fica guardada com quem, quando, com que base e qual revisão foi vista, e não é pedida de novo enquanto nada muda.
- O protocolo não prova que um humano respondeu. Os níveis 4 e 5 pedem também um código que só a tela da pessoa mostra.
- Um agente que controle o navegador da pessoa ainda poderia ler esse código.

## Hora de mudar quando

Os clientes conseguem provar que uma pessoa respondeu.
