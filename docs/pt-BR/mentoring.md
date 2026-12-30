[English](../mentoring.md) | **Português**

# Guia de mentoria

Abra a [página](https://sophie-pyxis.github.io/adr_hub/pt/), escolha a versão 1.5.0 e explique a resposta em voz alta. Depois responda às perguntas do seu nível. Responda sozinho primeiro e só então compare com os registros de decisão.

## Engenheiro sênior

1. **Por que a busca por "façade" não encontra nada na versão 2, e por que não há erro?**
   Espere: Aponta o escape do JSON, mostra com uma linha de Python e explica por que o silêncio é pior que um erro. Cita as maiúsculas e os campos pesquisados por acidente.

2. **Dois pedidos chegam juntos. Prove que não recebem o mesmo número, sem rodar o teste mil vezes.**
   Espere: Para o primeiro pedido no meio e observa o segundo esperar. Também mostra que a mesma ordem quebra o código antigo, ou o teste não prova nada.

3. **O histórico tem um gatilho contra DELETE. Remova uma linha mesmo assim.**
   Espere: Encontra o REPLACE, explica por que o gatilho não roda e protege toda regra única da tabela.

## Principal engineer

1. **O estado é uma view e não uma coluna. Quando isso é um erro?**
   Espere: Compara duas fontes de um fato com o custo de cada leitura, dá um limite medido e descreve uma cópia gravada que possa ser refeita a partir dos eventos.

2. **O hub cresce cem vezes e ganha um segundo servidor. O que quebra primeiro?**
   Espere: A escrita única e o arquivo local, antes da busca. Ordena o trabalho, não toca nas regras e diz como os selos continuam em uma só sequência.

3. **O que os selos provam, e o que não provam?**
   Espere: Mostram uma edição, não quem a fez. Um arquivo refeito desde o início passa, a menos que o último selo esteja guardado em outro lugar.

## Principal architect

1. **A versão 1.5.0 está sob investigação. Que decisão você mostra, e quem confirma?**
   Espere: Separa aprovação, vigência e publicação. Mostra a regra em vigor naquele dia, cita a aprovada que aguardava e diz quem é dono da resposta.

2. **O aprovador está de férias e o prazo é hoje. O que a ferramenta deve permitir?**
   Espere: Mantém a segunda pessoa, nomeia um substituto com antecedência e registra a exceção com data de fim. Não pede um botão que pule a regra.

3. **Um diretor quer todas as decisões na ferramenta. O que você deixa de fora, e como mede se ajuda?**
   Espere: Usa o alcance como limite. Mede se uma pessoa de fora encontra a regra certa para um dia, quanto tempo leva e quantas vezes precisa de ajuda, e não o número de documentos.

4. **Quando uma exceção precisa de um registro próprio?**
   Espere: Quando tem outro grupo, outro período ou outro dono. Explica que esta versão não tem campo de escopo, e o que criá-lo exigiria dos outros times.

5. **Um time pede nível 1, e você vê nível 3. Como você diz isso?**
   Espere: Pergunta que outros times vão perceber, e deixa a resposta escolher o nível. Explica que o nível divide a decisão, não dá nota a ela. Oferece ajuda com a seção de opções.

6. **Dois diretores querem soluções opostas, e os dois pedem o seu apoio. O que você escreve?**
   Espere: Um registro com as duas opções, descritas com o mesmo cuidado, e um critério combinado antes do vencedor. Diz quem decide e até quando. Fala com os dois com as mesmas palavras.

7. **Os times pararam de trazer decisões para a revisão. O que você muda primeiro?**
   Espere: Mede quanto tempo uma decisão leva e devolve os níveis 1 e 2 aos times. Transforma a resposta mais comum em um modelo. Não cria uma regra que obriga as pessoas a vir.

## Depois das perguntas

Leia as páginas por trás da sua resposta mais fraca: [Livros de base](books.md) diz quais são. Depois pratique com uma decisão real e o [guia da decisão](decision-guide.md), ou conduza uma revisão com o [guia da revisão](review-guide.md).

## A mesma ideia em outros repositórios

Leia as duas decisões lado a lado. A ideia é a mesma, e os motivos não.

| Ideia | Aqui | Lá |
|---|---|---|
| Quando valeu não é quando foi escrito | [0008](adr/0008-two-dates.md) | [SOPA: dois relógios para cada fato](https://github.com/sophie-pyxis/sopa-ontology-graph/blob/main/docs/pt/data-schema.md#dois-relógios) |
| A máquina propõe, a pessoa decide | [0013](adr/0013-the-person-decides.md) | [Estrelas da avaliação: textos em dúvida vão para uma pessoa](https://github.com/sophie-pyxis/case-review-rating-nlp/blob/main/docs/pt-BR/adr/0008-abstain-when-in-doubt.md) |
| Uma decisão substituída continua legível | [0005](adr/0005-status-from-history.md) | [Teste de desconto: uma regra substituída por outras duas](https://github.com/sophie-pyxis/case-promotion-experiment/blob/main/docs/pt-BR/adr/0003-full-price-by-default.md) |
| Uma checagem do registro, sem servidor | [Guia de decisão](decision-guide.md) | [SOPA: o guia para arquitetura](https://github.com/sophie-pyxis/sopa-ontology-graph/blob/main/docs/pt/architect-practice.md) |

**Compare.** Pegue uma decisão de outro repositório, como as de cima, e dê a ela um nível com o guia de decisão. Quem aprovaria na sua empresa?

O curso gratuito [Sopa Architecture Formation](https://sophie-pyxis.github.io/sopa-architecture-formation/pt/#casos) mostra as aulas que usam este repositório.
