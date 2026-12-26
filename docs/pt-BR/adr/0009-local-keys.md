[English](../../adr/0009-local-keys.md) | **Português**

# 0009: As chaves aparecem uma vez e são guardadas como hash

**Estado:** aceita | **Arquiteta:** Sophie Pyxis

## Contexto

A versão 2 lia as chaves de uma variável de ambiente, em texto aberto, e o exemplo do README funcionava como chave real.

## Decisão

A primeira execução cria uma chave aleatória de 256 bits por pessoa, mostra uma vez e guarda o SHA-256 em `var/`, que o Git ignora e só o dono lê. Uma chave nova encerra a antiga na hora.

## Opções recusadas

- Um hash lento de senha: necessário para palavras que as pessoas escolhem, não para 256 bits aleatórios.
- Login com sessão: mais código, sem ganho em um só computador.

## Consequências

- Uma chave perdida não pode ser mostrada de novo. Crie outra com `python tasks.py key bia approver`.
- O Windows ignora o modo do arquivo, então lá valem os direitos da pasta.

## Hora de mudar quando

Pessoas de fora do computador precisam de acesso. Então use o login único da empresa.
