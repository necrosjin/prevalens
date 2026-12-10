-- Topic lenses: other ways into a topic besides the disease map (causes and risks, groups at risk,
-- the health system, data sources, methods, cost, priority lists). Each lens holds items that are
-- checked like disease-map cells (to verify, verified, promising, dropped). A topic needs at least one
-- promising anchor: its disease-map cell or one of its lens items.
-- Also: sources that are not papers (policies, priority lists, datasets, the supervisor's work ...).

CREATE TABLE lenses (
    key          TEXT PRIMARY KEY,
    label        TEXT NOT NULL,
    prefix       TEXT NOT NULL UNIQUE,     -- item codes: CR-01, GR-01 ...
    question     TEXT NOT NULL,            -- the question this lens asks
    description  TEXT NOT NULL,
    sort_order   INTEGER NOT NULL
);

CREATE TABLE lens_items (
    id            INTEGER PRIMARY KEY,
    code          TEXT NOT NULL UNIQUE,
    lens_key      TEXT NOT NULL REFERENCES lenses (key),
    name          TEXT NOT NULL,
    description   TEXT,
    why_it_matters TEXT,                   -- burden, policy weight, gap: why a thesis here could matter
    examples      TEXT,                    -- example topics
    framing_hint  TEXT NOT NULL DEFAULT '{}',   -- JSON: how the item fills a research question
    status        TEXT NOT NULL DEFAULT 'to_verify'
                  CHECK (status IN ('to_verify', 'verified', 'promising', 'dropped')),
    evidence_note TEXT,                    -- what the checking found
    origin        TEXT NOT NULL DEFAULT 'starter' CHECK (origin IN ('starter', 'added')),
    archived      INTEGER NOT NULL DEFAULT 0 CHECK (archived IN (0, 1)),
    created_at    TEXT NOT NULL,
    created_by    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);
CREATE INDEX lens_items_lens ON lens_items (lens_key, code);

CREATE TABLE topic_lens_items (
    topic_id    INTEGER NOT NULL REFERENCES topics (id),
    item_id     INTEGER NOT NULL REFERENCES lens_items (id),
    created_at  TEXT NOT NULL,
    created_by  TEXT NOT NULL,
    PRIMARY KEY (topic_id, item_id)
);

CREATE TABLE lens_item_papers (
    item_id     INTEGER NOT NULL REFERENCES lens_items (id),
    paper_id    INTEGER NOT NULL REFERENCES papers (id),
    role        TEXT NOT NULL CHECK (role IN ('supports_need', 'names_gap', 'prior_work', 'method', 'against', 'context')),
    note        TEXT,
    created_at  TEXT NOT NULL,
    created_by  TEXT NOT NULL,
    PRIMARY KEY (item_id, paper_id, role)
);

CREATE TABLE sources (
    id          INTEGER PRIMARY KEY,
    code        TEXT NOT NULL UNIQUE,      -- SRC-001
    kind        TEXT NOT NULL CHECK (kind IN ('policy', 'priority_list', 'dataset', 'report', 'supervisor',
                                              'expert', 'news', 'other')),
    title       TEXT NOT NULL,
    issuer      TEXT,                      -- who issued or holds it
    year        INTEGER,
    url         TEXT,
    access      TEXT,                      -- for datasets: who holds it and how to get it
    note        TEXT,
    verified    INTEGER NOT NULL DEFAULT 0 CHECK (verified IN (0, 1)),   -- details checked against the source itself
    created_at  TEXT NOT NULL,
    created_by  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE TABLE source_links (
    id          INTEGER PRIMARY KEY,
    source_id   INTEGER NOT NULL REFERENCES sources (id),
    item_id     INTEGER REFERENCES lens_items (id),
    topic_id    INTEGER REFERENCES topics (id),
    role        TEXT NOT NULL CHECK (role IN ('supports_need', 'names_gap', 'priority', 'data_access', 'method', 'context')),
    note        TEXT,
    created_at  TEXT NOT NULL,
    created_by  TEXT NOT NULL,
    CHECK ((item_id IS NULL) <> (topic_id IS NULL))
);
CREATE UNIQUE INDEX source_links_unique ON source_links (source_id, COALESCE(item_id, 0), COALESCE(topic_id, 0), role);
