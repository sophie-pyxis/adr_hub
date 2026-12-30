[English](../decision-guide.md) | **Português**

# Guia da decisão: que nível, quem aprova, o que escrever

Para quem precisa escrever uma decisão hoje. As regras vêm de [domain.py](../../src/adr_hub/domain.py); os conselhos em volta vêm da prática e dos [livros de base](books.md).

![Cinco níveis: de três seções dentro de um time a seis seções e evidência ligada para toda a organização](../img/pt/levels.svg)

## 1. Precisa de registro?

Escreva um quando pelo menos uma resposta for sim:

- Outro time vai perceber a mudança?
- É caro ou demorado desfazer?
- Muda custo, segurança ou dados pessoais?
- Alguém já perguntou duas vezes por que é assim?

Se todas forem não, um comentário no código basta. Na dúvida, um registro de nível 1 tem três seções curtas. Em seis meses ninguém vai lembrar o motivo.

## 2. Escolha o nível pelo alcance

| Nível | Até onde vai | Exemplo | Quem seria um bom aprovador |
|---|---|---|---|
| 1 | Um time, uma parte | Como nomear branches | Outra pessoa do time |
| 2 | Um repositório ou sistema | Como dois módulos conversam | A liderança técnica |
| 3 | Vários times | Um só jeito de fazer login | Alguém de arquitetura de outro time |
| 4 | Uma área de negócio | Um provedor de nuvem novo para pagamentos | Arquitetura e quem responde pelo orçamento |
| 5 | A organização inteira | Dados pessoais ficam no país | Arquitetura, negócio e jurídico juntos |

- Use a resposta verdadeira mais ampla. Entre dois níveis, fique com o maior.
- **O nível não é nota de importância.** Ele diz quanta prova é devida e quem tem direito de ser ouvido.
- A coluna "bom aprovador" é conselho. A versão 3 do hub pede uma pessoa aprovadora que não seja a autora, em todos os níveis. Se a sua empresa quer duas, as duas escrevem o motivo, e a segunda aceita.
- Na versão 4 o nível vem do escopo: um caminho é 1, um repositório 2, um projeto 3, uma área 4 e tudo 5. Lá, a segunda pessoa é obrigatória a partir do nível 4.

Combine os limites antes de precisar deles: acima de que custo, e para quais riscos, uma pessoa de arquitetura não decide sozinha. Richards e Ford dão o mesmo conselho, com três testes: custo, efeito em outros times e segurança (p. 287-288).

## 3. Preencha as seções

| Seção | A partir do nível | Uma boa resposta | Um sinal de problema |
|---|---|---|---|
| Contexto | 1 | O que obriga a escolher agora, com um número | "Para modernizar a plataforma" |
| Decisão | 1 | Uma frase com verbo: "Guardamos X em Y" | "Talvez devêssemos considerar" |
| Consequências | 1 | Também o que piora | Só notícia boa |
| Opções | 3 | Pelo menos duas, cada uma com o motivo da recusa | Uma opção real e outra que ninguém queria |
| Custo | 4 | Três anos, com as pessoas incluídas | Só o preço da licença |
| Privacidade | 4 | De quem é o dado, onde fica, quem lê, por quanto tempo | "Tratado com segurança" |

A partir do nível 4, o hub também pede **evidência**: um teste, uma medida ou uma auditoria, em um registro próprio. Evidência rejeitada não conta.

Três hábitos ajudam mais do que um texto maior:

1. **Diga por quê, não só o quê.** O quê dá para ler no código.
2. **Dê também o motivo de negócio.** Se nenhum custo, prazo, risco ou usuário ganha algo, pergunte se a decisão é mesmo necessária.
3. **Diga qual é o sinal de que está na hora de mudar.** Toda [decisão deste repositório](adr) termina com um.

## 4. Pergunte antes de decidir

A partir do nível 3, abra primeiro uma pergunta, do tipo `rfc`. Coloque a data de encerramento no texto. Uma pergunta sem data fica aberta para sempre.

```sh
curl http://127.0.0.1:8000/records -H "x-api-key: $KEY" -H "content-type: application/json" \
  -d '{"kind": "rfc", "title": "Um só jeito de fazer login?", "sections": {"context": "Três times fizeram três. Comentários até 15 de fevereiro de 2027."}}'
```

Quando ela encerrar, escreva a decisão e relacione os dois registros.

## 5. Aprove, com data de início

Outra pessoa aceita e diz a partir de quando vale: hoje ou depois, nunca no passado. Use o número que a sua proposta recebeu. Aprovação e vigência são duas datas: veja a [decisão 0008](adr/0008-two-dates.md).

```sh
curl http://127.0.0.1:8000/records/ADR-L3-0004/decision -H "x-api-key: $APPROVER_KEY" -H "content-type: application/json" \
  -d '{"status": "accepted", "reason": "Dois times testaram por um mês.", "effective_from": "2027-03-01T00:00:00Z"}'
```

Depois avise as pessoas afetadas, e só elas. A mensagem leva o link. O texto da decisão fica em um lugar só.

## 6. Mude sem reescrever

Um registro aceito nunca é editado. Escreva outro, consiga o aceite e deixe que ele substitua o antigo. O antigo continua respondendo pelos dias dele. Um nível menor não substitui um maior.

**Uma exceção** também é uma decisão, com data de fim no texto. Sem data de fim, ela é uma mudança da regra: proponha essa mudança.

## Uma página para copiar

```text
Título: um verbo e um objeto
Nível: 1 2 3 4 5, porque alcança ...
Contexto: hoje ..., e até ... precisamos escolher porque ...
Decisão: nós ...
Consequências: melhora ...; piora ...; o risco que aceitamos é ...
Opções (3+): A perdeu porque ...; B perdeu porque ...
Custo (4+): ... em três anos, com as pessoas incluídas
Privacidade (4+): de quem é o dado ..., onde ..., quem lê ..., até ...
Evidência (4+): EVIDENCE-...
Hora de mudar quando: ...
```

A seguir: [conduza uma revisão](review-guide.md) ou [veja de onde vêm os conselhos](books.md).
