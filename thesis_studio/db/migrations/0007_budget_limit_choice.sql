-- Migration 0007: the budget can be "no limit".
--
-- The budget setting gains "applies": true when the thesis has a budget limit, false when none applies.
-- With no limit the budget check is left out of the feasibility gate entirely; costs are still recorded.
-- No table changes: the budget lives in the settings table as JSON.
--
-- 1. A budget stored as 0 meant "no limit" (a blank amount used to be saved as 0): it becomes
--    applies = false with no amount. The change is written to the change log, before and after.
-- 2. Every other budget gets applies = true, so it keeps working exactly as before.
-- Safe to run twice: both steps only touch budgets that still need them.

INSERT INTO change_log (at, actor, channel, tool, reason, entity, entity_id, action, before, after)
SELECT strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'), 'system', 'system', 'migration 0007',
       'A budget of 0 meant no limit: recorded as "No budget limit applies"', 'setting', 'budget', 'update',
       json_object('value', json(value)), NULL
FROM settings
WHERE key = 'budget' AND json_extract(value, '$.amount_pkr') = 0 AND json_type(value, '$.applies') IS NULL;

UPDATE settings
SET value = json_set(value, '$.applies', json('false'), '$.amount_pkr', json('null')),
    updated_at = strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')
WHERE key = 'budget' AND json_extract(value, '$.amount_pkr') = 0 AND json_type(value, '$.applies') IS NULL;

UPDATE change_log
SET after = (SELECT json_object('value', json(value)) FROM settings WHERE key = 'budget')
WHERE tool = 'migration 0007' AND entity = 'setting' AND entity_id = 'budget' AND after IS NULL;

UPDATE settings
SET value = json_set(value, '$.applies', json('true'))
WHERE key = 'budget' AND json_type(value, '$.applies') IS NULL;
