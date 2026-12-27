-- Migration 0008: the student's own words for a paper's aim and method, beside key_findings, for the findings table.
-- Only adds two empty columns; nothing already stored changes.

ALTER TABLE papers ADD COLUMN aim TEXT;
ALTER TABLE papers ADD COLUMN method TEXT;
