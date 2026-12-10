-- Literature from several sources (brief of 2026-12-04, Thesis\LITERATURE_CONNECTORS_BRIEF.md).
--
--   * papers.staged: records a bulk search created that nobody has read yet. They sit under their own
--     filter on the Papers page until promoted. Every existing paper stays as it is (staged = 0).
--   * gap_metrics.disputed (+ reason, when, who): a novelty signal that was checked against other sources
--     and found wrong is marked, not changed. Existing metrics stay as they are (not disputed).
--   * novelty_checks: each cross-source check (check_novelty), with its per-source counts and flags.
--
-- Adds only: no row is changed or removed. The migration runner applies it once (PRAGMA user_version)
-- after backing the database up; the new table is created only if it does not exist.

ALTER TABLE papers ADD COLUMN staged INTEGER NOT NULL DEFAULT 0 CHECK (staged IN (0, 1));

ALTER TABLE gap_metrics ADD COLUMN disputed INTEGER NOT NULL DEFAULT 0 CHECK (disputed IN (0, 1));
ALTER TABLE gap_metrics ADD COLUMN dispute_reason TEXT;
ALTER TABLE gap_metrics ADD COLUMN disputed_at TEXT;
ALTER TABLE gap_metrics ADD COLUMN disputed_by TEXT;

CREATE TABLE IF NOT EXISTS novelty_checks (
    id          INTEGER PRIMARY KEY,
    code        TEXT NOT NULL UNIQUE,            -- N-001
    query       TEXT NOT NULL,
    from_year   INTEGER,
    to_year     INTEGER,
    topic_id    INTEGER REFERENCES topics (id),
    cell_id     INTEGER REFERENCES framework_cells (id),
    result      TEXT NOT NULL,                   -- JSON: per-source counts, overlap, disagreement flags
    created_at  TEXT NOT NULL,
    created_by  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS novelty_checks_topic ON novelty_checks (topic_id);
