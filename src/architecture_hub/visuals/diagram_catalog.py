"""diagram_catalog.py - which visual answers which question (the engine's chooser).

Success KPI for every artifact: be visual and explanatory, so the reader understands and decides faster.
pick(need) ranks the catalogue for a plain-language need (English or Portuguese) and says why; why(spec) gives the
one-line job of a spec's visual for the 'why this visual' line under each figure.
"""
from __future__ import annotations

import re
import unicodedata

# id, engine spec hint, job (en, pt), use when, avoid when, data needed, template, keywords (en + pt, accent-free)
CATALOG = [
    {"id": "stat", "spec": "stat tile (HTML, not a chart)", "job": ("one headline number and its change", "um número principal e a sua variação"),
     "use": "a single KPI, a count that matters today, a date", "avoid": "several numbers to compare (use a bar chart)",
     "data": "value, label, change", "template": "", "kw": "kpi number headline single total how many count today metric numero indicador quantos total"},
    {"id": "c4-context", "spec": "layout flow, kinds person/platform/external/source, one boundary group",
     "job": ("who and what sits around our system, and the boundary", "quem e o que fica em volta do sistema, e a fronteira"),
     "use": "first view for a new audience; scope; integrations", "avoid": "internal components (use a container/flow view)",
     "data": "nodes(person, systems), edges(label = what flows), groups(boundary)", "template": "",
     "kw": "context c4 landscape around boundary scope integrations systems users who uses contexto fronteira sistemas em volta quem usa integracoes visao geral"},
    {"id": "flow", "spec": "layout flow (columns), kinds by layer, labelled edges",
     "job": ("how the parts connect and where data or work moves", "como as partes se ligam e por onde o dado ou o trabalho passa"),
     "use": "container view, pipelines, lineage, integrations end to end", "avoid": "more than ~25 boxes in one view (split: overview + zoom views)",
     "data": "nodes(kind, sub, icon), edges(from, to, label, kind)",
     "kw": "chega chegam caminho dado vai passa origem destino flow pipeline lineage container data flow architecture connect integration end to end where data goes fluxo pipeline linhagem arquitetura conecta integracao ponta a ponta por onde passa"},
    {"id": "layers", "spec": "layout bands (one lane per layer)",
     "job": ("which layer does what, and the one-way rules between layers", "o que cada camada faz e as regras de uma via entre camadas"),
     "use": "medallion (bronze/silver/gold), ArchiMate business/application/technology, tiers", "avoid": "time order (use a process or timeline)",
     "data": "groups = layers, nodes per group, edges between layers",
     "kw": "layers layered medallion bronze silver gold tiers archimate togaf business application technology camadas medalhao"},
    {"id": "cloud", "spec": "layout flow + nested groups (cloud > account > region > VPC > subnet) + AWS icons",
     "job": ("where things run: accounts, regions, networks", "onde as coisas rodam: contas, regiões, redes"),
     "use": "deployment, cost or security reviews, cloud topology", "avoid": "business audiences (use context or layers)",
     "data": "groups with parent, nodes with aws/* icons, edges",
     "kw": "roda rodam contas regioes aws onde roda cloud aws azure deployment account region vpc subnet infrastructure topology where it runs nuvem conta regiao infraestrutura topologia implantacao"},
    {"id": "network", "spec": "same as cloud, edges labelled with protocol and port",
     "job": ("which connection is allowed, on which port and path", "qual conexão é permitida, em que porta e caminho"),
     "use": "firewall and DNS requests, private connections, access requests", "avoid": "logical data flow (use flow)",
     "data": "nested groups, nodes, edges(label 'TLS 443', kind access)",
     "kw": "network connection port firewall dns privatelink tls connectivity rede conexao porta acesso conectividade"},
    {"id": "capability", "spec": "layout tiles (groups of tiles)",
     "job": ("what we have, grouped, and where the gaps are", "o que temos, agrupado, e onde estão as lacunas"),
     "use": "capability maps, source landscapes, BIAN service domains, coverage", "avoid": "flows and dependencies (use flow)",
     "data": "groups, nodes (kind shows status or type)",
     "kw": "capability map landscape domains inventory coverage portfolio bian service domains catalogue mapa capacidades dominios inventario cobertura portfolio fontes"},
    {"id": "zones", "spec": "layout flow with control edges and zone kinds",
     "job": ("what data may go where, and where it is stopped", "que dado pode ir para onde, e onde ele é barrado"),
     "use": "PII by layer, security zones, access model", "avoid": "", "data": "nodes per zone, control edges",
     "kw": "pii security privacy zones masking access model sensitive compliance seguranca privacidade mascara dados sensiveis acesso"},
    {"id": "process", "spec": "layout flow, numbered step nodes, one row",
     "job": ("the steps, in order, and who owns each", "os passos, em ordem, e quem é dono de cada um"),
     "use": "golden path, onboarding, runbook, how-to", "avoid": "many actors exchanging messages (use sequence)",
     "data": "nodes '1. ...', edges in order, groups for phases",
     "kw": "process steps procedure how to golden path onboarding runbook workflow passos processo procedimento como fazer etapas"},
    {"id": "sequence", "type": "sequence", "spec": "type sequence",
     "job": ("who talks to whom, in what order", "quem fala com quem, e em que ordem"),
     "use": "approvals, access requests, API calls, hand-offs", "avoid": "more than ~7 actors (split)",
     "data": "participants, messages(from, to, label, kind sync|async|return), frames",
     "kw": "sequence order interaction approval request handoff api call who asks who messages sequencia ordem aprovacao pedido chamado interacao quem pede"},
    {"id": "state", "type": "state", "spec": "type state",
     "job": ("the statuses a thing goes through and what moves it", "os status por que algo passa e o que o faz mudar"),
     "use": "ticket lifecycle, data quality status, release states", "avoid": "work by owner (use kanban)",
     "data": "states(col,row,initial,final), transitions(label)", "template": "",
     "kw": "muda mudar chamado status transicao passa por state lifecycle status transitions machine workflow states ciclo de vida estados status transicao"},
    {"id": "er", "type": "er", "spec": "type er",
     "job": ("which entities exist, their keys and how they relate", "quais entidades existem, suas chaves e como se relacionam"),
     "use": "data models, gold design, configs, contracts", "avoid": "data movement (use flow)",
     "data": "entities(fields pk/fk), rels(card 1:n)", "template": "",
     "kw": "data model entity entities er schema tables keys relationship cardinality modelo de dados entidade tabelas chaves esquema relacionamento"},
    {"id": "timeline", "type": "timeline", "spec": "type timeline",
     "job": ("phases and milestones over months", "fases e marcos ao longo dos meses"),
     "use": "roadmap with dates, plan for executives", "avoid": "many small tasks (use gantt)",
     "data": "lanes, items(start, end | milestone), today",
     "kw": "fases marco quando acontece timeline roadmap milestones phases months plan dates go no-go linha do tempo marcos fases meses plano datas"},
    {"id": "gantt", "type": "gantt", "spec": "type gantt",
     "job": ("which task runs when, what is due and what depends on what", "qual tarefa roda quando, o que vence e o que depende do quê"),
     "use": "deadlines, sprint plan, task windows, dependencies", "avoid": "undated priorities (use roadmap)",
     "data": "groups, tasks(start, end), milestones, deps, today", "template": "",
     "kw": "vence vencem vencimento quando prazo depende dependencia janela datas tarefa entrega entregas gantt schedule deadlines due dates tasks plan dependencies critical path cronograma prazos datas limite tarefas dependencias caminho critico"},
    {"id": "roadmap", "type": "roadmap", "spec": "type roadmap",
     "job": ("what comes now, next and later, without exact dates", "o que vem agora, depois e mais tarde, sem datas exatas"),
     "use": "now/next/later, story maps (activities x releases), release slices", "avoid": "committed dates (use timeline or gantt)",
     "data": "columns, lanes, items", "template": "",
     "kw": "now next later roadmap priorities story map release slices backlog order agora proximo depois prioridades mapa de historias fatias"},
    {"id": "kanban", "type": "kanban", "spec": "type kanban",
     "job": ("what is waiting, in progress or blocked, and on whom", "o que está esperando, em andamento ou travado, e com quem"),
     "use": "work by status, RAID logs (risks, actions, issues, dependencies), WIP", "avoid": "trend over time (use a chart)",
     "data": "columns, cards(col, tag, due, kind)", "template": "",
     "kw": "travado travada parado esperando alguem pendente fila situacao kanban board status backlog wip tickets raid risks actions issues dependencies blocked waiting quadro status bloqueado esperando riscos acoes problemas"},
    {"id": "matrix", "type": "matrix", "spec": "type matrix",
     "job": ("who owns, does or approves each thing", "quem é dono, faz ou aprova cada coisa"),
     "use": "people view (owns, does, consulted, informed), ownership, CRUD, capability x system", "avoid": "bare R/A/C/I letters in cells (write owns, does, consulted, informed)", "data": "rows, cols, cells{'row|col': value}, legend{value: words}, width, labelWidth",
     "kw": "aprova aprovador responsavel dono raci ownership owner responsible accountable who does what crud matrix responsibilities dono responsavel quem faz o que matriz papeis"},
    {"id": "tree", "type": "tree", "spec": "type tree",
     "job": ("how a whole breaks down into parts", "como um todo se divide em partes"),
     "use": "org charts, WBS, goal/OKR trees, epic -> story decomposition", "avoid": "many cross-links (use flow)",
     "data": "nodes(parent)", "template": "",
     "kw": "tree hierarchy org chart wbs breakdown decomposition okr goal tree epics stories arvore hierarquia organograma decomposicao objetivos"},
    {"id": "radial", "type": "radial", "spec": "type radial",
     "job": ("who is around one person or system, and what each relationship is for", "quem está em volta de uma pessoa ou sistema, e para que serve cada relação"),
     "use": "stakeholder maps, 'who to ask for what', integration hubs", "avoid": "ranking people (keep it factual)",
     "data": "center, nodes(ring, rel)", "template": "",
     "kw": "pedir ajuda contato quem procurar stakeholders people who to ask relationships network ego map team contacts pessoas a quem pedir partes interessadas rede relacionamentos time contatos"},
    {"id": "progress", "type": "progress", "spec": "type progress",
     "job": ("how far each epic or workstream is, and its RAG status", "quanto cada épico ou frente avançou, e o seu status RAG"),
     "use": "status reports, steering updates, epic progress", "avoid": "RAG without a written rule (always state the rule)",
     "data": "items(done, doing, total, rag, due), rule", "template": "",
     "kw": "avancou avanco percentual progress status rag red amber green epics workstreams percent complete health report progresso status epicos frentes andamento saude relatorio"},
    {"id": "chart-line", "type": "chart", "mode": "line", "spec": "type chart, mode line",
     "job": ("how a measure changes over time", "como uma medida muda ao longo do tempo"),
     "use": "burnup (scope vs done), cost trend, usage trend", "avoid": "few points or categories without order (use bars)",
     "data": "x[dates], series[name, values], ref", "template": "",
     "kw": "trend over time burnup burndown evolution growth cost trend usage trend line tendencia ao longo do tempo evolucao crescimento linha custo uso"},
    {"id": "chart-bar", "type": "chart", "mode": "bar", "spec": "type chart, mode bar",
     "job": ("how quantities compare across categories or periods", "como as quantidades se comparam entre categorias ou períodos"),
     "use": "throughput per week, velocity, cost per app, counts", "avoid": "parts of one whole with few parts (donut) or continuous trends (line)",
     "data": "x[categories], series", "template": "",
     "kw": "compare comparison bar throughput velocity per week per app ranking counts quantities comparar barras vazao velocidade por semana ranking quantidades"},
    {"id": "chart-area", "type": "chart", "mode": "area", "spec": "type chart, mode area (stacked)",
     "job": ("how the mix of a total changes over time", "como a composição de um total muda com o tempo"),
     "use": "cumulative flow (CFD), cost mix over time", "avoid": "more than 4 bands",
     "data": "x[dates], series (stacked)", "template": "",
     "kw": "cumulative flow cfd stacked area composition mix over time fluxo cumulativo area empilhada composicao"},
    {"id": "chart-donut", "type": "chart", "mode": "donut", "spec": "type chart, mode donut",
     "job": ("how one whole splits into a few parts", "como um todo se divide em poucas partes"),
     "use": "status mix, share of tickets, budget split (2 to 6 parts)", "avoid": "more than 6 parts or comparing wholes (use bars)",
     "data": "x[parts], series[values]", "template": "",
     "kw": "share split part of whole percentage mix distribution proportion pie donut fatia proporcao distribuicao porcentagem divisao"},
    {"id": "heatmap", "type": "heatmap", "spec": "type heatmap",
     "job": ("where intensity concentrates across two dimensions", "onde a intensidade se concentra em duas dimensões"),
     "use": "deadline or capacity load per week, coverage, usage by domain x month", "avoid": "exact values that must be read precisely (table)",
     "data": "rows, cols, values[[]]", "template": "",
     "kw": "heatmap load capacity intensity concentration per week calendar coverage density carga capacidade intensidade concentracao calendario cobertura"},
    {"id": "sankey", "type": "sankey", "spec": "type sankey",
     "job": ("how volumes flow from one set of categories to another", "como volumes fluem de um conjunto de categorias para outro"),
     "use": "tickets by epic -> month -> status, data volumes by source -> layer, cost allocation", "avoid": "flows without volumes (use flow)",
     "data": "nodes(col), links(from, to, value)", "template": "",
     "kw": "vao mes meses volume fluxo de para onde vai sankey flow volumes allocation breakdown from to distribution split funnel fluxo volumes alocacao de para distribuicao funil"},
    {"id": "quadrant", "type": "quadrant", "spec": "type quadrant (grid 2 or 3)",
     "job": ("which items fall where on two criteria", "onde cada item cai em dois critérios"),
     "use": "value x effort, urgency x importance, risk matrix (likelihood x impact), who acts x when", "avoid": "axes without a written rule",
     "data": "x, y, points(x,y | cx,cy), zones, cells", "template": "",
     "kw": "2x2 quadrant prioritise prioritize value effort urgency importance risk matrix likelihood impact trade-off quadrante priorizar valor esforco urgencia importancia matriz de risco probabilidade impacto"},
    {"id": "kpis", "type": "kpis", "spec": "type kpis", "job": ("the few numbers that matter, with their change", "os poucos números que importam, com a variação"),
     "use": "first screen of a status page or deck; KPI rows", "avoid": "more than 6 tiles", "data": "items(label, value, unit, delta, spark)", "template": "",
     "kw": "kpi kpis numbers headline tiles scorecard metrics summary at a glance numeros principais indicadores resumo placar cartoes"},
    {"id": "bullet", "type": "bullet", "spec": "type bullet", "job": ("how a measure compares with its target", "como uma medida se compara com a meta"),
     "use": "KPI vs target, pace needed vs actual", "avoid": "gauges/speedometers (bullet replaces them)", "data": "rows(value, target, ranges)", "template": "",
     "kw": "target goal pace versus actual bullet gauge meta alvo ritmo necessario atual versus velocimetro"},
    {"id": "burndown", "type": "chart", "mode": "line", "spec": "type chart, mode line, series remaining + ideal (dash)",
     "job": ("how much work remains against the ideal line", "quanto trabalho falta frente à linha ideal"),
     "use": "sprint or release burndown, remaining tickets to a date", "avoid": "scope that changes a lot (use burnup)", "data": "x[dates], series remaining (None for future), ideal (dash)", "template": "",
     "kw": "burndown remaining work left ideal line sprint release falta restante trabalho restante linha ideal queima"},
    {"id": "waterfall", "type": "waterfall", "spec": "type waterfall", "job": ("how a start value becomes an end value, step by step", "como um valor inicial vira o final, passo a passo"),
     "use": "scope bridge, cost bridge, budget changes, variance", "avoid": "unrelated categories (use bars)", "data": "steps(label, value, total)", "template": "",
     "kw": "escopo mudou cresceu itens de para waterfall bridge variance from to change breakdown increase decrease ponte cascata variacao de para aumento reducao"},
    {"id": "decision", "type": "decision", "spec": "type decision", "job": ("which option wins on the criteria that matter", "qual opção vence nos critérios que importam"),
     "use": "weighted decision matrix, vendor or design choices, ADR options (Harvey balls)", "avoid": "scores without a written basis",
     "data": "criteria(name, weight), options(name, scores 0..4, chosen)", "template": "",
     "kw": "decision matrix options criteria weighted score compare alternatives choose harvey adr pugh matriz de decisao opcoes criterios pesos escolher alternativas"},
    {"id": "funnel", "type": "funnel", "spec": "type funnel", "job": ("where things drop off between stages", "onde as coisas ficam pelo caminho entre etapas"),
     "use": "conversion, pipeline of sources or leads, adoption", "avoid": "stages that are not a subset of the previous", "data": "stages(label, value)", "template": "",
     "kw": "param parar caminho ficam pelo caminho onde param funnel conversion drop-off pipeline stages leads adoption funil conversao etapas perdas adocao"},
    {"id": "pyramid", "type": "pyramid", "spec": "type pyramid", "job": ("what sits on top of what: precedence or hierarchy", "o que fica acima do quê: precedência ou hierarquia"),
     "use": "rule precedence, priorities, maturity layers", "avoid": "sequences (use chevrons)", "data": "levels(label, sub) top first", "template": "",
     "kw": "pyramid hierarchy precedence priority levels foundation piramide hierarquia precedencia prioridade niveis base"},
    {"id": "cycle", "type": "cycle", "spec": "type cycle", "job": ("a loop that repeats and feeds itself", "um ciclo que se repete e se alimenta"),
     "use": "feedback loops, PDCA, flywheels, rituals", "avoid": "one-off processes (use chevrons)", "data": "steps(label, sub), center", "template": "",
     "kw": "cycle loop repeat iterative feedback flywheel pdca recurring ciclo repete iterativo retroalimentacao recorrente"},
    {"id": "chevrons", "type": "chevrons", "spec": "type chevrons", "job": ("the big phases, in order, at a glance", "as grandes fases, em ordem, num relance"),
     "use": "value chain, phases of a plan, high-level process for executives", "avoid": "detailed flows with branches (use flow)", "data": "steps(label, sub)", "template": "",
     "kw": "phases value chain stages high-level process journey from data to value fases cadeia de valor etapas do dado ao valor jornada"},
    {"id": "venn", "type": "venn", "spec": "type venn", "job": ("what two or three groups share", "o que dois ou três grupos têm em comum"),
     "use": "shared ownership, overlapping scope, capability overlap", "avoid": "more than 3 sets", "data": "sets(label, sub), overlaps", "template": "",
     "kw": "venn overlap shared common intersection both sobreposicao em comum intersecao compartilhado"},
    {"id": "fishbone", "type": "fishbone", "spec": "type fishbone", "job": ("the causes behind one problem, by category", "as causas de um problema, por categoria"),
     "use": "root cause analysis, post-mortems, blockers", "avoid": "", "data": "effect, categories(label, causes[])", "template": "",
     "kw": "root cause fishbone ishikawa why causes problem blockers post-mortem causa raiz espinha de peixe por que causas problema bloqueios"},
    {"id": "iceberg", "type": "iceberg", "spec": "type iceberg", "job": ("the visible result versus the hidden work under it", "o resultado visível versus o trabalho escondido"),
     "use": "explaining effort to executives, hidden dependencies", "avoid": "", "data": "above[], below[]", "template": "",
     "kw": "iceberg hidden visible effort underneath invisible work escondido visivel esforco por baixo trabalho invisivel"},
    {"id": "staircase", "type": "staircase", "spec": "type staircase", "job": ("the levels to climb and where each item stands", "os degraus a subir e onde cada item está"),
     "use": "maturity models, stage gates, 'you are here'", "avoid": "", "data": "steps, markers(at, label)", "template": "",
     "kw": "maturity levels staircase stage gates you are here progression maturidade niveis escada degraus voce esta aqui progressao"},
    {"id": "compare", "type": "compare", "spec": "type compare", "job": ("what changes from before to after", "o que muda de antes para depois"),
     "use": "as-is vs to-be, before/after a decision, old vs new plan", "avoid": "", "data": "columns(title, items[])", "template": "",
     "kw": "o que mudou mudou antes e depois before after as-is to-be change old new transformation antes depois atual futuro mudanca velho novo transformacao"},
    {"id": "canvas", "type": "canvas", "spec": "type canvas (swot | bmc | grid)", "job": ("a structured one-page view: strengths, weaknesses, opportunities, threats or a business model", "uma visão de uma página: forças, fraquezas, oportunidades, ameaças ou modelo de negócio"),
     "use": "SWOT, business model canvas, lean canvas, 2x2 text grids", "avoid": "", "data": "cells(title, items[])", "template": "",
     "kw": "swot strengths weaknesses opportunities threats business model canvas lean canvas forcas fraquezas oportunidades ameacas modelo de negocio"},
    {"id": "options", "type": "options", "spec": "type options", "job": ("the options under consideration, side by side, and what each needs", "as opções na mesa, lado a lado, e o que cada uma pede"),
     "use": "decision papers, steering asks, trade-off slides", "avoid": "a recommendation without the options", "data": "options(title, points[], needs, owner, recommended)", "template": "",
     "kw": "options alternatives trade-off recommendation choice paths exits opcoes alternativas recomendacao caminhos saidas escolha"},
    {"id": "mindmap", "type": "mindmap", "spec": "type mindmap", "job": ("everything about one topic, grouped around it", "tudo sobre um tema, agrupado em volta dele"),
     "use": "scoping, onboarding maps, glossary maps, brainstorm results", "avoid": "flows and order (use chevrons or flow)", "data": "center, branches(label, children[])", "template": "",
     "kw": "mind map mindmap topic map brainstorm scope overview onboarding mapa mental mapa do tema brainstorm escopo visao geral onboarding"},
    {"id": "table", "spec": "HTML table (not a chart)", "job": ("exact values to look up", "valores exatos para consultar"),
     "use": "many precise values, lists to scan", "avoid": "a pattern or trend (chart it)", "data": "rows", "template": "",
     "kw": "table list lookup exact values details registry tabela lista consulta valores exatos detalhes"},
]

# Reading key (every figure carries one, in smaller text): the visual's name and how to read it, (en, pt).
# The figure adds what it represents from spec["represents"] (fallback: subtitle, then the job above).
NAME = {
    "stat": ("Stat tile", "Número em destaque"), "c4-context": ("C4 context view", "Visão C4 de contexto"),
    "flow": ("Flow diagram", "Diagrama de fluxo"), "layers": ("Layered view", "Visão em camadas"),
    "cloud": ("Deployment topology", "Topologia de implantação"), "network": ("Network view", "Visão de rede"),
    "capability": ("Capability map", "Mapa de capacidades"), "zones": ("Data zones", "Zonas de dados"),
    "process": ("Process steps", "Passo a passo"), "sequence": ("Sequence diagram", "Diagrama de sequência"),
    "state": ("State machine", "Máquina de estados"), "er": ("Entity-relationship diagram", "Diagrama entidade-relacionamento"),
    "timeline": ("Timeline", "Linha do tempo"), "gantt": ("Gantt chart", "Gráfico de Gantt"),
    "roadmap": ("Roadmap", "Roadmap"), "kanban": ("Kanban board", "Quadro kanban"),
    "matrix": ("Matrix", "Matriz"), "tree": ("Tree", "Árvore"), "radial": ("Radial map", "Mapa radial"),
    "progress": ("Progress bars", "Barras de progresso"), "chart-line": ("Line chart", "Gráfico de linhas"),
    "chart-bar": ("Bar chart", "Gráfico de barras"), "chart-area": ("Stacked area chart", "Gráfico de áreas empilhadas"),
    "chart-donut": ("Donut chart", "Gráfico de rosca"), "heatmap": ("Heatmap", "Mapa de calor"),
    "sankey": ("Sankey diagram", "Diagrama Sankey"), "quadrant": ("Quadrant chart", "Quadrante"),
    "kpis": ("KPI tiles", "Indicadores (KPIs)"), "bullet": ("Bullet chart", "Gráfico bullet"),
    "burndown": ("Burndown chart", "Gráfico de burndown"), "waterfall": ("Waterfall chart", "Gráfico em cascata"),
    "decision": ("Decision matrix", "Matriz de decisão"), "funnel": ("Funnel", "Funil"), "pyramid": ("Pyramid", "Pirâmide"),
    "cycle": ("Cycle", "Ciclo"), "chevrons": ("Chevron process", "Processo em chevrons"), "venn": ("Venn diagram", "Diagrama de Venn"),
    "fishbone": ("Fishbone (Ishikawa)", "Espinha de peixe (Ishikawa)"), "iceberg": ("Iceberg", "Iceberg"),
    "staircase": ("Staircase", "Escada"), "compare": ("Before and after", "Antes e depois"), "canvas": ("Canvas", "Canvas"),
    "options": ("Options", "Opções"), "mindmap": ("Mind map", "Mapa mental"), "table": ("Table", "Tabela"),
}
READ = {
    "stat": ("the big number is the value now; the line below says how it changed", "o número grande é o valor agora; a linha de baixo diz como mudou"),
    "c4-context": ("each box is a system or a person, coloured by kind; arrows show what flows and which way", "cada caixa é um sistema ou uma pessoa, com a cor do tipo; as setas mostram o que flui e para onde"),
    "flow": ("read top to bottom; boxes are systems or steps; arrows carry data or work, and their labels sit beside them", "leia de cima para baixo; caixas são sistemas ou etapas; setas levam dado ou trabalho, e o rótulo fica ao lado da seta"),
    "layers": ("each band is a layer; arrows only cross bands in the allowed direction", "cada faixa é uma camada; as setas só cruzam faixas no sentido permitido"),
    "cloud": ("boxes inside boxes are cloud, account, region and network; each item sits where it runs", "caixas dentro de caixas são nuvem, conta, região e rede; cada item fica onde roda"),
    "network": ("each arrow is an allowed connection, labelled with protocol and port", "cada seta é uma conexão permitida, com protocolo e porta"),
    "capability": ("each tile is one capability or item, grouped by area; colour shows its kind or status", "cada bloco é uma capacidade ou item, agrupado por área; a cor mostra o tipo ou a situação"),
    "zones": ("boxes are zones; arrows show where data may go; control arrows mark where it is stopped or masked", "caixas são zonas; setas mostram para onde o dado pode ir; setas de controle marcam onde é barrado ou mascarado"),
    "process": ("follow the numbers; each box is one step", "siga os números; cada caixa é um passo"),
    "sequence": ("each column is a person or system; read top to bottom; solid arrows ask, dashed arrows answer", "cada coluna é uma pessoa ou sistema; leia de cima para baixo; seta cheia pede, seta tracejada responde"),
    "state": ("each box is a state; arrows are the events that move an item to the next state", "cada caixa é um estado; as setas são os eventos que levam o item ao estado seguinte"),
    "er": ("each box is a table and its columns (PK key, FK link); lines join related tables: crow's foot = many, bar = one", "cada caixa é uma tabela e suas colunas (PK chave, FK ligação); linhas unem tabelas: pé de galinha = muitos, barra = um"),
    "timeline": ("time runs left to right; bars are periods, diamonds are milestones, the dashed line is today", "o tempo corre da esquerda para a direita; barras são períodos, losangos são marcos, a linha tracejada é hoje"),
    "gantt": ("one row per task; the bar runs from start to due date; diamonds are milestones, the dashed line is today", "uma linha por tarefa; a barra vai do início ao prazo; losangos são marcos, a linha tracejada é hoje"),
    "roadmap": ("columns are horizons or stages; each card is one item placed in its column", "colunas são horizontes ou etapas; cada cartão é um item na sua coluna"),
    "kanban": ("each column is a status; each card is one item; work moves left to right", "cada coluna é uma situação; cada cartão é um item; o trabalho anda da esquerda para a direita"),
    "matrix": ("rows and columns cross; each cell gives the role or value for that pair (see the legend)", "linhas e colunas se cruzam; cada célula dá o papel ou valor daquele par (veja a legenda)"),
    "tree": ("the top box is the whole; each level splits it into parts", "a caixa do topo é o todo; cada nível a divide em partes"),
    "radial": ("the centre is the subject; items around it are related to it, grouped by ring and colour", "o centro é o assunto; os itens em volta se ligam a ele, agrupados por anel e cor"),
    "progress": ("each bar fills with the share done; the dot is the RAG status: green on track, amber at risk, red off track", "cada barra se enche com a parte feita; o ponto é o RAG: verde no prazo, âmbar em risco, vermelho fora"),
    "chart-line": ("time runs left to right; each line is one series; hover for exact values", "o tempo corre da esquerda para a direita; cada linha é uma série; passe o mouse para ver os valores"),
    "chart-bar": ("bar length is the value; compare lengths from the same baseline", "o comprimento da barra é o valor; compare a partir da mesma base"),
    "chart-area": ("each band is a series stacked on the one below; the top edge is the total", "cada faixa é uma série empilhada sobre a de baixo; a borda de cima é o total"),
    "chart-donut": ("each slice is a share of the whole; the centre gives the total", "cada fatia é uma parte do todo; o centro dá o total"),
    "heatmap": ("rows and columns cross; a stronger colour means more; the number is the count", "linhas e colunas se cruzam; cor mais forte é mais; o número é a contagem"),
    "sankey": ("each band joins two categories; its width is the quantity; read left to right", "cada faixa liga duas categorias; a largura é a quantidade; leia da esquerda para a direita"),
    "quadrant": ("each dot is placed by two criteria (the axes); its quadrant says what to do with it", "cada ponto fica por dois critérios (os eixos); o quadrante diz o que fazer com ele"),
    "kpis": ("each tile is one indicator: value now, target and trend", "cada bloco é um indicador: valor agora, meta e tendência"),
    "bullet": ("the bar is the actual value, the mark is the target, the grey bands are the poor, fair and good ranges", "a barra é o valor real, o traço é a meta, as faixas cinza são as zonas ruim, ok e bom"),
    "burndown": ("the line is the work left; the dashed line is the ideal pace; above it means behind", "a linha é o trabalho que falta; a tracejada é o ritmo ideal; acima dela é atraso"),
    "waterfall": ("start on the left; each bar adds (blue) or removes (orange); grey bars are totals", "comece pela esquerda; cada barra soma (azul) ou tira (laranja); barras cinza são totais"),
    "decision": ("options in columns, criteria in rows; fuller circles score higher; weights multiply each criterion", "opções nas colunas, critérios nas linhas; círculos mais cheios pontuam mais; pesos multiplicam cada critério"),
    "funnel": ("each stage keeps part of the one above; the drop between stages is the loss", "cada etapa mantém parte da anterior; a queda entre etapas é a perda"),
    "pyramid": ("each level rests on the ones below; the base is the widest and most basic", "cada nível se apoia nos de baixo; a base é a mais larga e mais básica"),
    "cycle": ("follow the arrows round; the last step feeds the first again", "siga as setas em volta; o último passo alimenta o primeiro de novo"),
    "chevrons": ("phases in order, left to right; each hands over to the next", "fases em ordem, da esquerda para a direita; cada uma passa para a seguinte"),
    "venn": ("each circle is a set; overlaps hold what the sets share", "cada círculo é um conjunto; as sobreposições têm o que eles compartilham"),
    "fishbone": ("the head is the problem; each bone is a cause category with its causes", "a cabeça é o problema; cada espinha é uma categoria de causa com as suas causas"),
    "iceberg": ("above the line is what people see; below is what causes it", "acima da linha é o que se vê; abaixo é o que causa"),
    "staircase": ("each step is a stage; the marker shows where an item is now", "cada degrau é uma etapa; o marcador mostra onde o item está agora"),
    "compare": ("left is today, right is the target; each row lines up what changes", "à esquerda o hoje, à direita o alvo; cada linha alinha o que muda"),
    "canvas": ("each box is one part of the frame; read them together", "cada caixa é uma parte do quadro; leia todas juntas"),
    "options": ("one column per option with its trade-offs; the highlighted one is the recommendation", "uma coluna por opção com prós e contras; a destacada é a recomendação"),
    "mindmap": ("the centre is the topic; branches are the main ideas, leaves add detail", "o centro é o tema; os ramos são as ideias principais, as folhas trazem detalhes"),
    "table": ("one row per item; scan or sort by column", "uma linha por item; percorra ou ordene por coluna"),
}


RULES = [
    "One question per visual; the title states the finding, not the topic.",
    "Pick by the job the reader needs (pick/why), never by habit.",
    "Every visual gets a one-line takeaway under it and a 'why this visual' line on boards.",
    "At most ~12 boxes per view; bigger -> overview + one zoom per group, and the interactive page for the giant.",
    "Label every arrow with what moves; legend for kinds; sentence case.",
    "Prefer a visual to prose for sequences, structures, comparisons, trends and ownership.",
    "Colour is never the only code: add text, icon or shape; charts get a table view.",
    "Motion: entrance once, flow only on data edges, always pausable; Docs stay static.",
    "Labels in UK business English, or in the language of the reader.",
]


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


STOP = set("a o os as e de do da dos das em no na nos nas um uma para por com que se ao aos mais meu minha meus minhas the of to and in on for what how is are my our we me which this that do does are there".split())


def _stem(w: str) -> str:
    return w[:-2] if len(w) > 5 and w.endswith("es") else (w[:-1] if len(w) > 4 and w.endswith("s") else w)


def _match(w: str, toks: set) -> bool:
    if w in toks or _stem(w) in toks:
        return True
    return len(w) >= 6 and any(len(t) >= 6 and t[:5] == w[:5] for t in toks)


def pick(need: str, k: int = 3) -> list[dict]:
    """Rank the catalogue for a plain-language need. Returns [{id, score, job, use, avoid, data, spec, template, matched}]."""
    q = _norm(need)
    words = {w for w in re.findall(r"[a-z0-9\-]+", q) if w not in STOP and len(w) > 2}
    out = []
    for e in CATALOG:
        kws = _norm(e["kw"])
        toks = {_stem(t) for t in kws.split()} | set(kws.split())
        hit = sorted(w for w in words if _match(w, toks))
        score = len(hit) * 2.0
        for a, b in zip(q.split(), q.split()[1:]):
            if f"{a} {b}" in kws:
                score += 1.5
        if e["id"].split("-")[-1] in words:
            score += 2
        if score:
            out.append({"id": e["id"], "score": round(score, 1), "job": e["job"][0], "job_pt": e["job"][1], "use": e["use"], "avoid": e["avoid"],
                        "data": e["data"], "spec": e["spec"], "template": e.get("template", ""), "matched": hit})
    out.sort(key=lambda r: -r["score"])
    return out[:k] if k else out


def entry(spec_or_id) -> dict | None:
    if isinstance(spec_or_id, str):
        return next((e for e in CATALOG if e["id"] == spec_or_id), None)
    s = spec_or_id
    if s.get("visual"):
        return entry(s["visual"])
    t = s.get("type")
    if t == "chart":
        return entry("chart-" + {"stacked": "area"}.get(s.get("mode", "line"), s.get("mode", "line")))
    if t:
        return entry(t)
    lay = s.get("layout", "flow")
    if lay == "bands":
        return entry("layers")
    if lay == "tiles":
        return entry("capability")
    if any(g.get("parent") for g in s.get("groups", [])):
        return entry("cloud")
    return entry("flow")


def why(spec: dict) -> str:
    e = entry(spec)
    if not e:
        return ""
    return e["job"][1] if spec.get("lang") == "pt" else e["job"][0]


def catalog_markdown(lang: str = "en") -> str:
    i = 1 if lang == "pt" else 0
    rows = ["| visual | answers | use for | avoid | spec |", "|---|---|---|---|---|"]
    rows += [f'| {e["id"]} | {e["job"][i]} | {e["use"]} | {e["avoid"] or "-"} | {e["spec"]} |' for e in CATALOG]
    return "\n".join(rows) + "\n\nRules:\n" + "\n".join(f"- {r}" for r in RULES)


def key_parts(spec: dict) -> tuple[str, str, str, str]:
    """(lang, name, how to read, what it represents) for a figure's reading key."""
    lang = "pt" if spec.get("lang") == "pt" else "en"
    i = 1 if lang == "pt" else 0
    e = entry(spec) or {}
    eid = e.get("id", "flow")
    rep = spec.get("represents") or spec.get("subtitle") or (e.get("job") or ("", ""))[i]
    return lang, NAME.get(eid, ("Diagram", "Diagrama"))[i], READ.get(eid, ("", ""))[i], rep


assert all(e["id"] in NAME and e["id"] in READ for e in CATALOG), "every catalogue entry needs NAME and READ"

# ---------------------------------------------------------------- default view sets
# The catalogue holds more than thirty kinds of visual; a page that only draws boxes and arrows wastes it.
# For each kind of artifact, the views to plan by default: (question the view answers, visual type). Skip one only when the facts for it do not exist.
VIEW_SETS = {
    "architecture": [("the whole on one page", "hand-laid overview (diagram_hand) or flow"), ("where everything stands on a date", "situation map (diagram_hand)"),
                     ("who and what is around the system", "flow: C4 context"), ("what runs where", "flow: C4 containers, one concern per view"),
                     ("how the parts hand work on", "flow: C4 components"), ("who talks to whom, in what order", "sequence"), ("how one record lives and changes", "state"),
                     ("how the data is shaped", "er"), ("one example followed end to end", "chevrons"), ("who may read what", "matrix or heatmap"),
                     ("who does what by role, and who approves", "matrix: owns, does, consulted, informed; an approver column"),
                     ("what was chosen and what was set aside", "options or decision"), ("options side by side", "compare"), ("risks by where they bite", "tiles or quadrant"),
                     ("the plan on the calendar", "gantt or timeline"), ("a day of the pipeline", "roadmap or cycle"), ("the path in steps", "staircase or kanban"),
                     ("the numbers that prove conformance or size", "kpis, bullet or waterfall"), ("volumes moving between stages, when counted", "sankey or funnel")],
    "status": [("the numbers of the day", "kpis"), ("what is done, moving, waiting", "kanban"), ("dates and dependencies", "gantt or timeline"), ("scope against done over time", "chart: burnup or burndown"),
               ("load against capacity", "chart line or bullet"), ("where deadlines pile up", "heatmap"), ("progress by stream", "progress"), ("how many pass each stage", "funnel"),
               ("risks by likelihood and impact", "quadrant"), ("who to ask", "radial or matrix"), ("now, next, later", "roadmap"), ("why something slipped", "fishbone")],
    "decision": [("the ways out", "options"), ("options against criteria", "decision"), ("two positions side by side", "compare"), ("cost or scope bridge", "waterfall"),
                 ("effort against value", "quadrant"), ("the argument in layers", "pyramid"), ("what is visible and what is underneath", "iceberg"), ("when it lands", "timeline")],
    "panel": [("the numbers of the day", "kpis"), ("deadlines by week", "heatmap"), ("milestones", "timeline"), ("now, next, later", "roadmap"), ("what waits on whom", "kanban"),
              ("load against hours", "chart line and bullet"), ("progress by source", "progress"), ("open cards by step", "heatmap"), ("who owns what", "chart donut"),
              ("plan to done", "funnel"), ("who to ask", "radial")]}


def view_set(kind: str = "architecture") -> list[dict]:
    """The views an artifact of this kind plans by default: [{question, visual}]. kind: architecture | status | decision | panel."""
    k = (kind or "architecture").lower()
    k = next((x for x in VIEW_SETS if x.startswith(k[:4])), "architecture")
    return [{"question": q, "visual": v} for q, v in VIEW_SETS[k]]
