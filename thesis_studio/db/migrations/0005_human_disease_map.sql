-- Human public health content for the epidemiology field's disease map (brief of 2026-12-03,
-- Thesis\DISEASE_MAP_MIGRATION_BRIEF.md). The research moved from zoonoses and livestock to human public
-- health (TB, typhoid, foodborne and blood-borne infection), and the first topic fitted no cell.
--
--   * adds the body system BBV "Blood-borne and systemic" after GI, with cells BBV-S, BBV-I, BBV-L;
--   * renames VECT "Blood and vector-borne" to "Vector-borne" (the code stays VECT);
--   * rewrites the examples of the 21 existing cells.
--
-- Nothing is deleted. Only examples, the VECT name and the sort order change: every cell keeps its id,
-- code, status, notes, summary and timestamps; no cell is set to promising; topics are not touched. The
-- old names and examples are written to the change log first, so History keeps them.
--
-- It applies only to a database whose map is the epidemiology disease map (systems RESP, GI, VECT, NEURO,
-- REPRO, SKIN and AMR; tiers severe, intermediate and low). Brand-new databases and other fields' maps
-- are left alone. Running it again changes nothing (inserts are OR IGNORE; updates write the same values;
-- the change-log entry is written only when something would change).

CREATE TEMP TABLE m5_applies AS
SELECT ((SELECT count(*) FROM body_systems WHERE code IN ('RESP', 'GI', 'VECT', 'NEURO', 'REPRO', 'SKIN', 'AMR')) = 7
        AND (SELECT count(*) FROM tiers WHERE key IN ('severe', 'intermediate', 'low')) = 3) AS yes;

CREATE TEMP TABLE m5_order (code TEXT PRIMARY KEY, sort_order INTEGER NOT NULL);
INSERT INTO m5_order VALUES ('RESP', 0), ('GI', 1), ('BBV', 2), ('VECT', 3), ('NEURO', 4), ('REPRO', 5),
                            ('SKIN', 6), ('AMR', 7);

CREATE TEMP TABLE m5_cells (code TEXT PRIMARY KEY, system TEXT NOT NULL, tier TEXT NOT NULL, examples TEXT NOT NULL);
INSERT INTO m5_cells VALUES
 ('RESP-S', 'RESP', 'severe', 'Pulmonary TB including MDR and XDR-TB; severe pneumonia in under-fives; avian influenza H5N1'),
 ('RESP-I', 'RESP', 'intermediate', 'Seasonal influenza, RSV; extrapulmonary and latent TB; zoonotic (bovine) TB'),
 ('RESP-L', 'RESP', 'low', 'Upper respiratory tract infections; mild livestock respiratory infection'),
 ('GI-S', 'GI', 'severe', 'Typhoid including XDR Salmonella Typhi; cholera; acute watery diarrhoea with dehydration in under-fives'),
 ('GI-I', 'GI', 'intermediate', 'Non-typhoidal Salmonella, Campylobacter, Shigella; hepatitis A and E; foodborne outbreaks'),
 ('GI-L', 'GI', 'low', 'Giardia, Entamoeba, soil-transmitted helminths; mild self-limiting gastroenteritis'),
 ('BBV-S', 'BBV', 'severe', 'Hepatitis C, hepatitis B, HIV; healthcare-associated bloodstream infection and sepsis; transfusion-transmitted infection'),
 ('BBV-I', 'BBV', 'intermediate', 'Brucellosis; leptospirosis; enteric fever bacteraemia; occupational needlestick exposure'),
 ('BBV-L', 'BBV', 'low', 'Asymptomatic carriage and screen-detected infection with no current disease'),
 ('VECT-S', 'VECT', 'severe', 'Crimean-Congo haemorrhagic fever; severe dengue; falciparum malaria'),
 ('VECT-I', 'VECT', 'intermediate', 'Uncomplicated dengue, chikungunya; vivax malaria; Theileria, Babesia and Anaplasma in livestock'),
 ('VECT-L', 'VECT', 'low', 'Silent tick-borne carriage; vector surveillance with no human cases'),
 ('NEURO-S', 'NEURO', 'severe', 'Rabies; bacterial meningitis; neonatal tetanus; polio and AFP surveillance'),
 ('NEURO-I', 'NEURO', 'intermediate', 'Neurocysticercosis; listeriosis; toxoplasmosis in pregnancy'),
 ('NEURO-L', 'NEURO', 'low', 'Few human candidates; Coenurus (gid) in sheep'),
 ('REPRO-S', 'REPRO', 'severe', 'Maternal sepsis; congenital syphilis; mother-to-child transmission of HIV or hepatitis B'),
 ('REPRO-I', 'REPRO', 'intermediate', 'Brucellosis in pregnancy, Q fever; reproductive tract infections'),
 ('REPRO-L', 'REPRO', 'low', 'Few candidates'),
 ('SKIN-S', 'SKIN', 'severe', 'Cutaneous anthrax; necrotising soft tissue infection'),
 ('SKIN-I', 'SKIN', 'intermediate', 'Cutaneous leishmaniasis; scabies; lumpy skin disease in livestock'),
 ('SKIN-L', 'SKIN', 'low', 'Ringworm, orf; minor pyoderma'),
 ('AMR-S', 'AMR', 'severe', 'Pan-resistant and carbapenem-resistant Gram-negatives; XDR typhoid; MDR and XDR-TB'),
 ('AMR-I', 'AMR', 'intermediate', 'ESBL E. coli in humans, poultry and milk; MRSA; azithromycin non-susceptibility in Salmonella Typhi'),
 ('AMR-L', 'AMR', 'low', 'Antibiotic prescribing and use patterns in clinics, pharmacies and farms');

-- Will anything change? (Used so a re-run writes no second change-log entry.)
CREATE TEMP TABLE m5_pending AS
SELECT (SELECT yes FROM m5_applies) AND (
         NOT EXISTS (SELECT 1 FROM body_systems WHERE code = 'BBV')
         OR EXISTS (SELECT 1 FROM body_systems WHERE code = 'VECT' AND name <> 'Vector-borne')
         OR EXISTS (SELECT 1 FROM m5_order o JOIN body_systems b ON b.code = o.code WHERE b.sort_order <> o.sort_order)
         OR EXISTS (SELECT 1 FROM m5_cells n LEFT JOIN framework_cells c ON c.code = n.code
                    WHERE c.id IS NULL OR c.examples IS NOT n.examples)) AS yes;

-- 1. History first: the map as it was, and as it will be.
INSERT INTO change_log (at, actor, channel, tool, source, reason, entity, entity_id, action, before, after)
SELECT strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime')
         || printf('%+03d:%02d', off / 60, abs(off) % 60),
       'system', 'system', 'migration 0005', NULL,
       'Disease map reworded for human public health (TB, typhoid, foodborne and blood-borne infection); '
         || 'new system BBV; VECT renamed. Brief of 2026-12-03.',
       'framework', 'disease map', 'update',
       json_object(
         'systems', (SELECT json_group_array(json_object('code', code, 'name', name, 'sort_order', sort_order))
                     FROM (SELECT * FROM body_systems ORDER BY sort_order)),
         'examples', (SELECT json_group_object(code, examples) FROM framework_cells)),
       json_object(
         'systems', (SELECT json_group_array(json_object('code', o.code, 'sort_order', o.sort_order,
                       'name', CASE o.code WHEN 'BBV' THEN 'Blood-borne and systemic' WHEN 'VECT' THEN 'Vector-borne'
                                 ELSE (SELECT name FROM body_systems b WHERE b.code = o.code) END))
                     FROM (SELECT * FROM m5_order ORDER BY sort_order) o),
         'examples', (SELECT json_group_object(code, examples) FROM m5_cells))
FROM (SELECT CAST(round((julianday('now', 'localtime') - julianday('now')) * 1440) AS INTEGER) AS off)
WHERE (SELECT yes FROM m5_pending);

-- 2. The new system, then the rename and the order.
INSERT OR IGNORE INTO body_systems (code, name, cross_cutting, sort_order)
SELECT 'BBV', 'Blood-borne and systemic', 0, 2 WHERE (SELECT yes FROM m5_applies);

UPDATE body_systems SET name = 'Vector-borne'
WHERE code = 'VECT' AND name <> 'Vector-borne' AND (SELECT yes FROM m5_applies);

UPDATE body_systems SET sort_order = (SELECT o.sort_order FROM m5_order o WHERE o.code = body_systems.code)
WHERE code IN (SELECT code FROM m5_order)
  AND sort_order <> (SELECT o.sort_order FROM m5_order o WHERE o.code = body_systems.code)
  AND (SELECT yes FROM m5_applies);

-- 3. The three new cells (status to_verify).
INSERT OR IGNORE INTO framework_cells (code, tier_key, system_id, examples, status, created_at, updated_at)
SELECT n.code, n.tier, b.id, n.examples, 'to_verify',
       strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime') || printf('%+03d:%02d', t.off / 60, abs(t.off) % 60),
       strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime') || printf('%+03d:%02d', t.off / 60, abs(t.off) % 60)
FROM m5_cells n
JOIN body_systems b ON b.code = n.system
JOIN (SELECT CAST(round((julianday('now', 'localtime') - julianday('now')) * 1440) AS INTEGER) AS off) t
WHERE n.system = 'BBV' AND (SELECT yes FROM m5_applies);

-- 4. New examples on the 21 existing cells. Only the examples column changes (not status, notes,
--    summary or updated_at).
UPDATE framework_cells SET examples = (SELECT n.examples FROM m5_cells n WHERE n.code = framework_cells.code)
WHERE code IN (SELECT code FROM m5_cells)
  AND examples IS NOT (SELECT n.examples FROM m5_cells n WHERE n.code = framework_cells.code)
  AND (SELECT yes FROM m5_applies);

DROP TABLE m5_pending;
DROP TABLE m5_cells;
DROP TABLE m5_order;
DROP TABLE m5_applies;
