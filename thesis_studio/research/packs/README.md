# Field packs

A field pack makes Prevalens fit one area of biology. It has three parts:

1. **A topic map**: a grid the student checks cell by cell before building topics, like the health pack's
   severity x body system. Rows and columns are chosen so that every cell is a meaningful research area
   in that field.
2. **Lens wording**: the seven topic lenses keep their keys and roles, but each pack words them for its
   field (a microbiologist's "health system" lens is about laboratories, biosafety and industry practice).
3. **Starter lens items**: 6 to 24 per lens, all starting as "to verify".

`health.py` is the reference pack (generated from the original content). Copy its structure exactly.

`general.py` ("Another subject") is different: it has no map, no lens wording and no starter items. Its one flag,
`"plain": True`, hides every part that is made for health and biology (map, lenses, method check, sample size,
evidence map, novelty signal). It carries neutral wording for the criteria, the feasibility checks and the plan
instead. Code reads the flag through the profile (`plain`), never by the pack's key.

## The format

```python
"""Field pack: <name>."""

PACK = {
    "key": "microbiology",                      # one of: health, microbiology, biotech, ecology
    "label": "Microbiology and molecular biology",
    "covers": "Microbiology, molecular biology, genetics, immunology and antimicrobial resistance",
    "intro": "One or two sentences: who this pack is for and what kinds of topics it leads to.",
    "map": {
        "name": "Topic map",                              # optional: what the page is called (default "Topic map")
        "title": "Organism group x application",          # short, 'rows x columns' style
        "intro": "Two or three sentences explaining the grid and how to check a cell.",
        "rows_label": "Organism group", "columns_label": "Application area",
        "columns": [  # 3 to 6
            {"key": "clinical", "code": "C", "label": "Clinical",
             "definition": "One line: what belongs in this column.",
             "cost_note": "One line: typical cost and feasibility for a student (no figures)."},
        ],
        "rows": [  # 4 to 10
            {"code": "BAC", "name": "Bacteria"},
        ],
        "cells": {  # every row x column, key "ROWCODE-COLCODE"
            "BAC-C": "Short examples of organisms, problems or topic areas in this cell",
        },
    },
    "lenses": {  # all seven keys, words for this field
        "causes": {"label": "...", "question": "...?", "description": "..."},
        "groups": {...}, "health_system": {...}, "data": {...},
        "methods": {...}, "cost": {...}, "priorities": {...},
    },
    "lens_items": {  # all seven keys, 6 to 24 items each
        "causes": [
            {"name": "...", "description": "...", "why_it_matters": "...", "examples": "...",
             "framing_hint": {"role": "exposure", "question_type": "...", "design": "...", "measure": "...", "unit": "..."}},
        ],
    },
}
```

### Lens keys, their roles, and what each means in any field

| key | role (fixed) | meaning in general |
|---|---|---|
| causes | exposure | drivers, exposures, factors or processes that cause the problem or change the outcome |
| groups | population | organisms, populations, hosts, people or systems most affected or most studied |
| health_system | setting | services, practice and institutions: labs, clinics, industry, regulation, conservation agencies |
| data | data | existing data and resources: collections, databases, records, archives, remote sensing |
| methods | method | methods and technologies that could add something new |
| cost | economic | cost, value and economics |
| priorities | context | priority lists, policies, strategies, funders' calls |

### framing_hint

`role` is required and must match the table. Optional keys must use the design vocabulary in
`thesis_studio/research/design.py`:

- question_type: prevalence, incidence, distribution, kap, characterisation, risk_factors, causal_effect,
  intervention, diagnostic, prediction, spatial, economic, method_development, review
- design: cross_sectional, case_control, cohort_prospective, cohort_retrospective, ecological, case_series,
  rct, quasi_experimental, diagnostic_accuracy, records_analysis, spatial_analysis, modelling,
  economic_evaluation, systematic_review, qualitative, lab_characterisation, lab_experiment,
  field_experiment, computational_analysis
- measure: prevalence, incidence_rate, cumulative_incidence, odds_ratio, prevalence_ratio, risk_ratio,
  hazard_ratio, mean_difference, sensitivity_specificity, agreement, discrimination_calibration,
  spatial_cluster, spatial_autocorrelation, risk_surface, proportion_resistant, counts_description,
  knowledge_score, cost, icer, pooled_estimate, performance
- unit: animal, herd_farm, market_shop, household, person, sample_isolate, area, record

Give method items a question_type and design; give cost items question_type economic where it fits;
leave hints out when nothing fits.

## Rules for the text

- Plain English for a first-time researcher. Each description is one or two sentences.
- **No figures** in name, description or why_it_matters (no numbers of two or more digits, no %). The
  only exception is the year 2030 when naming a global target.
- **No claims that need a source**: no prevalence, no dates of plans, no statements about what a specific
  national policy says. Write country-neutral text ("in your country", "national action plans").
- No em dashes or en dashes; use commas, colons or full stops.
- Items are prompts for where to look, not facts. Say what the item is and why a thesis there could matter.
- Starter items in one lens must have different names.

## Checking a pack

```
.venv\Scripts\python.exe -c "from thesis_studio.research import packs; print(packs.validate(packs.load('microbiology')))"
```

An empty list means the pack is valid. The test suite also checks every pack.
