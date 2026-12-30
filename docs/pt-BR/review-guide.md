[English](../review-guide.md) | **Português**

# Guia da revisão: decidir junto sem travar os times

Para quem prepara a revisão de arquitetura. Serve para três pessoas e também para um comitê formal.

![Uma revisão em cinco passos, cada um com o que o hub entrega: propostas abertas, o que está em vigor, as opções, a data de início e o histórico](../img/pt/review.svg)

## Quem participa

| Papel | Por quê | Quando |
|---|---|---|
| Facilitação | Pauta, tempo, ata. Não defende proposta nesta reunião | Sempre |
| Autoria | Apresenta em cinco minutos | No próprio registro |
| Aprovação | Aceita ou recusa, com motivo. Nunca é quem escreveu | Sempre |
| Engenharia e operação | Dizem quanto custa construir e manter | Sempre |
| Negócio | Fala pelo orçamento e pelos usuários | A partir do nível 4 |
| Segurança, privacidade ou jurídico | Falam pelo risco | Quando envolve dado, acesso ou lei, e no nível 5 |

Se quem facilita escreveu o registro, outra pessoa conduz aquele item.

## O ritmo

| Quando | O quê | No hub |
|---|---|---|
| Uma semana antes | Envie a pauta. Ninguém lê um registro pela primeira vez na sala | `GET /records?status=proposed` |
| Primeiros 10 minutos | O que foi decidido na última vez e o que aconteceu desde então | `GET /in-force` |
| 30 a 40 minutos | Cada registro: 5 minutos para apresentar, 10 para comparar as opções, depois a decisão | `GET /records/{number}` |
| 15 minutos | Riscos abertos e evidência que ainda falta | `GET /records?text=...` |
| Últimos 10 minutos | Leia cada decisão em voz alta, com a data de início | `POST /records/{number}/decision` |
| Em até 24 horas | Ata com os links, responsável e data de cada ação | `GET /records/{number}/markdown` |

A cada duas semanas é um bom começo. Cancele quando não houver nada aberto.

**Os níveis 1 e 2 não vêm para cá.** O time decide, e uma segunda pessoa do time aceita. Um comitê que lê tudo vira o motivo para fugir do comitê.

## Quando as pessoas discordam

1. **Escreva as duas opções com o mesmo cuidado.** Quem prefere a outra confere o texto.
2. **Combine o critério antes do vencedor:** custo, prazo, risco ou liberdade dos times.
3. **Pergunte o preço da favorita.** Uma opção sem desvantagem ainda não foi bem estudada.
4. **Não houve acordo?** Peça uma única evidência que falta, diga quem traz e marque a data. Nessa data, decida.
5. **Voto vencido?** A opção recusada e o motivo ficam no registro. É a resposta justa para "eu avisei", para os dois lados.

O que parece técnico às vezes é outra coisa: um time com medo de perder liberdade, ou duas áreas com um conflito antigo. Pergunte. Não adivinhe, e não registre o palpite.

## Frases que ajudam

| Situação | Diga |
|---|---|
| "Vocês estão travando a gente" | "Que parte toma o seu tempo? Vamos resolver essa parte." |
| "Isso é pequeno demais para registrar" | "Então é nível 1: três seções curtas, e o seu time aceita." |
| Alguém critica um colega | "Que regra teria evitado isso?" |
| "Só aprova, o prazo é hoje" | "Posso olhar agora. Quem escreveu continua sem poder aceitar. Quem é o substituto?" |
| "A arquitetura mandou" | "O registro diz isso. Ele tem motivo e data." |

## Faça o jeito certo ser o jeito fácil

Quando o terceiro time faz a mesma pergunta, pare de escrever respostas e construa um **golden path**: um modelo ou um exemplo que funciona e já segue a decisão.

- Comece com uma página que lista o que os times podem usar. Pode bastar.
- Coloque a regra dentro do modelo, para que segui-la não custe nada. Na versão 4, `adr-hub ci` confere essas regras no build.
- Meça pelo uso voluntário. Muitas exceções indicam que o caminho está errado, antes de indicar que os times estão.
- Dê a ele um responsável. Um modelo velho é pior do que nenhum.

## A revisão ajuda? Meça isto

| Medida | Como | Mau sinal |
|---|---|---|
| Tempo para decidir | Da proposta ao evento que a encerra, por nível | Nível 3 leva mais de um mês |
| Decisões encontradas | Pergunte a quem chegou agora que regra valia em um dia | A pessoa pergunta a alguém, e não ao hub |
| Revertidas cedo | Substituídas em menos de três meses | Muitas: as pessoas decidem cedo demais |
| Exceções | Registros com data de fim, por regra | Uma regra tem quase todas: mude a regra |

**Não conte registros.** Uma meta sobre o número traz registros, não decisões.

## Limites deste guia

Os tempos e o ritmo vêm da prática, não de um estudo. Mude depois da terceira revisão. O que o hub faz sozinho está na [arquitetura](architecture.md); o resto depende das pessoas.

A seguir: [que nível, quem aprova, o que escrever](decision-guide.md) ou [os livros por trás disto](books.md). Para o ritmo da semana, os mapas e os primeiros 90 dias em arquitetura, veja o [guia para arquitetura](https://github.com/sophie-pyxis/sopa-ontology-graph/blob/main/docs/architect-practice.md), em inglês, do SOPA, a minha memória de código aberto para assistentes.
