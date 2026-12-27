# Architecture suite, slice 1: living decisions, used by LLMs first

Status: draft 3 for approval | Date: 2026-12-27 | Owner: Sophie Pyxis

## 1. Intent

ADR Hub becomes a local-first architecture memory. Every decision lives twice: as a file in its repository and as a **digital twin** in the hub. The hub finds decisions, gives each a permanent identity, works out how they relate, asks a person only what it cannot settle, writes the answer back to the source, and compares decisions with the code and systems they govern.

**Its first users are the LLMs that people already work with,** through MCP. People talk to their own LLM and look at read-only screens.

The product answers four questions:
1. What did we decide, why, and is it in force here?
2. What does this change touch, and how do we know?
3. Where does the code or the infrastructure differ from the decision?
4. What needs a person now?

### What the real data says

Measured on 2026-12-27 over the published versions of the author's repositories:
- 74 ADRs in 9 repositories, and each has a Portuguese edition. An edition is not another decision.
- 22 name another ADR in their status line, in free words: `supersedes`, `supersedes a part of`, `completes`, `extended by`, `details replaced by`. One was replaced by two. Whole and partial replacement are both common.
- None has a machine-readable identity, level or scope.
- ADR Hub version 3 already keeps a sealed append-only history, two dates (approval and effect), accent-free search and hashed keys. Its ADR 0008 names the next need: "a decision needs a scope". This design keeps those guarantees.

## 2. Goals, non-goals, anti-goals

**Goals**
1. Connect a repository and find every ADR in it, whatever its folder or format.
2. Keep file and twin in step, in both directions, without losing an edit.
3. Ask the owner few, well-prepared questions, first thing in a session, and never the same one twice.
4. Know which decisions apply to any file, through scope.
5. Scan code against those decisions and show each difference, piece by piece.
6. Prove the value of integrations with infrastructure from more than one cloud.
7. Run on a 16 GB Mac without Docker, a cloud account or a paid API.

**Non-goals for slice 1:** live connections to real cloud accounts; pushing or merging in any repository; ArchiMate exchange; company rule packs; single sign-on.

**Anti-goals**
- A guess shown as a fact, or a guess built on another guess.
- A question whose answer was already available.
- An edit in a person's working folder that they did not expect.
- Any employer or client text, code, data or name in this repository, or private memory copied into a public one.

## 3. Decided by the owner

- Public product; back end, front end, graph, ontology and MCP; local stack, ready for any cloud.
- MCP and LLMs first; people view and do not edit screens.
- ADRs live in the repositories and in the hub as digital twins. A change in the hub changes the file. Each mapped ADR receives its identifiers in the file.
- A central agent checks each node, marks it as inferred, and asks for approval at the start of a session, after a comparison with the user's local memory.
- A confirmation returns with who, on what basis and when, and becomes a node that later evaluations use.
- Each repository has a map file, so that a full scan is not needed every time. A full scan exists and produces a difference report.
- Decisions have scope: everything, area, project, repository, and discipline.
- Identity by hash; tree and succession links.
- The graph reaches LLMs in a compact, token-based protocol, not as raw JSONL.
- The engine comes from another project of the owner: graph, ontology, language, design, executive writing and visuals. Practices are written in our own words and validated against external sources.
- One Postgres and one modular application.

## 3.1 The cycle

```
 connect -> discover -> identify -> infer -> compare with local memory
                                                        |
 later evaluations <- remember <- write to source <- confirm <- ask what is left
```

1. **Connect.** The owner registers a repository, with its area, project and disciplines if known.
2. **Discover.** Candidates come from folder names, front matter, headings and status lines, not from one fixed path. A clear match becomes a decision; a doubtful one becomes a question.
3. **Identify.** Each decision gets its hash identity (section 10.1). Editions in other languages join the same identity.
4. **Infer.** Parsers read what is written. The central agent then proposes scope, level, relations and governed code. Everything it proposes is `inferred`.
5. **Compare.** The user's LLM receives the open questions and looks in the user's own local memory for answers.
6. **Ask.** Only what still needs a person is shown.
7. **Confirm.** The answer is recorded with who, when, basis and the exact revision seen.
8. **Write.** The confirmed identity, scope and relations go into the file and the map.
9. **Remember.** The confirmation becomes a node and informs the next evaluation.

### The central agent

It is a role with its own key, a work queue and a written brief. It is not a model inside the server. By default the queue is worked by the LLM the owner already has open. A command can also run it without a session, through the owner's own Claude Code, with a limit on items per run. Rules that a program can check are always checked first.

### The pulse

The pulse is the short list of what needs a person. MCP does not let a server start a conversation on its own, so it arrives in two ways:
- a start-of-session hook in the companion plugin for Claude Code, which places it in the context before the first answer;
- for any other client, the first tool response of the day carries it as its first line.

```
#pulse 74 decisions | 61 agree with your memory | 9 settled by rule | 4 need you
Q1 case-promotion-experiment:0003 was partly replaced by 0004 and 0006. Which part still counts?
   read: "every step pays for itself" | my reading: the default price | basis: status line, e14
Q2 May I write identifiers into 16 files of case-ml-scoring-api? See the difference: h_71
+  2 more
```

(The figures are an example.) At most five questions appear at once, ordered by what they block. Questions that share one answer are grouped. "Not now" is accepted, and the question waits without repeating in that session.

### Comparing with local memory

The user's memory stays with the user. The hub sends the questions; the LLM looks in the memory it can reach and returns, for each, `agrees`, `disagrees` or `nothing found`, with one sentence and a pointer. It does not send the memory's text.
- `agrees` settles links and scope that are easy to undo, as `supported by memory`.
- `disagrees` always becomes a question, with both sides shown.
- Accepting, rejecting or replacing a decision always goes to the person.
- Nothing taken from memory is written into a repository. It stays in the hub, marked private.

### What a confirmation holds

| Part | Example |
|---|---|
| Question and answer | "Does 0004 replace all of 0003?" - "Only the look-back period" |
| Who, when, through what | the person, the time, the client, the agent and its model |
| On what basis | a passage, a rule, an earlier confirmation, or a memory pointer |
| What was seen | the revision hashes of both decisions |
| Valid until | either revision changes |

Later evaluations read it as evidence. Two limits stop errors from feeding themselves: only a person's confirmation counts as precedent, and a conclusion drawn from an inferred node stays inferred. If a revision changes, the question may return, with the earlier answer beside it.

## 3.2 Digital twins

The file and the twin hold the same decision text and the same confirmed facts. Only the hub holds inferences, confirmations, observations and history.

| State | Meaning | What happens |
|---|---|---|
| **In step** | Both have the same revision | Nothing |
| **File ahead** | The file was edited | The twin takes a new revision; links on changed passages are checked again |
| **Twin ahead** | A change was confirmed in the hub | The file is written |
| **Both changed** | Each moved from the last common revision | Never merged silently: both versions and their base go to the pulse |
| **File missing** | It was deleted or moved | A move is followed by its identifier; a deletion becomes a question |

If a file says "accepted" and nobody confirmed it in the hub, the twin says `accepted at source` until a person confirms. On first connection, all such decisions of a repository can be confirmed with one answer.

**In the file.** One line, invisible when rendered, goes under the title. If the ADR has YAML front matter, the same fields go there under `adr_hub`.

```
<!-- adr-hub id=D-7f3a9c2e41b0 scope=repository disciplines=data supersedes=D-e5520c7f9d14 -->
```

Every language edition carries the same `id`. When one edition changes, the others are reported as behind.

**How files are written.** Each repository has a mode.
- `branch` (default): the change is committed on a branch `adr-hub/<topic>` through a separate Git worktree, so the person's open files are never touched.
- `direct`: the change is committed on the current branch, only when the working folder is clean.

The hub shows the difference first and writes after a yes. It runs the repository's own declared checks when there are any. It never pushes and never merges; the person or their LLM does.

**The map file.** `.adr-hub/map` is written in the compact notation, one line per record, sorted, so that Git can compare and merge it.

```
#map/1 repo=S-52b1c09e77aa commit=ecc7ba3 area=credit project=scoring
D-7f3a9c2e41b0 0001 docs/adr/0001-model-as-json.md r-c04d11e8a92f accepted ed=docs/pt-BR/adr/0001-model-as-json.md
  governs src/scoring_api/model.json
  governs src/scoring_api/score.py#score
path tools/** disciplines=devops
```

It holds confirmed facts only and can be rebuilt from the files and the hub. Because it names a commit, the hub asks Git for what changed since then and reads only those files. Code is anchored by path and symbol, not by line number. In a conflict, the ADR file wins over the map.

## 3.3 Scope: where a decision counts

Scope has two independent parts.

| Part | Values |
|---|---|
| **Where** | `everything` > `area` > `project` > `repository` > `path` |
| **Discipline** | any set of: code, architecture, data, security, devops, mobile, front end, back end, AI, integration, business; or all |

The owner can add disciplines. A decision applies to a file when the file is inside its **where** and shares a discipline.

- **Broad decisions** live as files in one repository chosen as the central base. The same twin rules apply to it.
- **The broader decision binds.** A narrower one may add or tighten. If it contradicts, it needs an exception: a link with a reason, an approver and an end date. Without one, the conflict goes to the pulse.
- **Level follows reach.** The five existing levels are proposed from scope: path 1, repository 2, project 3, area 4, everything 5. A person may change it. The existing rules on sections, evidence and a second person still follow the level.
- **Effect** keeps its two dates, so "in force" always means here, for this discipline, on this day.

## 3.4 Scanning code against decisions

**Everyday check.** Looks only at files changed since the map's commit and the decisions that apply to them.

**Full scan.** Reads every tracked file, on request. For each file it works out which local, project, area and global decisions apply, then checks in two steps:
1. **Rules:** patterns, imports, dependencies, configuration and infrastructure. The result is certain within what the rule states.
2. **Agent reading:** for decisions no rule can express. The result is `suspected` until a person confirms it. In a study of 980 ADRs, models did well on explicit, code-level decisions and worse on implicit and deployment ones ([2602.07609](https://arxiv.org/abs/2602.07609)).

The scan also reports the reverse: code that no decision covers, and decisions with no code found. It can stop and continue, and it skips secrets, generated files and binaries.

**The difference report** is a folder in `.adr-hub/reports/<date>/`, ignored by Git by default because it may describe a weakness:
- `differences.md`, with each case piece by piece;
- `fixes.patch`, a proposed change for the cases where fixing the code is the clear choice; it is never applied by itself;
- `results.sarif`, the OASIS format that [GitHub code scanning reads](https://docs.github.com/en/code-security/concepts/code-scanning/sarif-files).

```
## 1 of 6 | broken by rule | case-x/src/load.py:41-44 | applies: global, data
D-19be07aa53c1 "Contract as data": every table is read through its contract
-   df = pd.read_csv(path)
+   df = read_with_contract("sales", path)
Choose: fix the code | record an exception | replace the decision
```

Every case ends in one of those three choices, and the choice becomes a confirmation.

## 4. What integrations are for

An integration earns its place by doing at least one of these jobs for a decision.

| Job | Question it answers | Example |
|---|---|---|
| **Discover** | What exists that nobody wrote down? | A database in a region no decision mentions |
| **Verify** | Does reality match the decision? | "All storage is encrypted" checked against the inventory |
| **Trace** | Which work and code carried it out? | Decision -> ticket -> pull request -> resource |
| **Prevent** | Does this change break a decision? | A check in the pipeline before the merge |
| **Reach** | Which data and processes are downstream? | A source system change reaches three reports |
| **Translate** | Do two platforms mean the same thing? | "Customer" in the CRM, the ERP and the data platform |

Two research results shape this:
- In a study of 980 ADRs, models judged explicit, code-level decisions well, but infrastructure and deployment decisions made up 42% of the misjudged cases ([2602.07609](https://arxiv.org/abs/2602.07609)). **So infrastructure decisions are checked by rules over inventory data, not by asking a model.**
- An industrial case study found that detecting inconsistencies did not by itself get them removed ([IBM Research](https://research.ibm.com/publications/assessing-architectural-drift-in-commercial-software-development-a-case-study)). **So a finding always names the decision, its owner and the choice to be made: fix reality or supersede the decision.**

## 5. Three ways in

| Lane | How it works | Strength | Limit |
|---|---|---|---|
| **A. Carried by the agent** | The person's LLM reads a system through that system's own MCP server, with that person's permissions, and records what it saw in the hub | Works at once with any system that has an MCP server; the hub needs no credential | Partial by nature. It can show that something exists, never that something is absent |
| **B. From files** | The hub reads exported or versioned files: Terraform state and plans, dbt manifests, OpenLineage events, Salesforce metadata, API descriptions | Offline, repeatable, no credential, many vendors through one format | Shows what was declared or exported, not later manual changes |
| **C. Live inventory** | A read-only connector queries the vendor's own inventory service | Complete within its declared scope, so absence can be shown | Needs a credential and one connector per vendor |

Every observation records its lane, source, scope, time and completeness. A check answers:
- **broken** when a violation is seen, in any lane;
- **holds as declared** when files in lane B satisfy the rule for a named scope;
- **holds** only when a complete and fresh inventory from lane C satisfies it;
- **unknown** when data is missing, too old, or came only through lane A.

A rule about what really exists therefore stays "unknown" without lane C. "Holds as declared" is never shortened to "holds".

**In a pipeline** there is no server and no database. Accepted rules and their decision references are exported to a file committed in the target repository. The pipeline command reads that file and the plan, prints the decision that would be broken, and fails the build. Postgres stays the authority, and the export carries a version so that an old file is noticed.

**The hub writes only to registered repositories, as section 3.2 describes, and to no other external system.** When a ticket or a comment is needed, the hub drafts it and the person's LLM creates it through its own connection. The hub therefore holds no write credential for any remote service.

**The hub keeps its own history.** Azure Resource Graph keeps changes for [14 days](https://learn.microsoft.com/azure/governance/resource-graph/changes/resource-graph-changes) and Google Cloud Asset Inventory for [35](https://cloud.google.com/asset-inventory/docs/overview). The two-clock graph keeps what each sync saw for as long as the owner wants.

## 6. What each family brings

| System | What it gives a decision | First way in | Local test | Known limits |
|---|---|---|---|---|
| **All clouds with a Terraform provider**, including [Magalu Cloud](https://github.com/MagaluCloud/terraform-provider-mgc) | Declared resources and references between them | B: [`terraform show -json`](https://developer.hashicorp.com/terraform/internals/json-format) | Sample files | State can hold secrets; see section 9 |
| **AWS** | Current resources and relationships | C: [AWS Config queries](https://docs.aws.amazon.com/config/latest/developerguide/querying-AWS-resources.html) | Recorded responses; moto for the list and batch-read calls | Only recorded resource types; no joins |
| **Azure** | Resources, changes and who changed them | C: Resource Graph | Recorded responses; Azurite covers storage only | 14 days of changes; no data-plane events |
| **Google Cloud** | Resources and history | C: Cloud Asset Inventory | Recorded responses | Relationship history needs a [paid security tier](https://docs.cloud.google.com/asset-inventory/docs/get-asset-history) |
| **Oracle Cloud** | Resources across compartments | C: [Search](https://docs.cloud.oracle.com/iaas/Content/Search/Concepts/queryoverview.htm) | Recorded responses | Eventually consistent |
| **Alibaba Cloud** | Resources and relationships, one or many accounts | C: [Resource Center](https://www.alibabacloud.com/help/en/resource-management/resource-center/developer-reference/api-resourcecenter-2022-12-01-overview) | Recorded responses | Cross-account search must be enabled |
| **Databricks** | Table and column lineage, so "reach" becomes real | C: [lineage system tables](https://docs.databricks.com/aws/en/admin/system-tables/lineage) | Synthetic tables | [External lineage](https://docs.databricks.com/aws/en/data-governance/unity-catalog/external-lineage) is not in those tables |
| **Snowflake** | Object dependencies and access history | C: account usage views | fakesnow, partly | Delayed; full lineage needs [Enterprise edition](https://www.datadoghq.com/knowledge-center/snowflake-lineage/) |
| **Salesforce** | Which automation and fields depend on an object | B: metadata files | Sample files | The [dependency API](https://developer.salesforce.com/docs/platform/api-tooling/references/tooling-objects/tooling-metadatacomponentdependency.html) is beta and capped at 2,000 rows |
| **SAP S/4HANA** | Published APIs and business objects a decision relies on | B: API descriptions | Public [sandbox](https://learning.sap.com/courses/exploring-sap-business-technology-platform/illustrating-the-sap-business-accelerator-hub_c913055d-dbfb-4b85-84c9-508eb7468236) with test data | A customer's own extensions need access to that system |
| **TOTVS Protheus** | REST services and data dictionary | B or C, to be confirmed | None found | No official machine-readable catalogue confirmed |
| **Jira, Azure DevOps, Notion** | The work that carries a decision out | A | Synthetic records | Notion events carry [identifiers, not content](https://developers.notion.com/reference/webhooks) |
| **GitHub, Azure DevOps, Bitbucket** | Commits and changes; the place to prevent a break | B: local Git, plus a pipeline command | Local repositories | On GitHub, [only an App can publish check runs](https://docs.github.com/en/rest/checks/runs); a failing pipeline command works on all three |

**Open tools considered.** [Cartography](https://github.com/cartography-cncf/cartography) (Apache 2.0) already maps many platforms, but needs a Neo4j database, and for Oracle Cloud it lists only identity data. It stays an optional source for later. One thin connector per vendor inventory service is less to maintain than one per product.

### Ontologies

The product has its own small architecture ontology, with W3C RDF/OWL as the exchange form. Vendor ontologies are translated at the edge and never become the core.

- **Microsoft Fabric:** preview; [imports and exports RDF and OWL](https://learn.microsoft.com/fabric/iq/ontology/overview). The best first target.
- **AWS Context:** the service is reported as generally available with [ontologies in preview](https://builder.aws.com/content/3MxF6Q3oUMigIelb03zsXYkaIxB/aws-reinvent-2026-data-and-ai-keynote-what-was-announced); this comes from a community article and must be confirmed in AWS documentation.
- **Databricks, Snowflake and Oracle:** exchange formats still to be confirmed.
- **[Apache Ossie](https://github.com/apache/ossie):** an incubating open specification with an ontology layer. Watched, not adopted yet.

## 7. MCP is the front door

The server follows the MCP revision of 2026-07-28, which removes sessions: each request stands alone, and state travels as explicit handles.

**A few tools, each for a whole task** ([guidance](https://www.anthropic.com/engineering/writing-tools-for-agents)):

| Tool | Use |
|---|---|
| `arch_pulse` | What needs a person now; takes back the comparison with local memory |
| `arch_ask` | A question in words; returns the best brief within a budget. Options: file or scope, as-of date, intent (`why`, `impact`, `status`, `path`, `tree`) |
| `arch_open` | Expand handles: a decision, a passage, a path, an observation |
| `arch_changes` | What changed since a cursor or date |
| `arch_check` | Do the decisions hold here? Everyday check, full scan, or a proposed change |
| `arch_sync` | Connect or refresh a repository; show the state of its twins and the differences to write |
| `arch_propose` | Draft a decision, a replacement, or a rule for an existing decision |
| `arch_record` | Record observations and links, many in one call |
| `arch_review` | Agree or disagree with another agent's link or draft, with a reason |
| `arch_decide` | Bring a pending request to the person: a decision, scope, relation, exception, rule, source, or a write to a repository |
| `arch_draw` | Choose and render a visual; returns a link and a short description |

Guides for writing decisions, executive documents and diagrams are MCP prompts. The writing check runs inside `arch_propose` and returns advice.

### The compact graph protocol

What an LLM reads is a short, line-based notation with a budget. Postgres keeps the full records.

```
#arch/1 budget=600 used=212 asof=2026-12-27
D1 case-ml-scoring-api:0001 accepted 2026-12-25 | Ship the model as JSON
D1 -affects-> C1 model.json [extracted e1]
D1 -affects-> T1 scikit-learn [cross-checked e2]
!  R1 "no pickle in the image" holds as declared, seen 2026-12-27 [lane B]
+  3 more links, 2 inferences to confirm | open: c_9f2
```

- **Best first.** The most useful lines come first. The last line says what was left out and how to get it.
- **Budget.** Every read takes a token limit, 800 by default. The count is an estimate, and the limit is kept with a margin.
- **Evidence on demand.** `e1` is a handle; its passage is sent only when opened.
- **Changes only.** A cursor returns what is new since the last read.
- **Writes** use typed arguments in batches. Each item gets its own result, and an error says how to correct it.
- **Marked data.** Text from outside is delimited and labelled as data, because it may hold instructions aimed at the agent.
- **Legend.** The notation is explained once, in the server's instructions.

JSONL, RDF and JSON remain for backup, export and other programs.

**This protocol has to earn its place.** Published tests agree that compact formats save tokens and disagree on accuracy: TOON's authors report a small gain over JSON ([repository](https://github.com/toon-format/toon)), while [other tests](https://dev.to/ikaganacar/toon-benchmarks-a-critical-analysis-of-different-results-5h66) found a tie or a loss. Section 12 sets the test. If it loses accuracy against JSON, JSON becomes the default.

## 8. Who may do what

| Action | Any agent | A second agent | The person, through their LLM | Screens |
|---|---|---|---|---|
| Read, check, draw | yes | yes | yes | view |
| Propose, record | yes | yes | yes | view |
| Cross-check a link | not its own | yes | yes | view |
| Accept, reject or supersede a decision | no | no | yes | view |
| Write to a registered repository | request only | request only | yes | view |
| Accept a scope, a relation, an exception, a rule, a source or an entity type | request only | request only | yes | view |

**Where each fact came from** is always visible:
- `stated`: written explicitly in the source;
- `extracted`: found by a deterministic parser;
- `inferred`: anything a model proposed, even with a genuine quote; to be confirmed;
- `cross-checked`: an inference that a second agent, with a different key, agreed with after reading the passage;
- `supported by memory`: the user's local memory agrees;
- `confirmed`: accepted by a person, with the confirmation attached.

The server checks that each quoted passage exists. Answers show the origin of every link, and give plain inferences only as a count. An inference that nobody has confirmed is never written to a repository. Two agents of the same person may cross-check each other. In a requirements-to-code study, asking a model for high recall gave 80.9% recall at 17.8% precision, and validation by further agents recovered part of the precision ([2611.09162](https://arxiv.org/abs/2611.09162)). Two agents can share a mistake, so the model behind each is recorded and the owner samples the result.

**Decisions need a person.** `arch_decide` returns a request for input, and the LLM's application shows it to the person.
- **Levels 1 to 3:** the person answers in that dialogue.
- **Levels 4 and 5:** the person also reads a short one-time code on the read-only screen and tells it to their LLM. The code is never sent through MCP. Evidence and a second person are still required.

The specification does not treat such an answer as proof that a human replied, and some applications can answer automatically. The history therefore records how each approval was given. An application that cannot show the dialogue is refused, and the person can answer from the command line instead. Claude Code is the reference client, because its documentation states support for these dialogues. The code raises the bar, but an agent that controls the person's browser could still read it. This is a known limit.

**Nobody accepts their own record** stays, and applies to text a person wrote. An agent's draft for a person may be accepted by that person at levels 1 to 3; the history says so. Levels 4 and 5 need a different person with their own key on the same machine. Decisions already accepted in a repository are different: the person confirms that the twin is right, not the decision again, and the history says "accepted at source".

**Identity.** Each agent has its own key, bound to a person, and every action records both, with the model. The screens have a separate login for the person, which agent keys cannot use. Local use needs no identity provider.

## 9. Safety of connected data

- Lane B and C importers keep an allowlist of fields. Values marked sensitive in Terraform are dropped before storage, and so is any field not on the list.
- An agent cannot make the hub read a path or address of its choice; it can only ask the person to register one.
- Credentials for lane C are read-only, stay in the operating system's keychain or environment, and are never returned by a tool.
- A repository marked private never sends text, names or conclusions into a file of another repository. Approver names and memory pointers stay in the hub and are never written to files.
- Demonstrations and tests use synthetic or public data only. A work account is never connected to build or show this product.
- The browser interface has no write endpoint, and the server listens on this machine only.

## 10. The model

**Entities:** Decision, Edition, Revision, Scope, Confirmation, Question, Difference, RFC, Evidence, Practice, Rule, Observation, Resource, Component, Dataset, System, Technology, Repository, WorkItem, Change, Reference, Person, Agent.

**Links:** `affects`, `depends_on`, `conflicts_with`, `child_of`, `supersedes` (whole or a named part), `completes`, `exception_to`, `applies_in` (Decision -> Scope), `governs` (Decision -> Component), `confirms` (Confirmation -> anything), `supports`, `follows`, `cites`, `decided_by`, `recorded_in`, `part_of`, `checked_by` (Decision -> Rule), `observed_as` (Component -> Resource), `carried_out_by` (Decision -> WorkItem or Change), `feeds` (Dataset or System -> Dataset or System).

### 10.1 Identity by hash, and the decision tree

**Two hashes, two jobs.**
- **Identity**, such as `D-7f3a9c2e41b0`, says *which* decision. It is a SHA-256 over stable facts and never changes when the text does. It is made from the repository's first commit and the path where the ADR first appeared, and is then written in the file. From that moment the written value is the authority, so moving, renaming and editing keep it. If the same value appears in two different decisions, the later copy gets a new identity and a `derived_from` link. The first 12 characters are shown, the full value is stored, and any unambiguous prefix of 6 or more is accepted.
- **Revision**, such as `r-c04d11e8a92f`, says *which version*. It is a SHA-256 over the normalised content, without the identifier line, and the previous revision's hash, so the revisions form a chain. Changing an old revision breaks every later hash, and a check reports it.

The readable name (`repo:0003`) stays beside the hash. Two clones of one repository give the same identities, so they are one source.

**Two structures, kept apart.**

| Structure | Stored link | Read the other way | Shape |
|---|---|---|---|
| **Scope:** a broad decision and the narrower ones under it | `child_of` | `parent_of` | Tree: at most one parent |
| **Succession:** what replaced what | `supersedes` | `superseded_by` | Graph without cycles: a decision may be split into several, or several merged into one |

Worked out on reading and never stored: `root`, `ancestors`, `descendants`, `siblings`, `older` and `newer` (along succession), and `current` (the decisions in force at the end of a succession). `older` never means only an earlier date.

**Rules**
- A decision cannot be its own ancestor or its own successor. The database refuses it, also under parallel writes.
- A child's scope must lie inside its parent's.
- Partial replacement names the part. The old decision stays in force for the rest, and answers show both.
- Superseding a parent does not supersede its children. They are marked `needs recheck` and listed for the owner.
- Both links have two clocks, so the tree can be read "as of" a date.
- A replacement across repositories is written in both files, each in its own repository's mode.

`arch_ask` gains the intent `tree`. The compact protocol shows it as:

```
D1 D-7f3a9c2e41b0 platform:0002 accepted | One governed copy of the data
D1 <-child_of- D2 D-19be07aa53c1 sales:0001 accepted | Contract as data
D1 -supersedes-> D3 D-e5520c7f9d14 platform:0001 superseded | A copy per team
```

**Statements.** Each ADR section becomes short, dated statements, one per list item or paragraph. The engine ranks these. They come only from decision files and practice entries.

**Rules** are small and declarative: which resources, which condition, how fresh, and whether completeness is needed. An agent may draft one from a decision; it takes effect when a person accepts it.

**Impact** answers "if this changes, what is touched?", up to three steps: forwards along `affects`, `feeds` and `observed_as`, and backwards along `depends_on`. It stops at a technology. Other decisions on the same component are listed apart. `supersedes` is history, not impact; `conflicts_with` is a warning.

**When a source changes,** a link whose passage is unchanged moves to the new revision. Otherwise it is marked `needs recheck` and goes to agents first and to the pulse if they cannot settle it. When a resource disappears, its links end on that date and remain in "as of" answers.

## 11. What is ported, and what the system is made of

| Capability | What comes across | What changes |
|---|---|---|
| Graph | Two clocks, supersede and never delete, derived relations, paths, ranking, briefs | Postgres is the store of record; the engine keeps an in-memory copy for reads |
| Ontology | Types, links, shapes, pitfalls check, competency questions | The vocabulary of section 10; a new type needs a person |
| Retrieval | BM25 in memory, multilingual embeddings, rank fusion, authority, status and recency | Neutral authority tiers; embeddings in pgvector |
| Visuals | The chooser and all visual types, interactive page, board, SVG, Mermaid, reading keys, browser quality check | Neutral names; only icons whose licence allows redistribution |
| Language | UK English check, document formats, storyline, executive view first | House rules removed; guides become MCP prompts |

**Never ported:** stored facts, notes, people, personal content, anything about an employer or client. Each file is read in full first, and a local check for private names runs before each commit.

**Parts.** Python 3.12, FastAPI and the MCP SDK in one process; Postgres 18 with pgvector; a read-only React interface; a command line for setup, import and the pipeline check. The version 3 REST API becomes read-only, and its sealed history, two dates and hashed keys move to Postgres. Modules: `decisions`, `twins`, `knowledge`, `sources`, `checks`, `protocol`, `visuals`, `language`, `access`. A test enforces their boundaries. No model runs in the server except the local embedding model.

**Where it is built.** In the ADR Hub repository, as version 4 on its own branch. Version 3 is tagged first and its page keeps working until version 4 is ready.

**Read-only screens:** pulse, overview (what holds, what is broken, what is unknown), decision, graph with an "as of" date, sources and their freshness, and activity (which agent did what, for whom). Each screen offers a sentence to copy into an LLM in place of an edit button.

**Running it.** Postgres and pgvector come from Homebrew; a compose file is offered to people who have Docker. One command prepares, one starts. If the embedding model is missing, search uses keywords and says so. If the database is unreachable, writes are refused.

### Milestones

1. **1a, twins and pulse:** connect, discover, identity, scope, editions, relations, the central agent's queue, pulse, confirmations, writing to files, the map, and the MCP tools with the compact protocol. Ends with the 9 public repositories connected.
2. **1b, code against decisions:** rules, everyday check, full scan, the difference report, exceptions and the pipeline command.
3. **1c, integrations that prove value:** Terraform files with one synthetic system over AWS, Azure and Magalu Cloud; the AWS inventory connector, tested with moto and recorded responses; the agent lane with synthetic work items.
4. **1d, visuals and writing in full:** every ported visual type with a neutral example, the board, the writing guides and the remaining screens.

## 12. Done means

| Check | Target |
|---|---|
| Discovery | 74 of 74 decisions, with 74 editions joined to them, at the commits pinned on 2026-12-27; no other file taken for an ADR, tested on the author's course repository, whose lessons about ADRs are not ADRs; a second run writes nothing |
| Relations | All 22 status lines that name another ADR become the right link, whole or partial, or a question |
| Twins | Each of the five states is produced in a test and handled as described; no test loses an edit from either side |
| Pulse | After the first connection, at most 5 questions at once; an answered question does not return while its revisions are unchanged |
| Writing | In `branch` mode the person's working folder is byte for byte the same; the ADR renders the same; the repository's own tests pass |
| Map | After one file changes, an everyday check reads only that file and the decisions that apply to it |
| Scope | For a table of files and decisions covering all levels and disciplines, the hub gives the expected list |
| Full scan | On a synthetic repository with seeded breaks: every rule break found with file and lines, no false alarm from rules, agent findings always marked `suspected` |
| Identity and tree | The same ADRs give the same identities from a second clone; an edit changes only the revision; a moved file keeps its identity; a tampered revision is reported; cycles are refused, also in parallel |
| Answers by an LLM | 30 questions in English and Portuguese, drafted by the builder and corrected by the owner before tuning: at least 27 right with the right source. Run in the owner's own Claude client, three times per question, majority result, graded against the corrected answers, with the model version recorded. Run before a release, not in CI |
| Compact protocol against JSON | Same questions and content: at least 30% fewer tokens, and no more than one extra wrong answer over three runs. Both formats stay available until this passes |
| Budget | No response exceeds the requested limit |
| Graph against plain search | Both measured on the same questions; plain search stays the default where the graph does not help |
| Coverage | At least 55 of 74 decisions have an `affects` or `governs` link that is not merely inferred; the owner samples 20 links and at least 18 are right |
| Drift | Seeded breaks in the synthetic system: all found, no false alarm, and "unknown" whenever data is stale or partial |
| Same rule, several clouds | One encryption rule runs over declared AWS, Azure and Magalu Cloud resources and answers "holds as declared" or "broken". For AWS, the simulated inventory can also answer "holds" |
| Pipeline | The command fails a build that breaks an accepted rule, with no server or database present |
| Limits on agents | Tests show that an agent cannot decide, cross-check its own link, register a source, or accept a rule, and that no tool, route or agent key returns the one-time code |
| Safety | A planted secret in a Terraform state never reaches storage or an answer; an instruction planted in an ADR is returned only as marked data |
| Existing guarantees | Parallel numbering, second person, evidence and append-only history pass on Postgres |
| Faithful port | "As of" answers match the original exactly; for ranking, same first result and four of the top five shared. A synthetic corpus is run once through the original; only synthetic input and expected output are committed. Intended ranking changes come after parity |
| Visuals | The browser quality check passes on every shipped screen and example |
| Footprint | Under 1.5 GB of memory; reads under 300 ms at the 95th percentile |
| Clean repository | Forbidden-term check and secret scan are clean |

## 13. Later slices, each with its own design

2. Live inventory: AWS on a real personal account, then Azure, Google Cloud, Oracle and Alibaba.
3. Data and meaning: Databricks, Snowflake, OpenLineage, dbt; RDF/OWL exchange with Fabric first, then AWS and Databricks.
4. Business systems: Salesforce, S/4HANA, TOTVS; business capabilities and enterprise architecture.
5. Finding decisions that were made in code and never written; ArchiMate and full C4 models in the graph, with exchange formats.
6. Company rule packs and declared deviations; hosting for a team, with single sign-on.

## 14. Practices and evidence

A practice enters the product only as an entry in `practices/`: the statement in our words, why it matters, sources, strength of evidence, when not to use it, and the date checked. CI refuses an entry without an external source. The sources in this document were checked on 26 and 27 December 2026, some only through abstracts or search summaries; each is read in full before its entry is marked validated.

Not linked above: accepted decisions are superseded, not edited ([AWS](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/adr-process.html), [Microsoft](https://learn.microsoft.com/en-us/azure/well-architected/architect-role/architecture-decision-record)); one deployable first ([Fowler](https://www.martinfowler.com/bliki/MonolithFirst.html), who calls the advice tentative); graphs help multi-step questions and often trail plain retrieval elsewhere ([2502.11371](https://arxiv.org/abs/2502.11371), [2506.05690](https://arxiv.org/abs/2506.05690)); rank fusion ([Cormack et al.](https://doi.org/10.1145/1571941.1572114)); a person approves high-impact agent actions ([OWASP](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)); two timelines for memory ([Zep](https://arxiv.org/abs/2501.13956), a vendor's paper).

## 15. Approaches considered

| Decision | Chosen | Not chosen, and why |
|---|---|---|
| Structure and storage | One modular application with one Postgres | Services with separate graph and vector databases: heavy on 16 GB and hard to keep consistent. SQLite and files: a second migration as soon as sources sync in parallel |
| Integration | Three lanes with one observation format | Live connectors only: slow to start and full of credentials. Agents only: cannot prove absence. An external inventory tool as the core: a second database and uneven coverage |
| Graph to LLM | Compact, budgeted notation | Raw JSONL: spends tokens on repeated keys. A general format such as TOON: suited to tables, not to links with evidence |

New ADRs replace 0004 (SQLite first) and 0006 (readers never wait, a rule about SQLite), and 0007 in part (search, now also by meaning).

## 16. Calls made by the author of this document

Open to correction by the owner: `branch` as the default way of writing; the invisible line as the form of the identifier; reports ignored by Git; memory agreement settles links and scope but never a decision; the broader decision binds; level proposed from scope; version 4 in the same repository; the one-time code at levels 4 and 5; self-acceptance of agent drafts at levels 1 to 3; no external writes, ever; rules exported to a file for pipelines; what an owner working alone cannot complete; the three clouds chosen for milestone 1b; the numeric targets.

## 17. Left to the builder

Table design, libraries, exact syntax of the notation and of rules, parser, migrations, file layout and order of work inside each milestone. A version 3 file can be imported once through a command, if the owner has one in use.
