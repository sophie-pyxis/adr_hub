"""One neutral example for each kind of figure. The house, the people and the numbers are invented."""

from __future__ import annotations

from typing import Any

Spec = dict[str, Any]


def _s(title: str, represents: str, **rest: Any) -> Spec:
    return {"title": title, "represents": represents, **rest}


EXAMPLES: dict[str, Spec] = {
    "c4-context": _s(
        *("The hub sits between people, their LLM and the repositories", "who uses the hub and what it reads"),
        layout="flow",
        nodes=[
            {"id": "p", "label": "Architect", "sub": "asks and decides", "kind": "person", "col": 0},
            {"id": "l", "label": "LLM of the architect", "sub": "reads and drafts", "kind": "app", "col": 1},
            {"id": "h", "label": "Architecture hub", "sub": "twins and history", "kind": "platform", "col": 2, "focus": True},
            {"id": "g", "label": "Repositories", "sub": "decision files", "kind": "source", "col": 3},
        ],
        edges=[
            {"from": "p", "to": "l", "label": "talks", "kind": "control"},
            {"from": "l", "to": "h", "label": "MCP", "kind": "access"},
            {"from": "h", "to": "g", "label": "reads and writes", "kind": "data"},
        ],
    ),
    "layers": _s(
        *("Rules know nothing about the database", "the modules of a service, from outside to inside"),
        layout="bands",
        groups=[{"id": "a", "label": "Border"}, {"id": "b", "label": "Use cases"}, {"id": "c", "label": "Rules"}],
        nodes=[
            {"id": "x", "label": "REST", "kind": "app", "group": "a"},
            {"id": "y", "label": "MCP", "kind": "app", "group": "a"},
            {"id": "u", "label": "Hub", "kind": "process", "group": "b"},
            {"id": "r", "label": "Scope", "kind": "decision", "group": "c"},
            {"id": "s", "label": "Life of a decision", "kind": "decision", "group": "c"},
        ],
        edges=[{"from": "x", "to": "u"}, {"from": "y", "to": "u"}, {"from": "u", "to": "r"}, {"from": "u", "to": "s"}],
    ),
    "capability": _s(
        *("Two of six capabilities have no decision yet", "the capabilities of an invented shop"),
        layout="tiles",
        groups=[{"id": "s", "label": "Sell"}, {"id": "d", "label": "Deliver"}, {"id": "p", "label": "Pay"}],
        nodes=[
            {"id": "1", "label": "Catalogue", "kind": "app", "group": "s"},
            {"id": "2", "label": "Prices", "kind": "app", "group": "s"},
            {"id": "3", "label": "Stock", "kind": "app", "group": "d"},
            {"id": "4", "label": "Routes", "kind": "external", "group": "d", "sub": "no decision"},
            {"id": "5", "label": "Cards", "kind": "app", "group": "p"},
            {"id": "6", "label": "Refunds", "kind": "external", "group": "p", "sub": "no decision"},
        ],
    ),
    "sequence": _s(
        *("The person answers inside the conversation", "one approval, from question to file"),
        type="sequence",
        participants=[{"id": "a", "label": "Person"}, {"id": "b", "label": "LLM"}, {"id": "c", "label": "Hub"}, {"id": "d", "label": "Repository"}],
        messages=[
            {"from": "b", "to": "c", "label": "what needs a person?"},
            {"from": "c", "to": "b", "label": "one question", "kind": "return"},
            {"from": "b", "to": "a", "label": "shows it"},
            {"from": "a", "to": "b", "label": "yes", "kind": "return"},
            {"from": "b", "to": "c", "label": "the answer"},
            {"from": "c", "to": "d", "label": "commit on a branch"},
        ],
    ),
    "state": _s(
        *("A decision is replaced, never erased", "the life of a decision"),
        type="state",
        states=[
            {"id": "p", "label": "Proposed", "col": 0, "row": 0, "initial": True},
            {"id": "a", "label": "Accepted", "col": 1, "row": 0},
            {"id": "s", "label": "Superseded", "col": 2, "row": 0, "final": True},
            {"id": "r", "label": "Rejected", "col": 1, "row": 1, "final": True},
        ],
        transitions=[{"from": "p", "to": "a", "label": "a person says yes"}, {"from": "p", "to": "r", "label": "no"}, {"from": "a", "to": "s", "label": "replacement"}],
    ),
    "er": _s(
        *("One decision has many revisions and many links", "the core tables"),
        type="er",
        entities=[
            {"id": "d", "label": "decision", "col": 0, "row": 0, "fields": [{"name": "id", "type": "text", "pk": True}, {"name": "status", "type": "text"}]},
            {"id": "r", "label": "revision", "col": 1, "row": 0, "fields": [{"name": "hash", "type": "text", "pk": True}, {"name": "decision", "type": "text", "fk": True}]},
            {"id": "l", "label": "link", "col": 1, "row": 1, "fields": [{"name": "origin", "type": "text", "fk": True}, {"name": "relation", "type": "text"}]},
        ],
        rels=[{"from": "d", "to": "r", "card": "1:n"}, {"from": "d", "to": "l", "card": "1:n"}],
    ),
    "timeline": _s(
        *("Two rules never counted on the same day", "which decision was in force"),
        type="timeline",
        start="2026-01-01",
        end="2026-12-31",
        today="2026-10-01",
        lanes=[{"id": "a", "label": "Price rule"}],
        items=[
            {"lane": "a", "label": "One price", "start": "2026-01-01", "end": "2026-06-01", "kind": "external"},
            {"lane": "a", "label": "Price by region", "start": "2026-06-01", "end": "2026-12-31", "kind": "app"},
        ],
    ),
    "gantt": _s(
        *("The scan waits for the scope", "an invented plan"),
        type="gantt",
        start="2026-01-05",
        end="2026-03-01",
        groups=[{"id": "g", "label": "Build"}],
        tasks=[
            {"id": "a", "label": "Scope", "group": "g", "start": "2026-01-05", "end": "2026-01-25"},
            {"id": "b", "label": "Scan", "group": "g", "start": "2026-01-26", "end": "2026-02-22"},
        ],
        deps=[["a", "b"]],
    ),
    "roadmap": _s(
        *("Clouds come after the core", "an invented order of work"),
        type="roadmap",
        columns=[{"id": "n", "label": "Now"}, {"id": "x", "label": "Next"}, {"id": "l", "label": "Later"}],
        lanes=[{"id": "p", "label": "Product"}],
        items=[
            {"id": "1", "lane": "p", "col": "n", "label": "Twins"},
            {"id": "2", "lane": "p", "col": "x", "label": "Live inventory"},
            {"id": "3", "lane": "p", "col": "l", "label": "Hosting"},
        ],
    ),
    "kanban": _s(
        *("One question waits for a person", "the questions of the hub"),
        type="kanban",
        columns=[{"id": "o", "label": "Open"}, {"id": "a", "label": "Answered"}],
        cards=[{"id": "1", "col": "o", "label": "Which part was replaced?"}, {"id": "2", "col": "a", "label": "Write identifiers?"}],
    ),
    "matrix": _s(
        *("Only a person accepts", "who may do what"),
        type="matrix",
        rows=["Read", "Propose", "Accept a decision", "Write to a repository"],
        cols=["Agent", "Person"],
        cells={
            "Read|Agent": "does", "Read|Person": "does", "Propose|Agent": "does", "Propose|Person": "does",
            "Accept a decision|Agent": "asks the person", "Accept a decision|Person": "owns", "Write to a repository|Agent": "asks the person", "Write to a repository|Person": "owns",
        },
        values={"asks the person": "risk"},
    ),
    "tree": _s(
        *("A broad decision has narrower ones under it", "the tree of one decision"),
        type="tree",
        nodes=[
            {"id": "a", "label": "One copy of the data", "sub": "everything", "kind": "decision"},
            {"id": "b", "label": "Contract as data", "sub": "sales", "kind": "app", "parent": "a"},
            {"id": "c", "label": "Rebuild from raw", "sub": "sales", "kind": "app", "parent": "a"},
        ],
    ),
    "radial": _s(
        *("Three groups depend on one decision", "who is around a decision"),
        type="radial",
        center={"id": "c", "label": "One copy"},
        nodes=[{"id": "1", "label": "Finance", "rel": "reads"}, {"id": "2", "label": "Sales", "rel": "writes"}, {"id": "3", "label": "Audit", "rel": "checks"}],
    ),
    "progress": _s(
        *("Scope is the part that is missing", "how far the first connection is"),
        type="progress",
        items=[{"id": "1", "label": "Found", "done": 74, "total": 74, "rag": "g"}, {"id": "2", "label": "With scope", "done": 20, "total": 74, "rag": "a"}],
    ),
    "chart-line": _s(
        *("Open questions fall after the first week", "questions that wait, by day"),
        type="chart", mode="line", x=["Mon", "Tue", "Wed", "Thu"], series=[{"name": "Open", "values": [9, 6, 3, 1]}],
    ),
    "chart-bar": _s(
        *("Most differences are in one repository", "differences by repository"),
        type="chart", mode="bar", x=["shop", "price", "stock"], series=[{"name": "Differences", "values": [12, 3, 1]}],
    ),
    "chart-area": _s(
        *("Decisions grow slowly and are rarely replaced", "decisions by month"),
        type="chart", mode="area", x=["Jan", "Feb", "Mar"], series=[{"name": "In force", "values": [4, 9, 12]}, {"name": "Replaced", "values": [0, 1, 3]}],
    ),
    "chart-donut": _s(
        *("Three in four links are certain", "links by origin"),
        type="chart", mode="donut", x=["Stated", "Cross-checked", "Inferred"], series=[{"name": "Links", "values": [40, 35, 25]}],
    ),
    "heatmap": _s(
        *("Security decisions sit in one area", "decisions by area and discipline"),
        type="heatmap", rows=["Credit", "Retail"], cols=["Data", "Security", "Mobile"], values=[[6, 4, 0], [2, 0, 3]],
    ),
    "sankey": _s(
        *("Most candidates become decisions", "what discovery does with files"),
        type="sankey",
        nodes=[{"id": "a", "label": "Files", "col": 0}, {"id": "b", "label": "Decisions", "col": 1}, {"id": "c", "label": "Not decisions", "col": 1}],
        links=[{"from": "a", "to": "b", "value": 148}, {"from": "a", "to": "c", "value": 40}],
    ),
    "quadrant": _s(
        *("Hard to undo and wide: ask a second person", "decisions by reach and cost of change"),
        type="quadrant", grid=2, x={"label": "Cost of change", "low": "days", "high": "months"}, y={"label": "Reach", "low": "one team", "high": "everybody"},
        points=[{"id": "1", "label": "Database", "x": 0.85, "y": 0.8}, {"id": "2", "label": "Name of a branch", "x": 0.15, "y": 0.2}],
    ),
    "kpis": _s(
        *("One place differs from the decisions", "the state of the hub"),
        type="kpis", items=[{"label": "In force", "value": 74}, {"label": "Differences", "value": 1, "tone": "bad"}, {"label": "Checked", "value": 82, "unit": "%"}],
    ),
    "bullet": _s(
        *("Coverage is under its target", "links that were checked"),
        type="bullet", rows=[{"label": "With code", "value": 48, "target": 55, "ranges": [30, 50, 74], "max": 74}],
    ),
    "waterfall": _s(
        *("Two exceptions explain the rest", "differences, step by step"),
        type="waterfall", steps=[{"label": "Found", "value": 12, "total": True}, {"label": "Fixed", "value": -9}, {"label": "Allowed", "value": -2}, {"label": "Left", "value": 1, "total": True}],
    ),
    "decision": _s(
        *("One database wins on simplicity", "the choice of storage"),
        type="decision", criteria=[{"name": "Easy to run", "weight": 2}, {"name": "Graph questions", "weight": 1}],
        options=[{"name": "One Postgres", "scores": [4, 2], "chosen": True}, {"name": "Three stores", "scores": [1, 4]}],
    ),
    "funnel": _s(
        *("Few inferences need a person", "from inference to question"),
        type="funnel", stages=[{"label": "Inferred", "value": 100}, {"label": "Not settled by a rule", "value": 40}, {"label": "Asked", "value": 8}],
    ),
    "pyramid": _s(
        *("The broader decision binds", "scopes, from wide to narrow"),
        type="pyramid", levels=[{"label": "Everything", "sub": "level 5"}, {"label": "Area and project", "sub": "levels 4 and 3"}, {"label": "Repository and path", "sub": "levels 2 and 1"}],
    ),
    "cycle": _s(
        *("Every answer feeds the next question", "the cycle of the hub"),
        type="cycle", center="Hub", steps=[{"label": "Infer", "sub": "from files"}, {"label": "Ask", "sub": "only what is left"}, {"label": "Write", "sub": "to the source"}, {"label": "Remember", "sub": "as a node"}],
    ),
    "chevrons": _s(
        *("From a folder to a twin in four steps", "the first connection"),
        type="chevrons", steps=[{"label": "Connect"}, {"label": "Discover"}, {"label": "Identify"}, {"label": "Ask"}],
    ),
    "venn": _s(
        *("Few decisions are both data and security", "decisions by discipline"),
        type="venn", sets=[{"label": "Data", "sub": "18"}, {"label": "Security", "sub": "9"}], overlaps={"ab": "4 in both"},
    ),
    "fishbone": _s(
        *("Why did the code drift?", "causes of one difference"),
        type="fishbone", effect="Code differs from the decision",
        categories=[{"label": "People", "causes": ["new team"]}, {"label": "Process", "causes": ["no check in the build"]}, {"label": "Text", "causes": ["vague words"]}, {"label": "Tools", "causes": ["old template"]}],
    ),
    "iceberg": _s(
        *("The file is the small part", "what a decision needs to stay true"),
        type="iceberg", above=["The text", "The status"], below=["Who confirmed it", "The code that it governs", "Where it does not count"],
    ),
    "staircase": _s(
        *("Checks come after scope", "how an organisation grows with decisions"),
        type="staircase", steps=[{"label": "Written"}, {"label": "Connected"}, {"label": "Checked"}], markers=[{"at": 1, "label": "here"}],
    ),
    "compare": _s(
        *("A question replaces a search", "before and after the hub"),
        type="compare", columns=[{"title": "Before", "items": ["Folders", "Nobody knows"], "kind": "risk"}, {"title": "After", "items": ["One question", "An answer with its source"], "kind": "app"}],
    ),
    "canvas": _s(
        *("The weak point is adoption", "a short analysis"),
        type="canvas", layout="swot",
        cells=[{"title": "Strengths", "items": ["Local"]}, {"title": "Weaknesses", "items": ["New"]}, {"title": "Opportunities", "items": ["Agents"]}, {"title": "Threats", "items": ["Habit"]}],
    ),
    "options": _s(
        *("Fix the code, unless the rule is wrong", "three ways to close a difference"),
        type="options",
        options=[
            {"title": "Fix the code", "points": ["The decision stays"], "recommended": True},
            {"title": "Exception", "points": ["Ends on a day"]},
            {"title": "Replace the decision", "points": ["Needs a person"]},
        ],
    ),
    "mindmap": _s(
        *("A decision touches four things", "what is linked to a decision"),
        type="mindmap", center="Decision", branches=[{"label": "Code", "children": ["files", "rules"]}, {"label": "People", "children": ["owner"]}, {"label": "Scope", "children": ["place", "discipline"]}, {"label": "Proof", "children": ["passage"]}],
    ),
}  # fmt: skip
