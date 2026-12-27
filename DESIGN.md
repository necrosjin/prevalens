# Prevalens (formerly Thesis Studio): approved design

Renamed from Thesis Studio to Prevalens on 2026-11-28 (version 0.8.0). Display names only; internal
names (folder, package, database file, connector id, backup task, repos) are unchanged.

Approved by the first student on 2026-11-27 (all proposed defaults, with a provisional budget ceiling).
This file records what was agreed so later stages (and later chats) build the same thing. Since version
0.9.0 everything that was specific to that student (name, supervisor, university, country, currency,
budget) comes from the profile made at setup; version 0.10.0 moved new databases to the user-data folder.

This is a record of past decisions, not a guide to the app as it is now. Where it differs from the code or the
README (for example in the names of the criteria), the code and the README are right.

## Decisions taken at approval

| # | Question | Decision |
|---|---|---|
| 1 | Claude's scores | Count in the ranking straight away, marked **unreviewed**, and lower the topic's confidence. Nothing reaches the final 3 until you have reviewed its scores. Only you score "Your interest". Claude can never overwrite a score you set; its later proposals wait as suggestions. |
| 2 | Shape of the final 3 | A portfolio: one **safe**, one **balanced**, one **ambitious**, no two sharing a pathogen or disease-map cell. |
| 3 | Criteria | Add **Supervisor fit (*supervisor's name*)** as a 7th criterion. Weights are re-proposed and stay a proposal until you approve them in Settings. |
| 4 | Budget | A provisional ceiling for the gate, shown as provisional until the real budget is known. |
| 5 | Old hub | The app takes over `data\hub_data.json` and `Thesis Hub.html`. The database is the source of truth; the app rewrites both in the old format so `build_hub.py` keeps working. The original is kept as `data\hub_data.original.json`. |
| 6 | Storage | The database lives on the student's own computer, with an automatic backup on start (keep 14) and a one-click backup. |
| 7 | References | Zotero-compatible papers library (BibTeX/CSL-JSON, matched by DOI). PDFs stay where they are and are linked, not copied. |
| 8 | OpenAlex | The app calls OpenAlex itself, with the contact email stored in Settings. |
| – | Desktop app (2026-11-27, before stage 2) | Option B: an **Electron** window with **React + TypeScript** pages (Vite), talking to a Python JSON API. Replaces the Flask + HTMX + pywebview plan. All logic stays in Python. |

## Architecture

- **App:** Electron window (`desktop\electron`) starts the Python backend (`thesis_studio.server`) on 127.0.0.1 with a per-launch token, then shows the React pages (`desktop\src`, built to `desktop\dist` and served by the backend). Sandboxed renderer, no Node in the page, single instance. Started from the `Thesis Studio` shortcut; `setup.bat` installs or repairs everything.
- **Database:** one SQLite file, `studio\data\thesis_studio.db`, WAL mode with a busy timeout so the app and the MCP server can both write. Plain `sqlite3` plus pydantic, no ORM. Numbered SQL migrations tracked with `PRAGMA user_version`; a backup is taken before any migration runs on a database with data.
- **One service layer** (`thesis_studio/services`). Pages and MCP tools call the same functions, so validation, de-duplication and the audit log live in one place.
- **Ranking engine** (`thesis_studio/ranking`) is pure Python with no database access, so it can be tested exhaustively.
- **MCP server** (`thesis_studio/mcp_server`): official `mcp` SDK over stdio, registered with the Claude desktop app.
- **Own virtual environment** in `studio\.venv` with pinned versions.

```
(app folder)\
  DESIGN.md  README.md  requirements.txt  pyproject.toml
  thesis_studio\
    db\          connection, migrations
    services\    the only code that writes
    ranking\     pure functions: gate, score, simulation, AHP, selection, report
    gapmetrics\  OpenAlex client with cache        (stage 3)
    dataio\      hub import, exports, backup
    mcp_server\  stdio server                      (stage 2)
    api.py       JSON API for the desktop app
    server.py    backend process Electron starts
  desktop\       Electron + React desktop app
  data\          thesis_studio.db, backups\
  tests\
```

## Audit rule

Every write goes through the service layer and records, in `change_log`: when, **who** (`me`, `claude`, `import`, `system`),
**channel** (`app`, `mcp`, `cli`, `import`, `system`), the tool or page, the **source** connector (PubMed, Elicit, ...), an optional
reason, the entity, and the before and after values. Nothing is hard-deleted; records are archived.

## Database (migration 0001)

- **Settings:** `settings` (key → JSON), `criteria` (weight-independent definition, who may score, minimum score, 0–5 rubric), `weight_sets` + `criterion_weights` (versioned; one active), `gate_checks` (judged or computed).
- **Disease map:** `phases`, `tiers`, `body_systems`, `framework_cells` (status `to_verify` / `verified` / `promising` / `dropped`; burden, research volume, sample source and test cost notes). Cells have codes such as `GI-I` (gastrointestinal, intermediate).
- **Evidence:** `papers` (unique by normalised DOI and by PMID; near-duplicate titles are reported, not inserted; full-text index), `research_gaps` (gaps stated by papers), `evidence_links` (paper → topic or cell with a role), `searches` + `search_results`, `gap_metrics`.
- **Topics:** `topics` (codes `T-001`), `cost_items`, `gate_results`, `scores` + `score_evidence`, `comparisons`, `ranking_runs`.
- **Records:** `decisions`, `open_questions` (keeping ids 6–16), `meetings`, `notes`.
- **Audit:** `change_log`.

Evidence roles: `supports_need`, `names_gap`, `prior_work` (threatens novelty), `method` (method precedent), `against`, `context`.

Cell rule: `verified` means checked; `promising` means checked and chosen for topic generation; `dropped` means checked and rejected.
Topics can only be added inside a promising cell (you can override in the app with a reason).

Score lifecycle: `unreviewed` (Claude's, counts) → `reviewed` (accepted or set by you). A Claude proposal made while
your reviewed score exists is stored as `suggested` and does not count until you accept it. Older values become `superseded`.

## Criteria and weights

Weights are a **proposal** (not approved). The original six-criterion set is kept as an archived weight set.

| Key | Criterion | Proposed weight | Scored by | Minimum |
|---|---|---|---|---|
| novelty | Novelty | 20 | Claude or you | – |
| publishability | Publishability (indexed journal) | 15 | Claude or you | 2 |
| supervisor_fit | Supervisor fit (*name*) | 15 | Claude or you | – |
| phd_fit | PhD-lab fit (US / Europe) | 10 | Claude or you | – |
| edge | Uses your AI / GIS edge | 15 | Claude or you | – |
| interest | Your interest | 15 | **you only** | 2 |
| vet_appeal | Vet-department appeal | 10 | Claude or you | – |

Every criterion has a 0–5 rubric (stored in the database, editable in Settings). Every score cites the rubric step it matches.

## Ranking method

1. **Evidence.** Papers link to topics and cells with a role. Quality weights: systematic review 2, review 1, primary study 1, preprint 0.5, grey literature 0.3; × 0.6 if older than 5 years.
2. **Gap metrics.** Three OpenAlex queries per topic (core, core + home country, core + the student's methods) give total, home-country and home-region counts, 5-year growth against the previous 5, recent reviews and preprints. They form a saturation index and a **novelty signal**. The signal does not set novelty; if judged novelty and the signal differ by 2 or more, the topic is flagged until the difference is explained. A search that finds nothing gives no signal and never counts as a disconfirmation search: a misspelled query is not a gap. The same counts serve the disease map.
3. **Gate.** Pass / fail / unknown per check, each with a justification. Unknown is not a pass. Budget is computed from the cost breakdown: high estimate ≤ budget → pass; low estimate > budget → fail; otherwise unknown. With no budget set, or no limit, cost is not checked: the check is left out of the gate and shown as not checked. Failed topics are kept, never ranked.
4. **Eligibility.** Ranked only if every gate check passes, every active criterion is scored, and minimum scores are met.
5. **Score.** Weighted sum out of 100: Σ wᵢ · sᵢ / 5 with weights normalised to 100.
6. **Confidence.** Per score from weighted evidence, your review, a logged disconfirmation search (for novelty) and signal disagreement → High / Medium / Low. Topic confidence is weight-averaged.
7. **Robustness.** 10,000 seeded simulation runs vary each weight by ±30% (renormalised) and each score by its confidence (High ±0.5, Medium ±1, Low ±1.5, clipped to 0–5). Output: expected score, chance of top 3, chance of #1, 90% rank range, plus one-at-a-time tipping points. With three ranked topics or fewer all are always in the top 3, so the order, the chance shown and the tipping points use first place instead (`params.top_k` = 1); one topic alone gets no chance.
8. **Your judgement.** Finalists (top 6–8 by chance of top 3, scores reviewed) are compared in pairs on a 5-point scale. AHP priorities by geometric mean with a consistency ratio (from three topics up: one pair cannot contradict itself). Combined score = 0.6 × model + 0.4 × you (editable). Disagreements are shown.
9. **Picking the 3.** Risk index from cost against budget, sample access, dependence on outside labs or data, and timeline. Best combined score in the safe, balanced and ambitious slots, with no shared pathogen or cell, shown highest combined score first. Exactly three finalists are no choice: they are shown as first, second and third.
10. **Report.** For each of the three: where it stands, its strongest points, risks, cost and samples, key papers, tipping points, questions for the supervisor. Printable to PDF.

Optional: Settings can derive weights from pairwise comparisons of the criteria (same AHP code).

### Ranking tests (must pass)

- A gate failure never ranks, even with perfect scores; an unknown gate check never reaches the final 3.
- A missing score is never treated as 0.
- Raising any score never lowers a topic's rank (monotonicity); a dominating topic ranks higher.
- Scaling all weights, or reordering topics, changes nothing; the same seed gives the same result.
- Hand-calculated reference cases, and a published AHP example with known priorities.
- Near-duplicate topics are never picked together.

## MCP tools (stage 2, built)

`thesis_studio/mcp_server.py`, launched by `thesis_studio_mcp.py`, official `mcp` SDK 2.3 over stdio, registered
in the Claude desktop app's `claude_desktop_config.json` by `register_mcp.py`.

`get_status`, `get_settings`, `get_history` · `get_framework`, `get_cell`, `update_framework_cell` · `add_papers`,
`find_papers`, `get_paper`, `add_research_gap`, `link_evidence` · `log_search` · `add_topic`, `update_topic`,
`set_cost_breakdown`, `get_topic`, `list_topics` · `set_gate_result`, `propose_scores`, `get_rankings` (plain score
until stage 3) · `add_decision`, `list_open_questions`, `add_open_question`, `resolve_open_question`.

Stage 3 added `refresh_gap_metrics`, `run_sensitivity` and `get_final_three` (27 tools); `get_rankings` is now the robust ranking.

Not exposed to Claude: weights, gate rules, budget, rubrics, deleting, reviewing scores, your pairwise comparisons,
setting a topic shortlisted, finalist or chosen. The server's instructions carry the research method above.

## Build stages

1. Data layer and hub import (done)
1b. Desktop app: Electron + React pages for everything stage 1 holds (done, moved forward at your request)
2. MCP server connected to Claude (done; registered 2026-11-27)
3. Ranking engine with tests, and the Ranking page it feeds (done)
4. Remaining pages and polish (done, version 0.4.0): Zotero-compatible import/export, editable cost bands and ranking settings, compare and shortlist, edit and archive, PDF attach, quick search, ranking cache
5. Docs and packaging (README, setup.bat and the shortcut exist; an installer is optional)

Future module: thesis writing. Papers carry citation keys, the chosen topic becomes the thesis project, and `notes` attach to anything.

## Stage 3 notes (as built, 2026-11-27)

- **Gap metrics** use OpenAlex's `title_and_abstract.search` filter, about 7x narrower than full-text
  search in testing; six requests per refresh. Saturation uses fixed log-scale references (home country 50,
  global 2000, methods 200, preprints 5, growth 3x), so the signal is stable while there are few topics.
- **Confidence:** your own reviewed score with no papers counts as medium (your judgement), not low.
- **Risk index:** cost against budget 0.30, sample access 0.25, outside dependency 0.20, length (out of
  12 months) 0.15, route 0.10 (data 0.2, field 0.5, mixed 0.6, lab 0.8).
- **Upside** (for the ambitious slot): share of the best possible score on novelty, publishability and
  PhD-lab fit.
- **Combined score** for finalists: 0.6 x expected score / 100 + 0.4 x (your AHP priority / your top
  priority). Without complete comparisons the model counts alone, and the page says so.
- **Determinism:** each topic's simulated errors come from its own seeded stream (seed + topic code), so
  adding, removing or reordering other topics never changes a topic's own draws.

## Research design (version 0.6.0, 2026-11-28)

Added after comparing the app with how an experienced research group judges a topic. Rules live in
pure, tested modules under `thesis_studio/research/`; migration 0002 adds `topic_framing`,
`paper_extractions`, `paper_appraisals`, `field_scans` and per-sample cost items.

- **Framing and design fit** (`research/design.py`): 13 question types, 16 designs, 20 measures. A fit
  table says which designs answer which question (good or caution, with the reason); measure-design
  conflicts (case-control cannot give prevalence or risk ratios; cross-sectional cannot give incidence)
  are errors. Required parts depend on the question type (exposure, comparator, hypothesis) and the
  design (test or case definition; for primary-data designs also unit, sampling and a sample size).
  Verdict: does_not_fit if any error, else incomplete if anything is missing or a typed answer is not words
  (keyboard mash, a placeholder), else not_checked if an answer is in a script the app cannot read, else
  caution if any warning, else fits. The check judges the menu choices, never the wording, and says so.
  Ranking eligibility requires fits, caution or not_checked (setting `research_rules`).
- **Sample size** (`research/samplesize.py`): ten methods. Order of adjustments: base n0, x design effect
  (given, or 1 + (m - 1) ICC), finite population n / (1 + n/N), / (1 - expected losses), round up.
  Reference values in the tests: 385, 246, 278, 365, 59, 57 (exact hypergeometric, matches Cannon and
  Roe), 66, 97, 82/91, 141/153, 63, 692, 500.
- **Cost link:** cost items with `scales_with` = samples or clusters take quantity = n (or clusters) x
  `per_unit`; saving a sample plan updates them in the same transaction and logs the change.
- **Appraisal** (`research/appraisal.py`): tool from the design; suggestion from the share of yes answers
  (>= 70% low, 50-69% moderate, < 50% high; a convention, not a JBI rule) or from domains (any high:
  high; all low: low). Your own judgement overrides with a reason; Claude cannot set it. Confidence
  points are multiplied by the setting `evidence_quality` (low 1, moderate 0.8, high 0.5, unappraised 1).
- **Evidence map** (`research/evidence_map.py`): any two dimensions; multi-valued host, pathogen and
  province split on ';'; all the home country's regions always shown; coverage of unextracted papers reported.
- **Field scan** (`gapmetrics/field.py`): 7-8 OpenAlex requests; institutions kept only if in the home country,
  home authors only if a last-known institution is in the home country (shown with that affiliation).

## Topic lenses (version 0.7.0, 2026-11-28)

Agreed with the first student: a topic needs a promising cell OR a promising lens item; all seven lenses; starter
items marked "to verify". Migration 0003 adds `lenses`, `lens_items`, `topic_lens_items`,
`lens_item_papers`, `sources` and `source_links`; `topics.cell_id` was already optional.

- Starter items (`research/lenses.py`, 69) are seeded once when a database is opened
  (`services.lenses.seed_lenses`, logged as actor system). A test forbids figures in their text.
  Restoring a snapshot deletes each table's rows before inserting, so seeded rows never clash.
- Anchor rule (`services.lenses.anchor_problem`): checked on creation and whenever the cell or lens
  items change; the student can override with a reason, Claude cannot.
- Each item has a framing hint (role, and optionally question type, design, measure, unit). An idea
  takes question type, design, measure and unit from the first item that has one, in the order
  method, cost, data, health system, cause, group; causes give the exposure (and risk factors if no
  other type), groups the population.
- Only the student marks a non-paper source as checked.
- Not changed: the portfolio rule for the final three still separates topics by cell and pathogen
  only; two lens-only topics on the same lens item could both be picked. Revisit if that happens.

## Second round (version 0.9.0, 2026-11-29)

Agreed with the student: the app serves every biology postgraduate (profile plus general wording, full
multi-field). A profile (settings key `profile`) replaces everything that was written in for the first
student: country (ISO code, from `research/countries.py`), currency (display only; amount columns keep
their `*_pkr` names), sub-national regions, supervisor, skills and goal. New databases start on a setup
screen and are built by `services/setup.py` from one of four field packs (`research/packs/`): the pack
gives the topic map (columns = `tiers`, rows = `body_systems`, cell code = row code + column letter), the
lens wording and starter items. The field is fixed once set up. Impact replaces vet-department appeal
with the same weight (`services/upgrades.py` upgrades old databases and keeps vet-appeal scores, switched
off). Migration 0004: research gap types (Miles 2017), opportunities (secured funding linked to a topic
raises its budget ceiling; only the student marks funding secured) and a per-topic outputs plan (shown in
the final-three report). Designs now include lab experiments, field experiments, computational analysis
and method development. The MCP instructions are built from the profile at start-up (47 tools).

## Human disease map (migration 0005, 2026-12-04)

The epidemiology field's disease map was reworded for human public health. Migration 0005 adds the body system BBV
"Blood-borne and systemic" after GI (cells BBV-S/I/L, to verify), renames VECT to "Vector-borne" and rewrites
the examples of the 21 existing cells. It changes only examples, the VECT name and the order; statuses,
notes, summaries, timestamps, topics and links are untouched, no cell is set promising, and the old map is
written to the change log first. It runs only on a database with the epidemiology map and is idempotent.
The health field pack carries the same map, so new databases and field switches match.

## Human public health lens items (2026-12-04)

54 human public health starter items (TB, typhoid, foodborne and blood-borne infection, AMR in people,
healthcare-associated infection) were added to the epidemiology field pack (`research/packs/health_human.py`),
after the existing livestock-leaning items, which stay. `services/upgrades.py` adds them once to older
epidemiology databases (skipping any name already in the lens, archived included), as "to verify", with one
change-log entry. Packs may now have up to 24 starter items per lens.

The real-launch MCP test now uses the original hub fixture and a temporary backups folder: it used to import
the live hub file and could write its throwaway database into the real backups folder as the day's
automatic backup.

## Literature from several sources (migration 0006, 2026-12-04)

`thesis_studio/literature` holds the network side (one HTTP
layer with timeout, retry, per-host pacing and a disk cache; one client per source) and pure merge/compare
functions; `services/literature.py` writes the results (staged papers, automatic search-log rows, novelty
checks). Europe PMC, PubMed, Crossref and OpenAlex are queried; medRxiv/bioRxiv (no keyword search) and
Consensus, Elicit and Wiley (chat-only, no public API) are not, and the tools say so with the date each was
last searched by hand. A disputed novelty signal is not used by the ranking. The pages no longer label who
made a change; the change log still records it.

## Provisional ranking (2026-12-04)

Topic selection is when most checks are still unknown, so the ranking now has an interim view. A topic held
back only by open items (gate checks undecided, question not framed or incomplete, criteria unscored) is
listed under `provisional` with its score over the scored criteria, renormalised, and the range the full
score could reach (unscored criteria at 0, then at 5). A real failure (a gate check failed, a design that
cannot answer the question, a score below its minimum) still excludes the topic. The strict ranking,
finalists and final three are unchanged. Over a provisional budget the computed budget check is unknown,
not fail; over a firm budget it still fails. No schema change.
