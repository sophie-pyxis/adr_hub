[English](../../adr/0011-decisions-as-twins.md) | **Português**

# 0011: Cada decisão mora no repositório e no hub

**Estado:** aceita para a versão 4 | **Arquiteta:** Sophie Pyxis

## Contexto

As decisões são escritas onde está o código, e ninguém as encontra ali. Um hub com cópia própria fica desatualizado. Em 9 repositórios públicos da autora, 74 decisões não tinham identidade que um programa pudesse seguir.

## Decisão

O arquivo e o hub guardam a mesma decisão como gêmeos. A identidade é um hash do primeiro commit e do primeiro caminho, escrito no arquivo em uma linha que não aparece. A mudança de um lado chega ao outro. Se os dois lados mudaram, uma pessoa escolhe, e os dois textos ficam no histórico.

## Opções recusadas

- O hub como único lugar: as pessoas editam os arquivos de qualquer forma, e a revisão do código acontece ali.
- Os arquivos como único lugar: quem confirmou, com que base e quando fica sem casa.

## Consequências

- Em cópias dos 9 repositórios, 148 arquivos receberam exatamente uma linha cada, e os testes deste repositório continuaram passando.
- Um repositório que nasceu de outro tem o mesmo primeiro commit. O hub compara os endereços para distingui-los.
- O hub faz commit em um branch próprio. Nunca faz push nem merge.

## Hora de mudar quando

Os times guardam decisões em uma ferramenta que não é um repositório Git.
