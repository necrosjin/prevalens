-- Research design: the framed question and sample plan of each topic, cost items that follow the
-- sample size, structured extraction and quality appraisal of papers, and "who is working on it" scans.
-- Vocabulary (question types, designs, measures ...) is checked in research/design.py, not here, so
-- the lists can grow without a migration.

CREATE TABLE topic_framing (
    topic_id             INTEGER PRIMARY KEY REFERENCES topics (id),
    question_type        TEXT,
    population           TEXT,
    setting              TEXT,
    time_frame           TEXT,
    exposure             TEXT,
    comparator           TEXT,
    outcome              TEXT,
    outcome_measurement  TEXT,      -- test with cut-off, or case definition
    measure              TEXT,
    hypothesis           TEXT,
    secondary            TEXT,
    unit                 TEXT,
    design               TEXT,
    sampling             TEXT,
    sample_plan          TEXT NOT NULL DEFAULT '{}',   -- JSON: method, inputs, result (see research/samplesize.py)
    updated_at           TEXT NOT NULL,
    updated_by           TEXT NOT NULL
);

-- A cost item can follow the sample size: quantity = samples (or clusters) x per_unit.
ALTER TABLE cost_items ADD COLUMN scales_with TEXT CHECK (scales_with IN ('samples', 'clusters'));
ALTER TABLE cost_items ADD COLUMN per_unit REAL NOT NULL DEFAULT 1 CHECK (per_unit >= 0);

CREATE TABLE paper_extractions (
    paper_id        INTEGER PRIMARY KEY REFERENCES papers (id),
    question_type   TEXT,
    design          TEXT,
    country         TEXT,
    province        TEXT,           -- several separated by ';'
    district        TEXT,
    setting         TEXT,           -- farm, market, abattoir, hospital, laboratory, community ...
    host            TEXT,           -- several separated by ';'
    pathogen        TEXT,           -- several separated by ';'
    sample_type     TEXT,
    test            TEXT,
    sampling        TEXT,
    n               INTEGER CHECK (n IS NULL OR n >= 0),
    n_positive      INTEGER CHECK (n_positive IS NULL OR n_positive >= 0),
    measure         TEXT,
    estimate        REAL,           -- per cent for proportions; the ratio itself for OR, RR, PR, HR
    ci_low          REAL,
    ci_high         REAL,
    period_start    INTEGER,
    period_end      INTEGER,
    risk_factors    TEXT,
    limitations     TEXT,
    notes           TEXT,
    extracted_from  TEXT CHECK (extracted_from IN ('full_text', 'abstract')),
    extracted_by    TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE TABLE paper_appraisals (
    paper_id        INTEGER PRIMARY KEY REFERENCES papers (id),
    tool            TEXT NOT NULL,
    answers         TEXT NOT NULL DEFAULT '{}',    -- JSON: item number -> answer
    overall         TEXT CHECK (overall IN ('low', 'moderate', 'high')),   -- risk of bias
    overall_source  TEXT CHECK (overall_source IN ('own', 'suggested')),
    reason          TEXT,
    appraised_from  TEXT CHECK (appraised_from IN ('full_text', 'abstract')),
    appraised_by    TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE TABLE field_scans (
    id          INTEGER PRIMARY KEY,
    topic_id    INTEGER REFERENCES topics (id),
    query       TEXT NOT NULL,
    from_year   INTEGER NOT NULL,
    to_year     INTEGER NOT NULL,
    result      TEXT NOT NULL,      -- JSON
    fetched_at  TEXT NOT NULL,
    fetched_by  TEXT NOT NULL
);
CREATE INDEX field_scans_topic ON field_scans (topic_id, id);
