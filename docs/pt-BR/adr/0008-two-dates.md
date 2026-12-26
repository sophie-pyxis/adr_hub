[English](../../adr/0008-two-dates.md) | **Português**

# 0008: Aprovação e vigência são duas datas

**Estado:** aceita | **Arquiteta:** Sophie Pyxis

## Contexto

Uma decisão é aprovada em um dia e vale a partir de outro. O documento mais recente parece certo e pode estar errado: no exemplo, em 76 de 365 dias.

## Decisão

O aceite traz uma data de início, hoje ou depois. O início é incluído e o fim não. O fim de uma decisão é o início da substituta. Uma pergunta pode trazer dois momentos: o dia do caso e o dia até o qual se usa o conhecimento do hub.

## Opções recusadas

- Uma coluna de data: não separa um plano de uma regra.
- Datas de início no passado: pareceria que as pessoas seguiram uma regra que ninguém tinha aprovado.
- Uma data de fim digitada: abre dias sem regra ou com duas.

## Consequências

- Uma versão representa o momento da publicação, então um incidente pode começar por ela.
- Se a substituição for registrada depois de começar, as duas regras valem até esse momento, e a resposta mostra as duas.

## Hora de mudar quando

Exceções para um canal ou um grupo se tornam comuns. Então a decisão precisa de um escopo.
