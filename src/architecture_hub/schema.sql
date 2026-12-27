-- The store of version 4. Facts that happened only grow; what is true now can be read from them.

CREATE TABLE source (
    id          text PRIMARY KEY,            -- S- and the start of the first commit
    root        text NOT NULL,               -- the first commit, or the mix that sets a derived repository apart
    name        text NOT NULL UNIQUE,
    path        text NOT NULL,
    mode        text NOT NULL DEFAULT 'branch' CHECK (mode IN ('branch', 'direct')),
    private     boolean NOT NULL DEFAULT false,
    area        text,
    project     text,
    disciplines text[] NOT NULL DEFAULT '{}',
    synced      text,                        -- the commit that the twins were compared with
    central     boolean NOT NULL DEFAULT false
);

CREATE TABLE decision (
    id           text PRIMARY KEY CHECK (id ~ '^D-[0-9a-f]{12}$'),
    fingerprint  text NOT NULL UNIQUE,       -- the full hash behind the short id
    source       text NOT NULL REFERENCES source,
    number       text,
    title        text NOT NULL,
    status       text NOT NULL,
    status_line  text NOT NULL DEFAULT '',
    confirmed    boolean NOT NULL DEFAULT false,
    author       text,                       -- only for decisions drafted here
    drafted_by   text,                       -- the agent that wrote the text, if any
    level        integer CHECK (level BETWEEN 1 AND 5),
    scope_where  text NOT NULL,
    scope_at     text NOT NULL DEFAULT '',
    disciplines  text[] NOT NULL DEFAULT '{}',
    scope_origin text NOT NULL DEFAULT 'default',
    born_at      timestamptz,
    effective_from timestamptz
);

CREATE TABLE revision (
    decision    text NOT NULL REFERENCES decision,
    language    text NOT NULL,
    hash        text NOT NULL,
    previous    text,
    content     text NOT NULL,
    origin      text NOT NULL CHECK (origin IN ('file', 'hub')),
    commit      text,
    at          timestamptz NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (decision, language, hash)
);

-- The two sides of a twin and the last revision that both had.
CREATE TABLE edition (
    decision text NOT NULL REFERENCES decision,
    language text NOT NULL,
    source   text NOT NULL REFERENCES source,
    path     text NOT NULL,
    file_revision   text,
    hub_revision    text,
    common_revision text,
    PRIMARY KEY (decision, language),
    UNIQUE (source, path)
);

CREATE TABLE link (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    origin_node  text NOT NULL,
    relation     text NOT NULL,
    target_node  text NOT NULL,
    part         text,
    origin       text NOT NULL CHECK (origin IN ('stated', 'extracted', 'inferred', 'cross-checked', 'supported by memory', 'confirmed')),
    evidence     text,
    made_by      text NOT NULL,
    checked_by   text,
    valid_from   timestamptz NOT NULL DEFAULT clock_timestamp(),
    valid_to     timestamptz,
    recorded_at  timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (origin_node <> target_node)
);
CREATE UNIQUE INDEX link_live ON link (origin_node, relation, target_node) WHERE valid_to IS NULL;
CREATE UNIQUE INDEX link_one_parent ON link (origin_node) WHERE relation = 'child_of' AND valid_to IS NULL;
CREATE INDEX link_target ON link (target_node, relation) WHERE valid_to IS NULL;

CREATE TABLE question (
    id        text PRIMARY KEY,
    kind      text NOT NULL,
    source    text REFERENCES source,
    subject   text NOT NULL,
    prompt    text NOT NULL,
    options   text[] NOT NULL DEFAULT '{}',
    payload   jsonb NOT NULL DEFAULT '{}',
    seen      jsonb NOT NULL DEFAULT '{}',
    weight    integer NOT NULL DEFAULT 1,
    state     text NOT NULL DEFAULT 'open' CHECK (state IN ('open', 'answered', 'settled', 'withdrawn')),
    memory    text CHECK (memory IN ('agrees', 'disagrees', 'nothing found')),
    memory_note    text,
    memory_pointer text,
    asked_at  timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE confirmation (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    question  text NOT NULL REFERENCES question,
    answer    text NOT NULL,
    note      text,
    person    text NOT NULL,
    agent     text,
    model     text,
    client    text,
    channel   text NOT NULL,
    basis     text NOT NULL,
    seen      jsonb NOT NULL,
    at        timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE event (
    id      bigint PRIMARY KEY,
    at      text NOT NULL,
    person  text NOT NULL,
    agent   text,
    model   text,
    action  text NOT NULL,
    subject text NOT NULL,
    detail  jsonb NOT NULL,
    seal    text NOT NULL
);

CREATE TABLE access_key (
    hash   text PRIMARY KEY,
    name   text NOT NULL UNIQUE,
    person text NOT NULL,
    kind   text NOT NULL CHECK (kind IN ('person', 'agent')),
    persona text,
    CHECK (kind = 'person' OR persona IS NOT NULL)
);

-- One-time codes: only a hash, for one question and one person.
CREATE TABLE code (
    question text PRIMARY KEY REFERENCES question,
    person   text NOT NULL,
    secret   text NOT NULL,
    until    timestamptz NOT NULL,
    tries    integer NOT NULL
);

CREATE TABLE rule (
    id        text PRIMARY KEY,
    decision  text NOT NULL REFERENCES decision,
    says      text NOT NULL,                 -- the passage that the rule checks
    body      jsonb NOT NULL,
    state     text NOT NULL DEFAULT 'proposed' CHECK (state IN ('proposed', 'accepted', 'ended')),
    made_by   text NOT NULL
);

CREATE TABLE exception (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    rule      text NOT NULL REFERENCES rule,
    source    text NOT NULL REFERENCES source,
    path      text NOT NULL,
    reason    text NOT NULL,
    until     date NOT NULL,
    state     text NOT NULL DEFAULT 'proposed' CHECK (state IN ('proposed', 'accepted', 'refused')),
    person    text
);

-- What was seen outside, by lane: carried by an agent, read from a file, or taken from a live inventory.
CREATE TABLE observation (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lane      text NOT NULL CHECK (lane IN ('agent', 'file', 'live')),
    scope     text NOT NULL,                 -- what the reading covered
    complete  boolean NOT NULL,
    seen_at   timestamptz NOT NULL,
    made_by   text NOT NULL,
    resources jsonb NOT NULL,
    CHECK (NOT (complete AND lane = 'agent')) -- an agent can show that something exists, never that nothing else does
);
CREATE INDEX observation_scope ON observation (scope, seen_at DESC);

-- Differences that an agent suspects. A person confirms or dismisses them.
CREATE TABLE suspicion (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    decision  text NOT NULL REFERENCES decision,
    source    text NOT NULL REFERENCES source,
    path      text NOT NULL,
    found     text NOT NULL,
    instead   text,
    why       text NOT NULL,
    made_by   text NOT NULL,
    state     text NOT NULL DEFAULT 'suspected' CHECK (state IN ('suspected', 'confirmed', 'dismissed')),
    UNIQUE (decision, source, path, found)
);

-- What each person chose when they came in for the first time.
CREATE TABLE profile (
    person    text PRIMARY KEY,
    language  text NOT NULL,
    way       text,                          -- how this person wants to run the hub
    situation jsonb NOT NULL DEFAULT '{}',   -- budget, people, limits, environments, and what they have today
    made_at   timestamptz NOT NULL DEFAULT clock_timestamp()
);

-- Open screens. Only a hash of the cookie is kept.
CREATE TABLE session (
    hash   text PRIMARY KEY,
    person text NOT NULL,
    until  timestamptz NOT NULL
);

-- What is known in general. It is never a decision: it informs one. Laws and products change, so every version has a day of review.
CREATE TABLE knowledge (
    id          text NOT NULL CHECK (id ~ '^K-[0-9a-f]{12}$'),
    version     integer NOT NULL DEFAULT 1,
    pack        text NOT NULL,
    key         text NOT NULL,
    kind        text NOT NULL CHECK (kind IN ('topic', 'concept', 'practice', 'rule of law')),
    title       text NOT NULL,
    title_pt    text NOT NULL DEFAULT '',
    says        text NOT NULL DEFAULT '',
    says_pt     text NOT NULL DEFAULT '',
    disciplines text[] NOT NULL DEFAULT '{}',
    jurisdiction text,
    checked_on  date NOT NULL,
    review_by   date,
    state       text NOT NULL DEFAULT 'current' CHECK (state IN ('proposed', 'current', 'replaced', 'withdrawn')),
    made_by     text NOT NULL,
    sources     jsonb NOT NULL DEFAULT '[]',
    PRIMARY KEY (id, version)
);
CREATE UNIQUE INDEX knowledge_current ON knowledge (id) WHERE state = 'current';

-- The common ontology: topics, what is broader, and what must be understood first.
CREATE TABLE knowledge_link (
    origin   text NOT NULL,
    relation text NOT NULL CHECK (relation IN ('broader', 'requires', 'related')),
    target   text NOT NULL,
    PRIMARY KEY (origin, relation, target),
    CHECK (origin <> target)
);
CREATE INDEX knowledge_link_target ON knowledge_link (target, relation);

CREATE FUNCTION refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% is append-only', TG_TABLE_NAME USING ERRCODE = 'raise_exception';
END $$;
CREATE TRIGGER revision_grows BEFORE UPDATE OR DELETE ON revision FOR EACH ROW EXECUTE FUNCTION refuse_change();
CREATE TRIGGER confirmation_grows BEFORE UPDATE OR DELETE ON confirmation FOR EACH ROW EXECUTE FUNCTION refuse_change();
CREATE TRIGGER event_grows BEFORE UPDATE OR DELETE ON event FOR EACH ROW EXECUTE FUNCTION refuse_change();
CREATE TRIGGER observation_grows BEFORE UPDATE OR DELETE ON observation FOR EACH ROW EXECUTE FUNCTION refuse_change();
CREATE TRIGGER revision_stays BEFORE TRUNCATE ON revision EXECUTE FUNCTION refuse_change();
CREATE TRIGGER confirmation_stays BEFORE TRUNCATE ON confirmation EXECUTE FUNCTION refuse_change();
CREATE TRIGGER event_stays BEFORE TRUNCATE ON event EXECUTE FUNCTION refuse_change();

-- The lock comes before the search, so two opposite links at the same moment cannot both pass.
CREATE FUNCTION refuse_cycle() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    PERFORM pg_advisory_xact_lock(4711, 1);
    IF EXISTS (
        WITH RECURSIVE walk(node) AS (
            SELECT NEW.target_node
            UNION
            SELECT l.target_node FROM link l JOIN walk w ON l.origin_node = w.node
            WHERE l.relation = NEW.relation AND l.valid_to IS NULL
        )
        SELECT 1 FROM walk WHERE node = NEW.origin_node
    ) THEN
        RAISE EXCEPTION 'cycle: % % % would lead back to itself', NEW.origin_node, NEW.relation, NEW.target_node
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER link_no_cycle BEFORE INSERT ON link FOR EACH ROW
    WHEN (NEW.relation IN ('child_of', 'supersedes') AND NEW.valid_to IS NULL) EXECUTE FUNCTION refuse_cycle();
