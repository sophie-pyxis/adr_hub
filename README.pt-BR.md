[English](README.md) | **Português**

![À noite, um observatório ilumina a única ficha em vigor, acima de uma parede de gavetas](docs/img/pt/hero.svg)

# ADR Hub

Encontre a decisão de arquitetura que estava em vigor em um dia, com um histórico que a API não pode editar.

<!-- portfolio:top -->
[![Página interativa](https://raw.githubusercontent.com/sophie-pyxis/sophie-pyxis/main/assets/house/pagina-interativa.svg)](https://sophie-pyxis.github.io/adr_hub/pt/)
[![In English](https://raw.githubusercontent.com/sophie-pyxis/sophie-pyxis/main/assets/house/in-english.svg)](https://sophie-pyxis.github.io/adr_hub/)
[![Testes](https://img.shields.io/github/actions/workflow/status/sophie-pyxis/adr_hub/ci.yml?branch=main&style=for-the-badge&label=testes&labelColor=0b0a09)](https://github.com/sophie-pyxis/adr_hub/actions/workflows/ci.yml)
[![Licença MIT](https://raw.githubusercontent.com/sophie-pyxis/sophie-pyxis/main/assets/house/licenca-mit.svg)](LICENSE)

<img src="https://raw.githubusercontent.com/sophie-pyxis/sophie-pyxis/main/assets/house/divider.svg" width="100%" alt="">
<!-- /portfolio:top -->

> **Projeto de código aberto** de Sophie Pyxis, escrito para a minha própria prática e para mentoria de arquitetos. Tenho mais de 12 anos em dados, incluindo pesquisa, e já liderei e contratei times de dados.

> **Por que este repositório foi refeito.** Ele substitui uma versão anterior minha. Em 2026, refiz a arquitetura, o código, os testes e a documentação com os padrões que aprendi na prática e que hoje ensino em mentorias. O resultado é um case para estudar, apresentar e discutir.

**[Abra a página interativa](https://sophie-pyxis.github.io/adr_hub/pt/)**: escolha um dia, substitua uma decisão e busque com e sem o defeito dos acentos.

> **Novo: versão 4, usada primeiro por LLMs.** As decisões moram nos seus repositórios e têm gêmeas no hub. Roda no seu computador (Windows, macOS ou Linux), em qualquer nuvem em plano grátis ou barato, ou na nuvem de uma empresa. [Instale](docs/pt-BR/architecture-hub.md). Ela está em desenvolvimento, e o texto abaixo descreve a versão 3.

## Em um minuto

Um cliente relata uma tela errada. O chamado diz qual versão estava no ar. O acervo guarda três decisões sobre essa tela. Qual delas o app deveria ter seguido?

O documento mais recente é uma resposta tentadora, e pode estar errado. Uma decisão é aprovada em um dia e vale a partir de outro. No ano de exemplo deste repositório, a decisão aprovada mais recente não estava em vigor em 76 de 365 dias, e duas de cinco versões foram publicadas nesse intervalo.

O ADR Hub guarda as duas datas, liga cada decisão à que ela substitui e responde por um dia ou por uma versão. Maior alcance exige mais prova, e uma segunda pessoa sempre aprova.

![Três versões de uma regra ao longo de um ano, com os intervalos entre aprovação e vigência](docs/img/pt/timeline.svg)

## Execute

Você precisa do Python 3.12 ou mais novo. Não há conta, contêiner nem nuvem.

```sh
git clone https://github.com/sophie-pyxis/adr_hub.git && cd adr_hub
make up                  # sem make, também no Windows: python tasks.py up
```

A primeira execução instala os pacotes travados, cria um ano de exemplo e mostra três chaves de acesso, uma única vez. Abra <http://127.0.0.1:8000> e cole uma delas. A página fala inglês e português. Se a porta 8000 estiver ocupada: `python tasks.py up --port 8124`.

| Comando | O que faz |
|---|---|
| `python tasks.py test` | Roda todos os testes, sem internet |
| `python tasks.py lint` | Confere estilo, tipos e se toda linha tem explicação |
| `python tasks.py demo` | Mede de novo os resultados abaixo |
| `python tasks.py docs` | Desenha as figuras e monta as duas páginas |
| `python tasks.py verify` | Confere os selos do histórico |
| `python tasks.py key bia approver` | Dá uma chave nova a uma pessoa |

Proponha uma decisão com a chave de um autor:

```sh
curl http://127.0.0.1:8000/records -H "x-api-key: $KEY" -H "content-type: application/json" \
  -d '{"level": 1, "title": "Nomear branches pelo chamado", "sections": {"context": "Ninguém encontra trabalho antigo.", "decision": "O nome começa com o chamado.", "consequences": "Toda branch precisa de um chamado."}}'
```

## A vida de uma decisão

![Proposta, aprovada, em vigor e substituída, com a data entre aprovação e vigência](docs/img/pt/states.svg)

## Quanto escrever

O nível é o alcance da decisão. Maior alcance exige mais prova.

![Cinco níveis: de três seções dentro de um time a seis seções e evidência ligada para toda a organização](docs/img/pt/levels.svg)

É a sua primeira vez com registros de decisão? O [guia da decisão](docs/pt-BR/decision-guide.md) ajuda a escolher o nível, quem aprova e as palavras, e tem uma página para copiar. O [guia da revisão](docs/pt-BR/review-guide.md) é para quem prepara a reunião.

## Resultados

Todos os números vêm de `python tasks.py demo`, que grava [docs/results.json](docs/results.json). Um teste compara esta tabela com esse arquivo.

| Medida | Resultado |
|---|---|
| Dias em que a decisão aprovada mais recente não estava em vigor | 76 de 365 |
| Versões publicadas nesse intervalo | 2 de 5 |
| Palavras com acento encontradas, versão 2 | 0 de 10 |
| Palavras com acento encontradas, versão 3 | 10 de 10 |
| Tentativas de mudar o passado aceitas, versão 2 | 7 de 9 |
| Tentativas de mudar o passado aceitas, versão 3 | 0 de 9 |
| Números diferentes para propostas paralelas | 200 de 200 |

A velocidade depende do computador. Em um Apple M4 com 10.000 decisões aceitas, a busca por duas palavras levou 2,3 ms, um registro 0,5 ms e a lista de 10.000 decisões em vigor 16 ms (`python -m adr_hub.demo volume` dentro do ambiente).

## Decisões

| ADR | Decisão | Por quê |
|---|---|---|
| [0001](docs/pt-BR/adr/0001-rules-in-the-domain.md) | As regras são dados em um só módulo. | Podem ser lidas sem a API. |
| [0002](docs/pt-BR/adr/0002-second-person.md) | Ninguém aceita o próprio registro. | Uma decisão precisa de um segundo olhar. |
| [0003](docs/pt-BR/adr/0003-database-numbers.md) | O banco de dados dá o número. | Contar linhas repete um número. |
| [0004](docs/pt-BR/adr/0004-sqlite-first.md) | SQLite até doer. | Um arquivo, e nenhum servidor para operar. |
| [0005](docs/pt-BR/adr/0005-status-from-history.md) | O estado é lido do histórico. | Um estado gravado pode contradizê-lo. |
| [0006](docs/pt-BR/adr/0006-readers-never-wait.md) | Quem lê nunca espera. | Uma escrita lenta não pode parar as leituras. |
| [0007](docs/pt-BR/adr/0007-search-without-accents.md) | A busca ignora acentos. | As pessoas digitam a mesma palavra de vários jeitos. |
| [0008](docs/pt-BR/adr/0008-two-dates.md) | Aprovação e vigência são duas datas. | O documento mais recente nem sempre é a regra. |
| [0009](docs/pt-BR/adr/0009-local-keys.md) | As chaves aparecem uma vez e são guardadas como hash. | Um arquivo copiado não pode abrir a porta. |
| [0010](docs/pt-BR/adr/0010-sealed-history.md) | Cada evento sela os anteriores. | Gatilhos param código, não pessoas com o arquivo na mão. |
| [0011](docs/pt-BR/adr/0011-decisions-as-twins.md) | Uma decisão mora no repositório e no hub. | Nos arquivos as pessoas editam; no hub elas perguntam. |
| [0012](docs/pt-BR/adr/0012-postgres-for-the-hub.md) | O hub da versão 4 usa Postgres. | Muitos agentes escrevem ao mesmo tempo. |
| [0013](docs/pt-BR/adr/0013-the-person-decides.md) | Agentes inferem; uma pessoa decide na conversa. | Um modelo não pode aprovar o próprio trabalho. |
| [0014](docs/pt-BR/adr/0014-never-more-certain-than-the-evidence.md) | Nenhuma resposta é mais certa do que o que foi visto. | Luz verde sobre dado parcial é palpite. |
| [0015](docs/pt-BR/adr/0015-knowledge-is-not-a-decision.md) | Conhecimento tem fontes e data, e não obriga ninguém. | Leis e produtos mudam. |
| [0016](docs/pt-BR/adr/0016-two-readers-two-languages.md) | LLMs leem inglês denso; pessoas leem a própria língua. | Um token custa, e uma pessoa precisa de frases completas. |
| [0017](docs/pt-BR/adr/0017-the-person-chooses-where-it-runs.md) | A pessoa escolhe onde o hub roda. | Orçamentos e limites variam. |

## Versão 4: usada primeiro por LLMs

Em desenvolvimento, em [src/architecture_hub](src/architecture_hub). A versão 3, descrita acima, continua funcionando como antes.

| Parte | O que faz |
|---|---|
| Gêmeos | Cada decisão é um arquivo no repositório e um registro no hub, com uma só identidade. |
| Pulso | No início da sessão, seu LLM traz no máximo cinco perguntas que de fato precisam de você. |
| Escopo | Uma decisão vale em tudo, em uma área, um projeto, um repositório ou uma pasta, para algumas disciplinas ou para todas. |
| Diferenças | Uma varredura compara todo o código com as regras e mostra cada diferença, com a decisão ao lado. |
| Conhecimento | 1.029 itens com 3.003 fontes informam os agentes. Cada um diz quando olhar de novo. |
| Arquitetos principais | Todo agente trabalha como arquiteto principal de um tipo, e pesquisa leis, normas, teses e artigos. |
| Duas línguas | A primeira pergunta é a sua língua. Os LLMs recebem uma notação densa. |
| Onde roda | No seu computador (Windows, macOS ou Linux), em qualquer nuvem em plano grátis ou barato, ou na nuvem de uma empresa. Você escolhe. |

Comece aqui: [Hub de arquitetura](docs/pt-BR/architecture-hub.md). O que ele ainda não faz está no mesmo documento.

## Limites

- Chaves servem para um time em um computador. Uma empresa precisa de login único e HTTPS.
- Os selos mostram uma mudança, mas não a impedem. Um arquivo refeito por inteiro só é descoberto com um selo guardado em outro lugar.
- A decisão não tem campo de sistema nem de canal. Se duas regras tratam do mesmo assunto, o hub mostra as duas.
- A busca encontra o começo das palavras, não o meio, e não conhece sinônimos.
- Uma escrita por vez, em um computador. Este modo do SQLite não funciona em unidade de rede.
- O histórico não pode ser apagado, então deixe dados pessoais fora dos textos.
- O banco, as pessoas e as decisões são inventados. As contagens mostram o mecanismo, não uma média de mercado.
- Esta versão não lê um arquivo da versão 2. Ela recusa o arquivo e o deixa intacto.
- Cada push roda os testes em Linux, macOS e Windows. Alpine e Windows em ARM não foram testados.

## Ordem de leitura do código

1. [domain.py](src/adr_hub/domain.py): as regras, como dados.
2. [store.py](src/adr_hub/store.py): fatos que só crescem, e views que os leem.
3. [service.py](src/adr_hub/service.py): uma transação por caso de uso.
4. [text.py](src/adr_hub/text.py) e [sky.py](src/adr_hub/sky.py): busca segura, e o lugar de cada estrela.
5. [api.py](src/adr_hub/api.py) e [access.py](src/adr_hub/access.py): a fronteira.
6. [test_concurrency.py](tests/test_concurrency.py): como forçar uma corrida em vez de torcer por ela.

O código e os comentários estão em inglês. A página mostra as explicações, linha por linha, nas duas línguas.

## Estude

| Documento | Para |
|---|---|
| [Guia da decisão](docs/pt-BR/decision-guide.md) | Que nível, quem aprova, o que escrever |
| [Guia da revisão](docs/pt-BR/review-guide.md) | Pauta, discordância, exceções e o que medir |
| [Livros de base](docs/pt-BR/books.md) | Oito livros: que páginas para que pergunta, e onde o hub discorda |
| [Arquitetura](docs/pt-BR/architecture.md) | Visões por leitor, atributos de qualidade com evidência |
| [Decisões](docs/pt-BR/adr) | Contexto, opções recusadas e o sinal de que é hora de mudar |
| [Guia de mentoria](docs/pt-BR/mentoring.md) | Perguntas para sênior, principal engineer e principal architect, e as mesmas ideias em outros repositórios |
| [Fontes](docs/pt-BR/references.md) | Artigos, uma tese, livros, normas e documentação oficial |
| [Artigo no DEV](https://dev.to/sophie-pyxis/architecture-repository-no-togaf-encontre-a-decisao-que-vale-para-a-versao-em-producao-1k3m) | A pergunta por trás deste projeto, em um banco fictício |

<!-- portfolio:bottom -->
<img src="https://raw.githubusercontent.com/sophie-pyxis/sophie-pyxis/main/assets/house/divider.svg" width="100%" alt="">

## Mais deste portfólio

<table><tr>
<td width="33%" valign="top"><a href="https://github.com/sophie-pyxis/sopa-ontology-graph/blob/main/README.pt-BR.md"><img src="https://raw.githubusercontent.com/sophie-pyxis/sopa-ontology-graph/main/docs/img/pt/hero.svg" width="100%" alt="À noite, à beira de um porto, papéis caem numa panela acesa de sopa de letrinhas, e o vapor vira uma constelação de fatos ligados"></a><br><b><a href="https://github.com/sophie-pyxis/sopa-ontology-graph/blob/main/README.pt-BR.md">SOPA Ontology Graph</a></b></td>
<td width="33%" valign="top"><a href="https://github.com/sophie-pyxis/azure-architecture-reference/blob/main/README.pt-BR.md"><img src="https://raw.githubusercontent.com/sophie-pyxis/azure-architecture-reference/main/docs/img/pt/hero.svg" width="100%" alt="Quatro ilhas flutuantes, uma por arquitetura; o porto se apaga e volta"></a><br><b><a href="https://github.com/sophie-pyxis/azure-architecture-reference/blob/main/README.pt-BR.md">Arquiteturas de referência na Azure</a></b></td>
<td width="33%" valign="top"><a href="https://github.com/sophie-pyxis/sopa-architecture-formation/blob/main/README.pt-BR.md"><img src="https://raw.githubusercontent.com/sophie-pyxis/sopa-architecture-formation/main/assets/img/trilha-pt.svg" width="100%" alt="Um anel colorido com um arco para cada um dos nove degraus de carreira, e uma escada do Estágio à Diretoria"></a><br><b><a href="https://github.com/sophie-pyxis/sopa-architecture-formation/blob/main/README.pt-BR.md">Sopa Architecture Formation</a></b></td>
</tr></table>

[Todos os projetos](https://github.com/sophie-pyxis/sophie-pyxis/blob/main/README.pt-BR.md#projetos-em-destaque) · [Site](https://sophie-pyxis.github.io/?lang=pt) · [LinkedIn](https://www.linkedin.com/in/sophie-pyxis/) · [Artigos](https://dev.to/sophie-pyxis)
<!-- /portfolio:bottom -->

## Licença e créditos

[MIT](LICENSE). Os ícones têm [avisos próprios](THIRD-PARTY-NOTICES.md). Escrito por Sophie Pyxis. O banco, as pessoas e as decisões do exemplo são inventados.
