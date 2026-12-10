-- Second round: research gap types, the opportunities and funding register, and an outputs plan per topic.

-- Research gap types (Miles 2017): evidence, knowledge, practical (action-knowledge conflict),
-- methodological, empirical, theoretical, population.
ALTER TABLE research_gaps ADD COLUMN gap_type TEXT
    CHECK (gap_type IS NULL OR gap_type IN ('evidence', 'knowledge', 'practical', 'methodological', 'empirical',
                                            'theoretical', 'population'));

-- Opportunities: funding, grants, scholarships, conferences, calls for papers, training, collaborations.
-- Amounts are in the profile's currency (columns keep the *_pkr naming used everywhere else).
CREATE TABLE opportunities (
    id            INTEGER PRIMARY KEY,
    code          TEXT NOT NULL UNIQUE,          -- O-001
    kind          TEXT NOT NULL CHECK (kind IN ('funding', 'scholarship', 'conference', 'call_for_papers',
                                                'training', 'collaboration', 'equipment_access', 'other')),
    title         TEXT NOT NULL,
    provider      TEXT,                          -- funder, organiser or partner
    url           TEXT,
    amount_pkr    REAL CHECK (amount_pkr IS NULL OR amount_pkr >= 0),
    deadline      TEXT,                          -- YYYY-MM-DD
    status        TEXT NOT NULL DEFAULT 'watching'
                  CHECK (status IN ('watching', 'preparing', 'submitted', 'secured', 'unsuccessful', 'closed')),
    eligibility   TEXT,
    notes         TEXT,
    archived      INTEGER NOT NULL DEFAULT 0 CHECK (archived IN (0, 1)),
    created_at    TEXT NOT NULL,
    created_by    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);
CREATE INDEX opportunities_deadline ON opportunities (deadline);

CREATE TABLE opportunity_topics (
    opportunity_id  INTEGER NOT NULL REFERENCES opportunities (id),
    topic_id        INTEGER NOT NULL REFERENCES topics (id),
    note            TEXT,
    created_at      TEXT NOT NULL,
    created_by      TEXT NOT NULL,
    PRIMARY KEY (opportunity_id, topic_id)
);

-- Outputs plan: what each topic should produce beyond the thesis.
CREATE TABLE topic_outputs (
    id          INTEGER PRIMARY KEY,
    topic_id    INTEGER NOT NULL REFERENCES topics (id),
    kind        TEXT NOT NULL CHECK (kind IN ('paper', 'review', 'conference', 'poster', 'dataset', 'code',
                                              'protocol', 'policy_brief', 'thesis_chapter', 'other')),
    title       TEXT NOT NULL,
    target      TEXT,                            -- journal, venue or audience
    due         TEXT,                            -- free text: a date or "month 10"
    status      TEXT NOT NULL DEFAULT 'planned'
                CHECK (status IN ('planned', 'drafting', 'submitted', 'accepted', 'published', 'dropped')),
    notes       TEXT,
    sort_order  INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL,
    created_by  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX topic_outputs_topic ON topic_outputs (topic_id);
