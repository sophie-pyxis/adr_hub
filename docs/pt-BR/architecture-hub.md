[English](../architecture-hub.md) | **Português**

# Hub de arquitetura (versão 4)

As decisões moram nos seus repositórios e, como gêmeas, no hub. Quem usa é o seu LLM: você conversa com ele e olha telas que não alteram nada.

## Prepare (macOS)

```sh
brew install postgresql@18 pgvector
python tasks.py test                 # cria o ambiente; o comando fica em .venv/bin/adr-hub
adr-hub connect ~/code/loja --project loja --disciplines backend,data
adr-hub knowledge                    # carrega 1.029 itens de conhecimento comum
adr-hub pulse
```

O hub inicia um Postgres próprio em `~/.local/share/adr-hub`. Ele escuta em um socket dentro dessa pasta privada e em nenhuma porta de rede.

## Abra a porta para o seu LLM

```sh
adr-hub key leitora --as data        # aparece uma vez; guarde em ADR_HUB_KEY
claude --plugin-dir ./plugin         # traz o servidor MCP, o pulso no início e as regras de trabalho
```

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
- Uma comparação medida da notação curta com JSON, e das respostas de um LLM com e sem o hub.
- Linux e Windows não foram testados.
