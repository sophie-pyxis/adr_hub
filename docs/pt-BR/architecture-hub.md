[English](../architecture-hub.md) | **Português**

# Hub de arquitetura (versão 4)

As decisões moram nos seus repositórios e, como gêmeas, no hub. Quem usa é o seu LLM: você conversa com ele e olha telas que não alteram nada.

## Três formas de ter o hub

| Forma | Onde roda | Custo | Para |
|---|---|---|---|
| `local` | No seu computador: Windows, macOS ou Linux | Nada | Você. Nada sai do computador |
| `cloud` | Em qualquer nuvem, em plano grátis ou barato | Nada, ou o preço de um servidor pequeno | Você ou um time |
| `company` | No Kubernetes da sua empresa, em qualquer nuvem | A empresa paga | Login da empresa, rede privada, `dev`, `uat` e `prod` |

Todo mundo começa pela `local`. Ela não usa nenhum serviço de nuvem, e por isso não há nada para emular. As outras duas partem dela.

## Instale no seu computador

Você precisa do Git, do Postgres 15 ou mais novo e do Python 3.12 ou mais novo. O `uv` traz o Python sozinho.

**Windows** (PowerShell; depois, abra uma janela nova)

```powershell
winget install --exact --id Git.Git
winget install --exact --id astral-sh.uv
winget install --exact --id PostgreSQL.PostgreSQL.18
```

**macOS**

```sh
brew install git uv postgresql@18
```

**Linux**

```sh
sudo apt install git postgresql pipx          # Debian, Ubuntu
sudo dnf install git postgresql-server pipx   # Fedora, Red Hat
```

Depois, em qualquer sistema:

```sh
git clone --branch v4 https://github.com/sophie-pyxis/adr_hub
cd adr_hub
uv tool install .                    # ou: pipx install .
adr-hub check                        # diz o que achou, ou o comando para o que falta
```

Se o terminal não achar o `adr-hub`, rode `uv tool update-shell` (ou `pipx ensurepath`) e abra uma janela nova.

```sh
adr-hub me --language pt-BR --form local
adr-hub connect ../loja --project loja --disciplines backend,data
adr-hub knowledge                    # carrega 1.029 itens de conhecimento comum
adr-hub pulse
```

O hub acha o Postgres do seu sistema e inicia uma cópia só dele, com os dados em `.local/share/adr-hub`, na sua pasta pessoal. No macOS e no Linux, ele escuta em um socket dentro dessa pasta privada e em nenhuma porta de rede. No Windows, usa uma porta que só o seu computador alcança, com senha própria. O serviço que o instalador do Postgres pode deixar ligado não é usado; você pode desligá-lo.

- Não rode como root: o Postgres se recusa.
- `ADR_HUB_PG_BIN` indica a pasta `bin` de um Postgres que está em outro lugar.
- Alpine e Windows em ARM não foram testados.

## Escolha a forma

A primeira pergunta é a sua língua. As perguntas e as telas passam a usá-la; inglês e português estão escritos, e o seu LLM traduz para qualquer outra. Os LLMs recebem sempre uma notação densa em inglês, porque cada token custa. A segunda pergunta é a forma, e na `local` acaba aí.

```sh
adr-hub me --language pt-BR
adr-hub me --form cloud
adr-hub me --budget nothing --serves team --limits data-in-brazil --environments three
adr-hub me --way shared-database     # você escolhe; a lista diz por que cada caminho serve ou não
adr-hub deploy                       # escreve os arquivos; não cria nada em nenhuma nuvem
```

O seu LLM pode perguntar o mesmo com `arch_setup`, depois de olhar o que você já usa.

| Forma | Caminho | Orçamento | O que é |
|---|---|---|---|
| `local` | `local` | Nada | Só você, neste computador |
| `cloud` | `shared-database` | Nada | Um time, cada pessoa no próprio computador, com um banco gratuito na Neon |
| `cloud` | `web-google` | Nada, para uso leve | Pessoas e LLMs pela web: Neon e Cloud Run |
| `cloud` | `own-server` | O servidor | Qualquer servidor Linux de qualquer provedor, como Magalu Cloud, Oracle ou Alibaba |
| `cloud` | `web-azure`, `web-aws` | Pago pelo uso | Quem prefere uma dessas nuvens. Para a AWS ainda não há script |
| `company` | `company` | A empresa | Kubernetes de qualquer provedor |

Com `dev`, `uat` e `prod`, cada ambiente tem banco, chaves e endereço próprios: `adr-hub --env uat check`. O Git fica nos computadores que têm as pastas, e assim um hub hospedado nunca lê os seus repositórios. `ADR_HUB_KEY` e os endereços são segredos: deixe-os fora de arquivos.

### Em uma empresa

```sh
adr-hub me --form company
adr-hub me --budget company --serves web --limits company-login --environments three
adr-hub me --way company
adr-hub deploy
```

- `SECURITY.md` responde às perguntas de uma revisão de segurança e diz o que falta.
- `kubernetes-dev.yaml`, `-uat` e `-prod` rodam o hub sem root e sem permissões no cluster. A rede só deixa entrar o seu portão, e só deixa sair para o banco e para o login.
- As pessoas entram com o login da empresa. O portão envia um token assinado, e o hub o confere a cada requisição. Um nome sem assinatura não abre nada.
- `company.sh` só põe uma imagem em `uat` quando `dev` roda a mesma, e em `prod` quando `uat` roda. Ele aceita um digest e recusa uma tag.

## Abra a porta para o seu LLM

```sh
adr-hub key leitora --as data        # aparece uma vez
claude --plugin-dir ./plugin         # traz o servidor MCP, o pulso no início e as regras de trabalho
```

Entre os dois comandos, ponha a chave em `ADR_HUB_KEY`: `export ADR_HUB_KEY=...` no macOS e no Linux, `$env:ADR_HUB_KEY = "..."` no PowerShell. Ela vale até você fechar a janela.

Todo agente é um arquiteto principal de um tipo: enterprise, business, solution, software, data, ai, security, cloud, platform, integration, mobile ou governance. Quando consegue, precisa pesquisar na internet, em leis, normas, teses, artigos, documentação oficial e artigos de quem criou a tecnologia. O programa recusa enciclopédias, fóruns e blogs abertos. O agente que não consegue pesquisar diz isso no rascunho.

Depois diga: "Trabalhe como agente central do hub de arquitetura." Ele lê as decisões e propõe escopo, ligações e regras. O que ele propõe é uma inferência até outro agente conferir ou você confirmar. Outros dois prompts ajudam: `principal_architect`, para uma visão, e `architecture_board`, para várias visões que discordam às claras.

## Comandos para você

| Comando | O que faz |
|---|---|
| `adr-hub sync` | Compara arquivos e gêmeos |
| `adr-hub diff` | Mostra o que seria escrito |
| `adr-hub answer q_... yes` | Responde a uma pergunta sem LLM |
| `adr-hub code q_...` | Mostra o código de uso único de uma decisão de nível 4 ou 5 |
| `adr-hub scan loja --full` | Compara todo o código com as regras e guarda um relatório que o Git ignora |
| `adr-hub infrastructure prod state.json` | Lê a saída de `terraform show -json` e confere |
| `adr-hub ci --since origin/main` | Para um build: não precisa de servidor nem de banco, e falha quando uma regra é quebrada |
| `adr-hub knowledge "residência de dados"` | Busca no conhecimento comum, em português ou inglês |
| `adr-hub screens` | Abre as telas, que só mostram; `adr-hub screen-key` cria a sua chave |
| `adr-hub serve --host hub.exemplo.org` | Um endereço para o time: MCP em `/mcp/`, com chave de agente, e as telas |
| `adr-hub backup copia.dump` | Salva o banco inteiro |
| `adr-hub verify` | Confere todos os selos |

## O que foi testado

Em 27 de dezembro de 2026, em cópias temporárias de 11 repositórios públicos da autora:

- 74 decisões e suas 74 traduções foram encontradas em 9 repositórios. O curso, que tem aulas sobre registros de decisão, não deu nenhuma.
- 148 arquivos receberam exatamente uma linha cada. Depois do merge, arquivos e gêmeos estavam em dia e não sobrou nada para escrever.
- Os testes deste repositório passaram com as linhas novas.

## O que ainda não faz

- Inventário de clouds ao vivo. `infrastructure` lê só arquivos do Terraform.
- Busca por significado. Ele encontra palavras, também sem acento, nas duas línguas de uma decisão.
- Conectores para quadros de tarefas e sistemas de negócio. Um agente pode registrar o que viu ali; isso nunca prova que algo não existe.
- Os arquivos para as nuvens foram conferidos só na forma; nenhum rodou em uma nuvem real.
- O login da empresa foi conferido com tokens inventados, e não em uma empresa real. O balanceador da AWS assina de outra forma e não é aceito.
- Papéis dentro do hub, data de fim para chaves de agentes e limite de chamadas.
- A notação densa economiza tokens (31% contra JSON nas 74 decisões), mas ninguém mediu ainda se um LLM responde tão bem com ela.
- Alpine e Windows em ARM. A cada push, o hub é instalado e usado em Windows, macOS, Ubuntu e Fedora: [resultados](https://github.com/sophie-pyxis/adr_hub/actions/workflows/ci.yml?query=branch%3Av4).
