[English](../../adr/0012-postgres-for-the-hub.md) | **Português**

# 0012: O hub guarda o grafo no Postgres

**Estado:** aceita para a versão 4 | **Arquiteta:** Sophie Pyxis

## Contexto

Vários agentes e pessoas escrevem ao mesmo tempo, e o grafo precisa recusar um ciclo também nesse caso. A [0004](0004-sqlite-first.md) dizia que o SQLite basta até doer.

## Decisão

Usar um só Postgres para decisões, ligações, histórico e conhecimento. O programa acha o Postgres que o sistema instalou e inicia um servidor próprio: no macOS e no Linux, em um socket dentro de uma pasta privada, sem porta de rede; no Windows, em uma porta que só este computador alcança, com senha. Gatilhos mantêm o histórico só crescendo e recusam ciclos sob uma trava.

## Opções recusadas

- SQLite com um escritor: os agentes esperariam uns pelos outros.
- Um banco de grafos e um banco vetorial ao lado: três bancos para manter em dia em um computador.

## Consequências

- O Postgres precisa estar instalado, pelo pacote oficial de cada sistema. Um pacote pequeno que traz o Postgres dentro do Python pouparia esse passo, e traria programas de um mantenedor que ninguém aqui conhece.
- Oito pares de ligações opostas, cada par escrito no mesmo instante, sempre deixaram uma ligação e uma recusa.
- A versão 3 continua no SQLite, e a 0004 ainda vale nela.

## Hora de mudar quando

O grafo não cabe mais na memória de um computador.
