[English](../../adr/0017-the-person-chooses-where-it-runs.md) | **Português**

# 0017: A pessoa escolhe onde o hub roda, entre caminhos prontos

**Estado:** aceita para a versão 4 | **Arquiteta:** Sophie Pyxis

## Contexto

As pessoas diferem no que podem gastar e no que as limita. Uma nuvem padrão seria errada para a maioria, e uma página em branco não ajuda ninguém.

## Decisão

Perguntar primeiro uma de três formas: este computador, qualquer nuvem em plano grátis ou barato, ou a nuvem de uma empresa. Neste computador, nada mais é perguntado. Nas outras, perguntar o orçamento, quem vai usar, os limites e os ambientes. Mostrar todos os caminhos prontos: primeiro os que servem, do mais barato para o mais caro, e o motivo contra cada um dos outros. A pessoa escolhe. O hub então escreve os arquivos e não cria nada. O Git fica nos computadores que têm as pastas, e assim um hub hospedado não precisa de acesso ao código.

## Opções recusadas

- Escolher o provedor pela pessoa: isso esconde o preço e o aprisionamento.
- Dar ao hub hospedado acesso aos repositórios: uma chave roubada abriria todos.

## Consequências

- Quem não tem preferência vê primeiro os caminhos gratuitos: este computador, ou um banco gratuito para um time.
- Preços e limites foram lidos em páginas oficiais em 27 de dezembro de 2026, e eles mudam.
- Os arquivos foram conferidos só na forma. Ainda não rodaram em uma nuvem real.
- Uma empresa recebe arquivos para qualquer Kubernetes, login por token assinado e uma imagem que não pula ambiente. Ainda faltam papéis dentro do hub.

## Hora de mudar quando

A maioria das pessoas escolher o mesmo caminho, ou um dos planos gratuitos acabar.
