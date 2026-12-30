[English](../architecture.md) | **Português**

# Arquitetura

## Quem lê o quê

Organizada como sugere a ISO/IEC/IEEE 42010: um leitor, sua preocupação e a visão que a responde.

| Leitor | Preocupação | Visão |
|---|---|---|
| Suporte | Que regra valia quando aconteceu? | [Linha do tempo](../img/pt/timeline.svg) |
| Patrocinador | Quem usa, e o que sai do computador? | [Contexto](../img/pt/context.svg) |
| Desenvolvedor | Onde mudo uma regra? | [Módulos](../img/pt/containers.svg) |
| Autor | O que acontece com a minha proposta? | [Estados](../img/pt/states.svg) |
| Autor | Quanto preciso escrever? | [Níveis](../img/pt/levels.svg) |
| Aprovador | Quando posso dizer sim? | [Árvore de decisão](../img/pt/acceptance.svg) |
| Facilitador | O que levo para a revisão? | [Revisão](../img/pt/review.svg) |
| Arquiteto de dados | O que é guardado, e o que é calculado? | [Modelo de dados](../img/pt/data-model.svg) |
| Auditor | Alguém consegue mudar o passado? | [Falha e recuperação](../img/pt/tampering.svg) |

### Módulos

![As regras ficam no meio e não conhecem a web nem o banco](../img/pt/containers.svg)

As regras ficam separadas do armazenamento porque uma política muda por motivos diferentes dos de uma tabela, e porque um auditor consegue ler uma página. O armazenamento não fica atrás de uma interface: há um só banco, e um segundo seria uma nova decisão.

### Dados

![Registros e eventos são fatos; estado e grafo são views](../img/pt/data-model.svg)

### Dois pedidos ao mesmo tempo

![O segundo pedido espera a trava e depois recebe o próximo número](../img/pt/overlap.svg)

## Atributos de qualidade

Um atributo sem evidência é um desejo.

| Atributo | Como o desenho o garante | Evidência |
|---|---|---|
| Resposta certa para um dia | Duas datas; início incluído, fim não incluído | `test_every_day_has_one_account_rule`, `test_the_change_happens_in_one_instant` |
| Responsabilização | Fatos que só crescem, pessoa vinda da chave | `test_the_past_cannot_be_changed`: 0 de 9 tentativas aceitas |
| Integridade | Cada evento sela os anteriores | `test_an_edited_file_is_noticed`, `test_a_kept_seal_shows_a_shortened_history` |
| Números únicos | Trava de escrita antes da primeira leitura | `test_a_second_request_waits_for_the_first_number`, 200 de 200 em paralelo |
| Leitura disponível | Fotografias dos dados, sem trava | `test_readers_do_not_wait_for_a_writer` |
| Facilidade de encontrar | Índice sem acentos | `test_accented_words_in_sections_are_found`, 10 de 10 palavras |
| Confidencialidade | Três papéis, hashes das chaves, arquivos privados | `test_no_data_without_a_key`, `test_the_disk_keeps_only_hashes` |
| Repetição segura | Chave de idempotência por autor | `test_a_retry_creates_one_record` |
| Recuperação | Uma transação por caso de uso; cópia com o hub no ar | `test_a_failure_half_way_leaves_nothing`, `test_a_backup_is_complete` |

## Onde se encaixa em um método corporativo

As fases são as do Architecture Development Method do TOGAF. O mapeamento é meu.

| Fase do ADM | O que este repositório oferece |
|---|---|
| Preliminar | Níveis e seções obrigatórias: o que escrever, e quem escreve |
| E e F, soluções e migração | Decisões com opções, custo e evidência |
| G, governança da implementação | Versões ligadas às decisões que valiam na publicação |
| H, gestão da mudança | Substituição com data de início, e a resposta antiga ainda disponível |

## O que um computador não reproduz

- **Pessoas.** As chaves mostram como os papéis funcionam. Não provam quem está com a chave.
- **Rede.** Não há HTTPS, porque o servidor responde só a este computador.
- **Vários servidores.** Uma escrita por vez é uma propriedade do arquivo, não das regras.
- **Custo.** Nada aqui é cobrado, então nenhum custo é afirmado.

## Um caminho para um serviço compartilhado

Este caminho é um plano. Ninguém o executou.

1. Trocar as chaves pelo login único da empresa e manter os três papéis.
2. Levar as tabelas para o PostgreSQL. A sequência, as views e os gatilhos têm equivalentes lá; a busca precisa de outro índice.
3. Gravar o último selo todos os dias em um armazenamento que os operadores do banco não possam mudar.
4. Deixar o pipeline de entrega chamar `POST /releases`.
