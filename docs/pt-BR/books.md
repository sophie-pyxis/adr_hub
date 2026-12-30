[English](../books.md) | **Português**

# Livros de base: o que mudaram aqui, e onde este projeto discorda

Oito livros sustentam os guias deste repositório. Eu os tenho, e cada página citada abaixo foi conferida nos meus exemplares. Está tudo com as minhas palavras. Livro é boa explicação, não prova: os artigos e as normas estão em [Fontes](references.md).

## Se você tem uma noite

Leia o capítulo 19 de *Fundamentals of Software Architecture*. Ele trata de decisões de arquitetura. Depois escreva uma decisão do seu time com o [guia da decisão](decision-guide.md).

## Que livro para que pergunta

| A sua pergunta | Livro | Onde | O que uso dele |
|---|---|---|---|
| O que entra em um registro de decisão? | Richards e Ford (2020), *Fundamentals of Software Architecture* | p. 286-291 | As seções, a ligação entre o registro antigo e o novo, e o motivo antes do detalhe |
| Por que decidimos a mesma coisa de novo? | Richards e Ford (2020) | p. 281-284 | Três maus hábitos: adiar por medo, decidir sem motivo e decidir por e-mail |
| Quando posso decidir sem mais ninguém? | Richards e Ford (2020) | p. 287-288 | Limites escritos: custo, efeito em outros times, segurança |
| Qual é a melhor opção? | Ford, Richards, Sadalage e Dehghani (2022), *Software Architecture: The Hard Parts* | p. 2 | Nenhuma. Procure aquela cujas desvantagens você consegue aceitar |
| Como mostro isso a quem não é de tecnologia? | Ford e coautores (2022) | p. 410-413 | Os poucos cenários que importam para essas pessoas, e uma lista honesta do bom e do ruim |
| Por que guardar toda mudança? | Kleppmann (2017), *Designing Data-Intensive Applications* | p. 460-461 | O estado é a soma de uma sequência de eventos; a contabilidade corrige com uma linha nova |
| Um pedido repetido pode causar dano? | Hohpe e Woolf (2004), *Enterprise Integration Patterns* | p. 528-529 | Quem recebe precisa reconhecer a cópia: a chave de idempotência do hub |
| De que governança uma empresa precisa, e quando? | Ross, Weill e Robertson (2006), *Enterprise Architecture as Strategy* | p. 50-51 e 102-105 | Uma página que gestores consigam discutir, e um caminho formal para permitir exceções |
| O que é um princípio? | The Open Group (2022), *TOGAF Standard, 10th Edition: Introduction and Core Concepts* | seção 3.8 | Poucas regras gerais que raramente mudam: o nível 5 |
| Como faço as pessoas chegarem a um acordo? | Larson (2020), *Staff Engineer* | "Learn to never be wrong" | Primeiro as perguntas, depois a opinião |
| De onde vem uma estratégia? | Larson (2020) | "Writing engineering strategy" | Do que várias decisões escritas têm em comum |
| Precisamos de um time de plataforma? | Skelton e Pais (2019), *Team Topologies* | capítulo 5 | Talvez baste uma página com os serviços que funcionam |

## Onde os livros e este hub discordam

Concordância é fácil de listar. Estas diferenças são mais úteis, porque cada uma é uma escolha.

| O livro diz | O hub faz | Por quê |
|---|---|---|
| Uma pessoa de arquitetura pode aprovar sozinha as decisões pequenas (Richards e Ford, p. 287-288) | A versão 3 pede uma segunda pessoa em todos os níveis. A versão 4 pede a partir do nível 4 | Uma segunda leitura é barata em um time pequeno. Com muitos agentes e uma só pessoa, não é; por isso a versão 4 chegou mais perto do livro |
| Uma proposta muda até ser aceita (p. 286) | Uma proposta nunca muda. Texto novo é registro novo | O histórico precisa mostrar o que as pessoas leram quando concordaram |
| Pedido de comentários é um estado da decisão (p. 287) | É um registro de outro tipo, relacionado à decisão | Uma pergunta pode terminar em duas decisões, ou em nenhuma |
| Um histórico que nunca esquece tem limites: alguns dados precisam ser apagados por motivos legais (Kleppmann, p. 463-464) | O histórico não pode ser apagado | É um limite real. Deixe dados pessoais fora dos textos |
| Padrões pertencem a um estágio de maturidade (Ross e coautores, p. 104-105) | Todos os níveis existem desde o primeiro dia | Você pode usar só os níveis 1 a 3 e deixar o 4 e o 5 para quando alguém precisar |

## Como usar um livro no trabalho

1. Leve uma pergunta desta semana, não o livro inteiro.
2. Leia as páginas. Feche o livro e explique a ideia com um caso do seu time.
3. Procure um caso em que o conselho falha. Se não achar nenhum, você ainda não entendeu.
4. Escreva o que vai fazer diferente como uma decisão de nível 1.

## Edições

As páginas são as impressas destas primeiras edições; edições mais novas podem mudar. Onde o meu exemplar não tem página impressa, cito o capítulo ou a seção. Os links para as páginas oficiais estão em [Fontes](references.md).
