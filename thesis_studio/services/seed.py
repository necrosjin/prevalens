"""Fixed starting content shared by every new database: codes, the impact criterion, default weights,
gate-check keys and settings defaults. Criteria and gate checks are worded for each student by
services/setup.py (criteria_for, gates_for) from their profile; nothing here names a person or place."""
from __future__ import annotations

# Body-system codes used in cell codes such as GI-I (gastrointestinal, intermediate).
SYSTEM_CODES = {
    "respiratory": "RESP",
    "gastrointestinal and foodborne": "GI",
    "blood and vector-borne": "VECT",
    "vector-borne": "VECT",                       # renamed by migration 0005
    "blood-borne and systemic": "BBV",            # added by migration 0005
    "neurological": "NEURO",
    "reproductive": "REPRO",
    "skin": "SKIN",
    "amr (cross-cutting)": "AMR",
}

# Hub criterion labels → keys (same keys as build_hub.py).
HUB_CRITERION_KEYS = {
    "Novelty": "novelty",
    "Publishability (indexed journal)": "publishability",
    "PhD-lab fit (US / Europe)": "phd_fit",
    "Uses your AI / GIS edge": "edge",
    "Your interest": "interest",
    "Vet-department appeal": "impact",      # replaced by impact in the second round (same weight)
}

IMPACT = {
    "key": "impact", "label": "Impact", "kind": "judged", "scored_by": "anyone", "floor": None,
    "description": "Who would use the result, and how much it would change what they do: farmers, clinicians, "
                   "industry, regulators, conservation bodies or other researchers.",
    "rubric": {
        "0": "No clear use beyond the thesis itself.",
        "1": "Adds a little to what is known, with no clear user.",
        "3": "Answers a question a named group needs answered, such as clinicians, farmers, industry, a regulator "
             "or a conservation body.",
        "5": "Serves a stated national or global priority, with a clear route into policy, practice or a product.",
    },
}


# The criterion impact replaced (second round). Kept so older databases can be read.
VET_APPEAL = {
    "key": "vet_appeal", "label": "Vet-department appeal", "kind": "judged",
    "scored_by": "anyone", "floor": None,
    "description": "How much a veterinary department would see the topic as its own.",
    "rubric": {
        "0": "No animal-health angle.",
        "1": "Mainly a human-health topic with a small animal angle.",
        "3": "A clear animal-health or zoonotic angle.",
        "5": "A core veterinary public health or zoonosis topic.",
    },
}

# Default weights: a proposal until the student approves (or changes) them in Settings.
PROPOSED_WEIGHTS = {
    "novelty": 20, "publishability": 15, "supervisor_fit": 15, "phd_fit": 10,
    "edge": 15, "interest": 15, "impact": 10,
}

GATE_CHECKS = [   # keys, modes and neutral wording; setup.gates_for words them for the student's profile
    {"key": "budget", "mode": "computed", "label": "Total cost fits the budget",
     "description": "Computed from the cost estimate: the high estimate must be within the budget."},
    {"key": "samples", "mode": "judged", "label": "Samples or data can actually be obtained in your country",
     "description": None},
    {"key": "tests", "mode": "judged",
     "label": "Tests and analyses can be run at your university or an affordable nearby lab or service",
     "description": None},
    {"key": "ethics", "mode": "judged", "label": "Ethics or biosafety approval is realistic within the timeline",
     "description": None},
    {"key": "timeline", "mode": "judged", "label": "One student can finish it in the thesis period",
     "description": None},
]


# Keywords that map the hub's gate sentences to check keys.
GATE_KEYWORDS = [("budget", "budget"), ("sample", "samples"), ("bsl", "tests"), ("test", "tests"),
                 ("ethic", "ethics"), ("finish", "timeline"), ("period", "timeline")]

# Starting settings for every new database. Nothing here is about one person: the budget, cost bands and
# OpenAlex contact email are set by the student at setup (or in Settings), never shipped with a value.
DEFAULT_SETTINGS = {
    "budget": {"applies": True, "amount_pkr": None, "provisional": True,
               "note": "Set your thesis budget in Settings once your department confirms it."},
    "cost_bands": [{"band": "Any cost", "min_pkr": 0, "max_pkr": None}],
    "evidence_weights": {"systematic_review": 2.0, "review": 1.0, "primary": 1.0, "preprint": 0.5, "grey": 0.3},
    "evidence_recency": {"years": 5, "old_factor": 0.6},
    "evidence_quality": {"low": 1.0, "moderate": 0.8, "high": 0.5, "unappraised": 1.0},
    "research_rules": {"require_framing": True},
    "confidence": {"high_min_points": 4.0, "medium_min_points": 2.0},
    "simulation": {"runs": 10_000, "weight_jitter": 0.30, "seed": 20261127,
                   "score_spread": {"high": 0.5, "medium": 1.0, "low": 1.5}},
    "novelty_signal": {"flag_gap": 2.0},
    "judgement": {"model_share": 0.6, "finalists_min": 6, "finalists_max": 8},
    "selection": {"mode": "portfolio"},
    "topic_rules": {"require_promising_cell": True},
    # OpenAlex works without an email; one only gets you its faster "polite pool". Never shipped with a value.
    "openalex": {"enabled": True, "email": None},
}
