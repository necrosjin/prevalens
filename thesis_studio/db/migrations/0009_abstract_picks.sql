-- What the optional offline model picked out of a paper's abstract, for the findings table. Only a cache: the
-- hash ties it to the abstract it was read from, and the student's own words (aim, method, key_findings) come first.
CREATE TABLE IF NOT EXISTS abstract_picks (
    paper_id      INTEGER PRIMARY KEY REFERENCES papers (id),
    abstract_hash TEXT NOT NULL,
    picks         TEXT NOT NULL
);
