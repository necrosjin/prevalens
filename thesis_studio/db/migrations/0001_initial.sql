-- Thesis Studio schema, version 1.
-- Conventions: codes (T-001, P-0001 ...) are what people and Claude use; integer ids are internal.
-- Timestamps are local ISO-8601 with offset. Nothing is hard-deleted: rows are archived.
-- created_by / scored_by values: me, claude, import, system.

-- ---------------------------------------------------------------- settings
CREATE TABLE settings (
    key         TEXT PRIMARY KEY,
    value       TEXT NOT NULL,              -- JSON
    updated_at  TEXT NOT NULL
);

CREATE TABLE criteria (
    key          TEXT PRIMARY KEY,          -- novelty, publishability, ...
    label        TEXT NOT NULL,
    description  TEXT,
    kind         TEXT NOT NULL DEFAULT 'judged' CHECK (kind IN ('judged', 'hybrid', 'computed')),
    scored_by    TEXT NOT NULL DEFAULT 'anyone' CHECK (scored_by IN ('anyone', 'me')),
    floor        REAL CHECK (floor IS NULL OR (floor >= 0 AND floor <= 5)),
    rubric       TEXT NOT NULL DEFAULT '{}',  -- JSON {"0": "...", "1": "...", "3": "...", "5": "..."}
    sort_order   INTEGER NOT NULL,
    active       INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
);

CREATE TABLE weight_sets (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    status      TEXT NOT NULL CHECK (status IN ('proposed', 'approved', 'archived')),
    is_active   INTEGER NOT NULL DEFAULT 0 CHECK (is_active IN (0, 1)),
    note        TEXT,
    created_at  TEXT NOT NULL,
    created_by  TEXT NOT NULL
);
CREATE UNIQUE INDEX weight_sets_one_active ON weight_sets (is_active) WHERE is_active = 1;

CREATE TABLE criterion_weights (
    weight_set_id  INTEGER NOT NULL REFERENCES weight_sets (id),
    criterion_key  TEXT NOT NULL REFERENCES criteria (key),
    weight         REAL NOT NULL CHECK (weight >= 0),
    PRIMARY KEY (weight_set_id, criterion_key)
);

CREATE TABLE gate_checks (
    key          TEXT PRIMARY KEY,          -- budget, samples, tests, ethics, timeline
    label        TEXT NOT NULL,
    description  TEXT,
    mode         TEXT NOT NULL CHECK (mode IN ('judged', 'computed')),
    sort_order   INTEGER NOT NULL,
    active       INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
);

-- ---------------------------------------------------------------- plan and disease map
CREATE TABLE phases (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    period      TEXT,
    status      TEXT NOT NULL CHECK (status IN ('todo', 'next', 'current', 'done')),
    work        TEXT,
    output      TEXT,
    sort_order  INTEGER NOT NULL
);

CREATE TABLE tiers (
    key         TEXT PRIMARY KEY,           -- severe, intermediate, low
    label       TEXT NOT NULL,
    definition  TEXT,
    cost_note   TEXT,
    sort_order  INTEGER NOT NULL
);

CREATE TABLE body_systems (
    id             INTEGER PRIMARY KEY,
    code           TEXT NOT NULL UNIQUE,    -- RESP, GI, VECT, NEURO, REPRO, SKIN, AMR
    name           TEXT NOT NULL UNIQUE,
    cross_cutting  INTEGER NOT NULL DEFAULT 0 CHECK (cross_cutting IN (0, 1)),
    sort_order     INTEGER NOT NULL
);

CREATE TABLE framework_cells (
    id                    INTEGER PRIMARY KEY,
    code                  TEXT NOT NULL UNIQUE,   -- GI-I = gastrointestinal, intermediate
    tier_key              TEXT NOT NULL REFERENCES tiers (key),
    system_id             INTEGER NOT NULL REFERENCES body_systems (id),
    examples              TEXT,
    status                TEXT NOT NULL DEFAULT 'to_verify'
                          CHECK (status IN ('to_verify', 'verified', 'promising', 'dropped')),
    burden_note           TEXT,
    research_volume_note  TEXT,
    sample_sources_note   TEXT,
    test_cost_note        TEXT,
    summary               TEXT,
    created_at            TEXT NOT NULL,
    updated_at            TEXT NOT NULL,
    UNIQUE (tier_key, system_id)
);

-- ---------------------------------------------------------------- evidence
CREATE TABLE papers (
    id             INTEGER PRIMARY KEY,
    code           TEXT NOT NULL UNIQUE,    -- P-0001
    doi            TEXT,                    -- normalised: lower case, no https://doi.org/ prefix
    pmid           TEXT,
    pmcid          TEXT,
    openalex_id    TEXT,
    title          TEXT NOT NULL,
    title_norm     TEXT NOT NULL,           -- for near-duplicate matching
    authors        TEXT,
    year           INTEGER,
    journal        TEXT,
    country        TEXT,                    -- where the study was done
    study_design   TEXT,
    sample_size    TEXT,
    host_species   TEXT,
    key_findings   TEXT,
    abstract       TEXT,
    url            TEXT,
    pdf_path       TEXT,                    -- relative to Thesis\, usually under 03 Papers\
    evidence_type  TEXT NOT NULL DEFAULT 'primary'
                   CHECK (evidence_type IN ('systematic_review', 'review', 'primary', 'preprint', 'grey')),
    source_tool    TEXT,                    -- PubMed, Consensus, Elicit, OpenAlex ...
    citation_key   TEXT UNIQUE,             -- BibTeX key, for Zotero and the writing module
    zotero_key     TEXT,
    tags           TEXT NOT NULL DEFAULT '[]',  -- JSON list, e.g. ["supervisor"]
    archived       INTEGER NOT NULL DEFAULT 0 CHECK (archived IN (0, 1)),
    created_at     TEXT NOT NULL,
    created_by     TEXT NOT NULL,
    updated_at     TEXT NOT NULL
);
CREATE UNIQUE INDEX papers_doi ON papers (doi) WHERE doi IS NOT NULL;
CREATE UNIQUE INDEX papers_pmid ON papers (pmid) WHERE pmid IS NOT NULL;
CREATE INDEX papers_title_norm ON papers (title_norm);
CREATE INDEX papers_year ON papers (year);

CREATE VIRTUAL TABLE papers_fts USING fts5 (
    title, abstract, key_findings, authors, journal,
    content = 'papers', content_rowid = 'id'
);
CREATE TRIGGER papers_fts_insert AFTER INSERT ON papers BEGIN
    INSERT INTO papers_fts (rowid, title, abstract, key_findings, authors, journal)
    VALUES (new.id, new.title, new.abstract, new.key_findings, new.authors, new.journal);
END;
CREATE TRIGGER papers_fts_delete AFTER DELETE ON papers BEGIN
    INSERT INTO papers_fts (papers_fts, rowid, title, abstract, key_findings, authors, journal)
    VALUES ('delete', old.id, old.title, old.abstract, old.key_findings, old.authors, old.journal);
END;
CREATE TRIGGER papers_fts_update AFTER UPDATE ON papers BEGIN
    INSERT INTO papers_fts (papers_fts, rowid, title, abstract, key_findings, authors, journal)
    VALUES ('delete', old.id, old.title, old.abstract, old.key_findings, old.authors, old.journal);
    INSERT INTO papers_fts (rowid, title, abstract, key_findings, authors, journal)
    VALUES (new.id, new.title, new.abstract, new.key_findings, new.authors, new.journal);
END;

CREATE TABLE research_gaps (
    id          INTEGER PRIMARY KEY,
    code        TEXT NOT NULL UNIQUE,       -- G-0001
    paper_id    INTEGER NOT NULL REFERENCES papers (id),
    text        TEXT NOT NULL,
    text_norm   TEXT NOT NULL,
    quote       TEXT,                       -- the paper's own words, when available
    created_at  TEXT NOT NULL,
    created_by  TEXT NOT NULL,
    UNIQUE (paper_id, text_norm)
);

-- ---------------------------------------------------------------- topics
CREATE TABLE topics (
    id                   INTEGER PRIMARY KEY,
    code                 TEXT NOT NULL UNIQUE,   -- T-001
    cell_id              INTEGER REFERENCES framework_cells (id),
    title                TEXT NOT NULL,
    research_question    TEXT,
    pathogen             TEXT,
    host_species         TEXT,
    study_design         TEXT,
    route                TEXT CHECK (route IS NULL OR route IN ('data', 'lab', 'field', 'mixed')),
    ai_gis_component     TEXT,
    objectives           TEXT,
    methods_summary      TEXT,
    sample_availability  TEXT CHECK (sample_availability IS NULL
                                     OR sample_availability IN ('easy', 'moderate', 'hard')),
    sample_cost_pkr      REAL CHECK (sample_cost_pkr IS NULL OR sample_cost_pkr >= 0),
    sample_source        TEXT,
    sample_size_needed   TEXT,
    duration_months      REAL CHECK (duration_months IS NULL OR duration_months > 0),
    external_dependency  TEXT,                   -- outside lab or data owner the topic depends on
    cost_low_pkr         REAL CHECK (cost_low_pkr IS NULL OR cost_low_pkr >= 0),   -- used when there is no breakdown
    cost_high_pkr        REAL CHECK (cost_high_pkr IS NULL OR cost_high_pkr >= 0),
    openalex_queries     TEXT NOT NULL DEFAULT '{}',  -- JSON {"core": "...", "method": "..."}
    status               TEXT NOT NULL DEFAULT 'idea'
                         CHECK (status IN ('idea', 'candidate', 'shortlisted', 'finalist', 'chosen', 'dropped')),
    status_reason        TEXT,
    variant_of           INTEGER REFERENCES topics (id),
    notes                TEXT,
    archived             INTEGER NOT NULL DEFAULT 0 CHECK (archived IN (0, 1)),
    created_at           TEXT NOT NULL,
    created_by           TEXT NOT NULL,
    updated_at           TEXT NOT NULL,
    CHECK (cost_low_pkr IS NULL OR cost_high_pkr IS NULL OR cost_low_pkr <= cost_high_pkr)
);
CREATE INDEX topics_cell ON topics (cell_id);

CREATE TABLE cost_items (
    id                  INTEGER PRIMARY KEY,
    topic_id            INTEGER NOT NULL REFERENCES topics (id),
    category            TEXT NOT NULL CHECK (category IN ('samples', 'tests', 'travel', 'consumables',
                                             'equipment', 'software', 'publication', 'ethics', 'other')),
    description         TEXT NOT NULL,
    quantity            REAL NOT NULL DEFAULT 1 CHECK (quantity >= 0),
    unit_cost_low_pkr   REAL NOT NULL CHECK (unit_cost_low_pkr >= 0),
    unit_cost_high_pkr  REAL NOT NULL CHECK (unit_cost_high_pkr >= unit_cost_low_pkr),
    source              TEXT,
    is_quote            INTEGER NOT NULL DEFAULT 0 CHECK (is_quote IN (0, 1)),  -- a real lab quote, not an estimate
    sort_order          INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX cost_items_topic ON cost_items (topic_id);

CREATE TABLE evidence_links (
    id          INTEGER PRIMARY KEY,
    paper_id    INTEGER NOT NULL REFERENCES papers (id),
    topic_id    INTEGER REFERENCES topics (id),
    cell_id     INTEGER REFERENCES framework_cells (id),
    role        TEXT NOT NULL CHECK (role IN ('supports_need', 'names_gap', 'prior_work',
                                              'method', 'against', 'context')),
    gap_id      INTEGER REFERENCES research_gaps (id),
    note        TEXT,
    created_at  TEXT NOT NULL,
    created_by  TEXT NOT NULL,
    CHECK ((topic_id IS NULL) <> (cell_id IS NULL))
);
CREATE UNIQUE INDEX evidence_links_topic ON evidence_links (paper_id, topic_id, role, COALESCE(gap_id, 0))
    WHERE topic_id IS NOT NULL;
CREATE UNIQUE INDEX evidence_links_cell ON evidence_links (paper_id, cell_id, role, COALESCE(gap_id, 0))
    WHERE cell_id IS NOT NULL;

CREATE TABLE gate_results (
    topic_id       INTEGER NOT NULL REFERENCES topics (id),
    check_key      TEXT NOT NULL REFERENCES gate_checks (key),
    result         TEXT NOT NULL CHECK (result IN ('pass', 'fail', 'unknown')),
    justification  TEXT NOT NULL CHECK (length(trim(justification)) > 0),
    evidence       TEXT,
    set_by         TEXT NOT NULL,
    set_at         TEXT NOT NULL,
    PRIMARY KEY (topic_id, check_key)
);

CREATE TABLE scores (
    id             INTEGER PRIMARY KEY,
    topic_id       INTEGER NOT NULL REFERENCES topics (id),
    criterion_key  TEXT NOT NULL REFERENCES criteria (key),
    value          REAL NOT NULL CHECK (value >= 0 AND value <= 5),
    justification  TEXT NOT NULL CHECK (length(trim(justification)) > 0),
    rubric_anchor  INTEGER CHECK (rubric_anchor IS NULL OR (rubric_anchor >= 0 AND rubric_anchor <= 5)),
    scored_by      TEXT NOT NULL CHECK (scored_by IN ('me', 'claude')),
    status         TEXT NOT NULL CHECK (status IN ('unreviewed', 'reviewed', 'suggested',
                                                   'superseded', 'rejected')),
    created_at     TEXT NOT NULL,
    reviewed_at    TEXT
);
-- Exactly one score per topic and criterion counts: the unreviewed or reviewed one.
CREATE UNIQUE INDEX scores_current ON scores (topic_id, criterion_key)
    WHERE status IN ('unreviewed', 'reviewed');
CREATE INDEX scores_topic ON scores (topic_id);

CREATE TABLE score_evidence (
    score_id  INTEGER NOT NULL REFERENCES scores (id),
    paper_id  INTEGER NOT NULL REFERENCES papers (id),
    PRIMARY KEY (score_id, paper_id)
);

CREATE TABLE comparisons (
    id          INTEGER PRIMARY KEY,
    topic_a     INTEGER NOT NULL REFERENCES topics (id),
    topic_b     INTEGER NOT NULL REFERENCES topics (id),
    preference  INTEGER NOT NULL CHECK (preference BETWEEN -2 AND 2),  -- 2 strongly A ... -2 strongly B
    note        TEXT,
    created_at  TEXT NOT NULL,
    CHECK (topic_a <> topic_b)
);

CREATE TABLE ranking_runs (
    id             INTEGER PRIMARY KEY,
    run_at         TEXT NOT NULL,
    weight_set_id  INTEGER REFERENCES weight_sets (id),
    label          TEXT,
    params         TEXT NOT NULL,   -- JSON
    inputs_hash    TEXT NOT NULL,
    results        TEXT NOT NULL,   -- JSON
    created_by     TEXT NOT NULL
);

-- ---------------------------------------------------------------- searches and gap metrics
CREATE TABLE searches (
    id                  INTEGER PRIMARY KEY,
    code                TEXT NOT NULL UNIQUE,   -- S-001
    searched_on         TEXT NOT NULL,          -- date
    tool                TEXT NOT NULL,
    query               TEXT NOT NULL,
    filters             TEXT,
    hits                INTEGER CHECK (hits IS NULL OR hits >= 0),
    relevant            INTEGER CHECK (relevant IS NULL OR relevant >= 0),
    purpose             TEXT,
    notes               TEXT,
    topic_id            INTEGER REFERENCES topics (id),
    cell_id             INTEGER REFERENCES framework_cells (id),
    is_disconfirmation  INTEGER NOT NULL DEFAULT 0 CHECK (is_disconfirmation IN (0, 1)),
    created_at          TEXT NOT NULL,
    created_by          TEXT NOT NULL
);

CREATE TABLE search_results (
    search_id  INTEGER NOT NULL REFERENCES searches (id),
    paper_id   INTEGER NOT NULL REFERENCES papers (id),
    PRIMARY KEY (search_id, paper_id)
);

CREATE TABLE gap_metrics (
    id                      INTEGER PRIMARY KEY,
    topic_id                INTEGER REFERENCES topics (id),
    cell_id                 INTEGER REFERENCES framework_cells (id),
    query_core              TEXT NOT NULL,
    query_method            TEXT,
    total_count             INTEGER,
    pk_count                INTEGER,
    south_asia_count        INTEGER,
    recent5_count           INTEGER,
    prior5_count            INTEGER,
    reviews_recent_count    INTEGER,
    preprints_recent_count  INTEGER,
    method_count            INTEGER,
    by_year                 TEXT,           -- JSON {year: count}
    fetched_at              TEXT NOT NULL,
    source                  TEXT NOT NULL DEFAULT 'openalex',
    CHECK ((topic_id IS NULL) <> (cell_id IS NULL))
);

-- ---------------------------------------------------------------- records
CREATE TABLE decisions (
    id          INTEGER PRIMARY KEY,
    code        TEXT NOT NULL UNIQUE,       -- D-001
    decided_on  TEXT NOT NULL,
    decision    TEXT NOT NULL,
    rationale   TEXT,
    topic_id    INTEGER REFERENCES topics (id),
    created_at  TEXT NOT NULL,
    created_by  TEXT NOT NULL
);

CREATE TABLE open_questions (
    id           INTEGER PRIMARY KEY,       -- keeps the hub's numbers (6, 7, ...)
    question     TEXT NOT NULL,
    owner        TEXT,
    status       TEXT NOT NULL CHECK (status IN ('open', 'later', 'done')),
    answer       TEXT,
    resolved_at  TEXT,
    created_at   TEXT NOT NULL,
    created_by   TEXT NOT NULL
);

CREATE TABLE meetings (
    id            INTEGER PRIMARY KEY,
    held_on       TEXT NOT NULL,
    title         TEXT NOT NULL,
    attendees     TEXT,
    notes         TEXT,
    action_items  TEXT,
    created_at    TEXT NOT NULL,
    created_by    TEXT NOT NULL
);

CREATE TABLE notes (
    id           INTEGER PRIMARY KEY,
    entity_type  TEXT NOT NULL,             -- topic, paper, cell, meeting ...
    entity_id    INTEGER NOT NULL,
    body         TEXT NOT NULL,
    created_at   TEXT NOT NULL,
    created_by   TEXT NOT NULL
);
CREATE INDEX notes_entity ON notes (entity_type, entity_id);

-- ---------------------------------------------------------------- audit
CREATE TABLE change_log (
    id         INTEGER PRIMARY KEY,
    at         TEXT NOT NULL,
    actor      TEXT NOT NULL CHECK (actor IN ('me', 'claude', 'import', 'system')),
    channel    TEXT NOT NULL CHECK (channel IN ('app', 'mcp', 'cli', 'import', 'system')),
    tool       TEXT,                        -- MCP tool, page or command
    source     TEXT,                        -- connector the data came from
    reason     TEXT,
    entity     TEXT NOT NULL,
    entity_id  TEXT NOT NULL,
    action     TEXT NOT NULL CHECK (action IN ('create', 'update', 'archive', 'link', 'unlink', 'delete')),
    before     TEXT,                        -- JSON
    after      TEXT                         -- JSON
);
CREATE INDEX change_log_entity ON change_log (entity, entity_id);
CREATE INDEX change_log_at ON change_log (at);
