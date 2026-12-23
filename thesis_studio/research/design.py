"""Framing a research question and checking that the study design can answer it.

The rules are standard epidemiology (as in Thrusfield, *Veterinary Epidemiology*; Rothman, *Modern
Epidemiology*; Dohoo, Martin & Stryhn, *Veterinary Epidemiologic Research*). Each issue carries a
plain-language reason and what to do, because the point is to learn the rule, not just obey it.

check() returns a verdict:
  incomplete    something essential is not filled in yet (the topic cannot be ranked)
  does_not_fit  the design cannot answer the question as asked (cannot be ranked)
  not_checked   an answer the app cannot read (another script), so there is no verdict; it can be ranked
  caution       answerable, with weaknesses to handle and state in the synopsis
  fits          no problems found
Only the menu choices are judged. Of the typed answers it checks that they are there and are words
(readable()), never that they make sense, and the verdict's text says so.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from .samplesize import METHODS as _SAMPLE_METHODS

SAMPLE_METHOD_LABELS = {k: v["label"].lower() for k, v in _SAMPLE_METHODS.items()}

# ------------------------------------------------------------------ vocabulary
QUESTION_TYPES: dict[str, dict] = {
    "prevalence": {"label": "Prevalence: how common is it now?", "group": "Descriptive",
                   "example": "What proportion of dairy cattle in one district are seropositive for Brucella?"},
    "incidence": {"label": "Incidence: how many new cases over time?", "group": "Descriptive",
                  "example": "How many new CCHF cases occur per 1,000 livestock handlers per year?"},
    "distribution": {"label": "Distribution: where, when and in whom?", "group": "Descriptive",
                     "example": "How are rabies cases distributed across a province's districts and seasons?"},
    "kap": {"label": "Knowledge, attitudes and practices (KAP)", "group": "Descriptive",
            "example": "What do dairy farmers know about brucellosis transmission?"},
    "characterisation": {"label": "Characterisation: what types, strains or resistance?", "group": "Descriptive",
                         "example": "Which ESBL genes are carried by E. coli from raw milk?"},
    "risk_factors": {"label": "Risk factors: what is associated with it?", "group": "Analytic",
                     "example": "Is herd size associated with Brucella seropositivity?"},
    "causal_effect": {"label": "Causal effect: does X cause Y?", "group": "Analytic",
                      "example": "Does open-market sale of poultry increase Salmonella contamination?"},
    "intervention": {"label": "Intervention: does a programme or treatment work?", "group": "Analytic",
                     "example": "Does a farmer training session reduce antibiotic misuse?"},
    "diagnostic": {"label": "Diagnostic accuracy: how good is a test?", "group": "Methods",
                   "example": "How sensitive is the Rose Bengal test against ELISA in buffaloes?"},
    "prediction": {"label": "Prediction: who or where is at risk next?", "group": "Methods",
                   "example": "Can climate and livestock density predict CCHF cases by district?"},
    "spatial": {"label": "Spatial: clusters, hotspots, risk maps", "group": "Methods",
                "example": "Are there spatial clusters of lumpy skin disease outbreaks in Sindh?"},
    "economic": {"label": "Economic: costs or cost-effectiveness", "group": "Methods",
                 "example": "What does a brucellosis outbreak cost a smallholder dairy farm?"},
    "method_development": {"label": "Method development: build or improve a method, assay, strain or process", "group": "Methods",
                           "example": "Can a loop-mediated isothermal assay detect Brucella in milk as well as PCR, at lower cost?"},
    "review": {"label": "Systematic review or meta-analysis", "group": "Evidence synthesis",
               "example": "What is the pooled prevalence of bovine brucellosis in your country?"},
}

DESIGNS: dict[str, dict] = {
    "cross_sectional": {"label": "Cross-sectional survey", "primary_data": True,
                        "what": "Samples a population once and measures disease and exposures at the same time."},
    "case_control": {"label": "Case-control", "primary_data": True,
                     "what": "Starts from cases and non-cases, then looks back at exposures."},
    "cohort_prospective": {"label": "Cohort, prospective", "primary_data": True,
                           "what": "Follows exposed and unexposed groups forward in time to count new cases."},
    "cohort_retrospective": {"label": "Cohort, retrospective (historical records)", "primary_data": False,
                             "what": "Reconstructs a cohort from past records."},
    "ecological": {"label": "Ecological (area-level)", "primary_data": False,
                   "what": "Compares groups or areas, not individuals."},
    "case_series": {"label": "Case series or outbreak report", "primary_data": True,
                    "what": "Describes cases only, with no comparison group or denominator."},
    "rct": {"label": "Randomised controlled trial", "primary_data": True,
            "what": "Randomly allocates the intervention, so groups are comparable."},
    "quasi_experimental": {"label": "Quasi-experimental (controlled before-after, interrupted time series)",
                           "primary_data": True, "what": "Compares before and after, with a control, without randomisation."},
    "diagnostic_accuracy": {"label": "Diagnostic accuracy study", "primary_data": True,
                            "what": "Runs the test and a reference standard on the same subjects."},
    "records_analysis": {"label": "Analysis of existing records or surveillance data", "primary_data": False,
                         "what": "Uses data already collected (hospital, laboratory, livestock department)."},
    "spatial_analysis": {"label": "Spatial analysis (GIS)", "primary_data": False,
                         "what": "Analyses where cases occur: clusters, autocorrelation, risk surfaces."},
    "modelling": {"label": "Mathematical or simulation model", "primary_data": False,
                  "what": "Represents transmission or risk with equations or simulation."},
    "economic_evaluation": {"label": "Economic evaluation", "primary_data": False,
                            "what": "Counts costs, and outcomes, of disease or interventions."},
    "systematic_review": {"label": "Systematic review / meta-analysis", "primary_data": False,
                          "what": "Finds and combines all studies on a question, by a protocol."},
    "qualitative": {"label": "Qualitative (interviews, focus groups)", "primary_data": True,
                    "what": "Explores reasons and experiences in people's own words."},
    "lab_experiment": {"label": "Controlled laboratory experiment (in vitro or in vivo)", "primary_data": True,
                       "what": "Changes one factor under controlled conditions, with replicates and controls, and measures the effect."},
    "field_experiment": {"label": "Field experiment (plots, ponds, farms, with treatments and controls)", "primary_data": True,
                         "what": "Applies treatments to units in the field, ideally randomised and replicated, and compares them."},
    "computational_analysis": {"label": "Computational analysis (bioinformatics, genomics, modelling of existing data)",
                               "primary_data": False,
                               "what": "Analyses existing sequences, structures or datasets with computational methods."},
    "lab_characterisation": {"label": "Laboratory characterisation (typing, sequencing, susceptibility)",
                             "primary_data": True, "what": "Characterises isolates or samples in the laboratory."},
}

MEASURES: dict[str, str] = {
    "prevalence": "Prevalence (proportion with the condition at a time)",
    "incidence_rate": "Incidence rate (new cases per animal- or person-time)",
    "cumulative_incidence": "Cumulative incidence / risk (new cases over a period)",
    "odds_ratio": "Odds ratio (OR)",
    "prevalence_ratio": "Prevalence ratio (PR)",
    "risk_ratio": "Risk ratio / relative risk (RR)",
    "hazard_ratio": "Hazard ratio (HR)",
    "mean_difference": "Difference in means",
    "sensitivity_specificity": "Sensitivity and specificity",
    "agreement": "Agreement between tests (kappa)",
    "discrimination_calibration": "Discrimination and calibration (AUC, calibration plot)",
    "spatial_cluster": "Spatial or space-time clusters (relative risk in the cluster)",
    "spatial_autocorrelation": "Spatial autocorrelation (Moran's I)",
    "risk_surface": "Predicted risk surface / risk map",
    "proportion_resistant": "Proportion resistant or carrying a gene",
    "counts_description": "Counts and description (no ratio)",
    "knowledge_score": "Knowledge or practice score / proportion",
    "cost": "Cost (per case, per farm, per year)",
    "icer": "Incremental cost-effectiveness ratio (ICER)",
    "pooled_estimate": "Pooled estimate (meta-analysis)",
    "performance": "Method performance (yield, efficiency, limit of detection, accuracy, time or cost)",
}

SAMPLING: dict[str, str] = {
    "simple_random": "Simple random sampling",
    "systematic": "Systematic sampling (every k-th unit)",
    "stratified": "Stratified random sampling",
    "cluster_multistage": "Cluster or multistage sampling (e.g. farms, then animals)",
    "convenience": "Convenience sampling (whatever is available)",
    "purposive": "Purposive sampling (chosen on purpose)",
    "consecutive": "Consecutive cases (all presenting in a period)",
    "census": "Census (all units or all records)",
}

UNITS: dict[str, str] = {
    "animal": "Animal", "herd_farm": "Herd or farm", "market_shop": "Market or shop", "household": "Household",
    "person": "Person", "sample_isolate": "Sample or isolate", "area": "District or area", "record": "Record",
}

UNITS_PLURAL: dict[str, str] = {
    "animal": "animals", "herd_farm": "farms", "market_shop": "markets or shops", "household": "households",
    "person": "people", "sample_isolate": "samples", "area": "areas", "record": "records",
}

# Which measures answer which question type.
MEASURES_FOR: dict[str, set[str]] = {
    "prevalence": {"prevalence", "proportion_resistant"},
    "incidence": {"incidence_rate", "cumulative_incidence"},
    "distribution": {"prevalence", "incidence_rate", "cumulative_incidence", "counts_description",
                     "spatial_cluster", "spatial_autocorrelation"},
    "kap": {"knowledge_score", "prevalence"},
    "characterisation": {"proportion_resistant", "counts_description", "prevalence"},
    "risk_factors": {"odds_ratio", "prevalence_ratio", "risk_ratio", "hazard_ratio"},
    "causal_effect": {"risk_ratio", "odds_ratio", "hazard_ratio", "mean_difference", "prevalence_ratio"},
    "intervention": {"risk_ratio", "odds_ratio", "hazard_ratio", "mean_difference"},
    "diagnostic": {"sensitivity_specificity", "agreement", "discrimination_calibration"},
    "prediction": {"discrimination_calibration", "risk_surface"},
    "spatial": {"spatial_cluster", "spatial_autocorrelation", "risk_surface"},
    "economic": {"cost", "icer"},
    "review": {"pooled_estimate"},
    "method_development": {"performance", "mean_difference", "sensitivity_specificity", "agreement"},
}

# Design suitability per question type: good, or caution with the reason. Anything else does not fit.
_GOOD, _CAUTION = "good", "caution"
FIT: dict[str, dict[str, tuple[str, str]]] = {
    "prevalence": {
        "cross_sectional": (_GOOD, ""),
        "records_analysis": (_CAUTION, "Surveillance and hospital records miss cases that never reach a vet or a "
                             "laboratory, so they usually underestimate prevalence. State this and define cases."),
        "cohort_prospective": (_CAUTION, "Use the cohort's baseline (first) survey for prevalence."),
        "lab_characterisation": (_CAUTION, "Gives prevalence among the samples tested; the population behind them "
                                 "must be sampled properly for it to generalise."),
        "systematic_review": (_GOOD, ""),
    },
    "incidence": {
        "cohort_prospective": (_GOOD, ""),
        "cohort_retrospective": (_GOOD, ""),
        "records_analysis": (_CAUTION, "Incidence from surveillance depends on reporting; under-reporting lowers it "
                             "and changes in reporting can look like trends."),
        "ecological": (_CAUTION, "Area-level rates describe areas, not individuals."),
        "systematic_review": (_GOOD, ""),
    },
    "distribution": {
        "cross_sectional": (_GOOD, ""), "records_analysis": (_GOOD, ""), "spatial_analysis": (_GOOD, ""),
        "ecological": (_GOOD, ""),
        "case_series": (_CAUTION, "Without a denominator (the population at risk) you can describe cases but not "
                        "compare rates between places or groups."),
    },
    "kap": {
        "cross_sectional": (_GOOD, ""),
        "qualitative": (_CAUTION, "Qualitative work explains why people act as they do, but does not measure how "
                        "common a belief or practice is."),
    },
    "characterisation": {
        "lab_characterisation": (_GOOD, ""), "cross_sectional": (_GOOD, ""),
        "case_series": (_CAUTION, "Isolates from clinical cases only show what causes disease, not what circulates."),
    },
    "risk_factors": {
        "cross_sectional": (_GOOD, ""), "case_control": (_GOOD, ""), "cohort_prospective": (_GOOD, ""),
        "cohort_retrospective": (_GOOD, ""),
        "records_analysis": (_CAUTION, "Records rarely hold all the risk factors you need; check what is recorded."),
        "ecological": (_CAUTION, "Area-level associations may not hold for individuals (ecological fallacy)."),
    },
    "causal_effect": {
        "cohort_prospective": (_GOOD, ""), "rct": (_GOOD, ""), "quasi_experimental": (_GOOD, ""),
        "case_control": (_CAUTION, "Possible, but confounding and recall bias must be handled: draw a causal "
                         "diagram (DAG) and adjust for the confounders it shows."),
        "cohort_retrospective": (_CAUTION, "Confounding must be handled: draw a causal diagram (DAG) and adjust."),
        "cross_sectional": (_CAUTION, "Exposure and disease are measured at the same time, so you cannot tell which "
                            "came first (temporality). Present results as associations, not causes."),
        "ecological": (_CAUTION, "Area-level data cannot show cause in individuals (ecological fallacy)."),
    },
    "intervention": {
        "rct": (_GOOD, ""), "quasi_experimental": (_GOOD, ""),
        "cohort_prospective": (_CAUTION, "Who receives the intervention is not random, so groups may differ "
                               "(confounding by indication)."),
        "cohort_retrospective": (_CAUTION, "Who received the intervention was not random (confounding by indication)."),
        "records_analysis": (_CAUTION, "A before-after comparison in records needs a control series or an interrupted "
                             "time-series analysis; otherwise trends are mistaken for effects."),
    },
    "diagnostic": {
        "diagnostic_accuracy": (_GOOD, ""),
        "case_control": (_CAUTION, "Testing known cases against healthy controls overstates accuracy (spectrum "
                         "bias); prefer a consecutive or random series of the animals the test is meant for."),
    },
    "prediction": {
        "cohort_prospective": (_GOOD, ""), "cohort_retrospective": (_GOOD, ""), "records_analysis": (_GOOD, ""),
        "modelling": (_GOOD, ""), "spatial_analysis": (_GOOD, ""),
        "cross_sectional": (_CAUTION, "Predicts current status only (diagnosis), not future risk."),
        "case_control": (_CAUTION, "Predicted risks must be recalibrated to the real prevalence."),
    },
    "spatial": {
        "spatial_analysis": (_GOOD, ""), "records_analysis": (_GOOD, ""), "cross_sectional": (_GOOD, ""),
        "ecological": (_GOOD, ""),
        "case_series": (_CAUTION, "Cases only: use case-only methods (space-time permutation scan) or add controls; "
                        "plain clustering of cases mostly maps where animals are."),
    },
    "economic": {
        "economic_evaluation": (_GOOD, ""), "modelling": (_GOOD, ""),
        "cross_sectional": (_CAUTION, "A cost survey measures costs; cost-effectiveness also needs outcomes."),
        "records_analysis": (_CAUTION, "Records give costs that were recorded, which may not be all costs."),
    },
    "review": {"systematic_review": (_GOOD, "")},
    "method_development": {
        "lab_experiment": (_GOOD, ""), "computational_analysis": (_GOOD, ""),
        "diagnostic_accuracy": (_CAUTION, "Fits when the new method is a test: compare it with the reference method on the "
                                "same samples."),
        "field_experiment": (_CAUTION, "Field trials of a method need replication across sites and seasons."),
    },
}
# Lab, field and computational biology designs for the other question types.
FIT["causal_effect"].update({
    "lab_experiment": (_GOOD, ""), "field_experiment": (_GOOD, ""),
    "computational_analysis": (_CAUTION, "Existing data show association; a causal claim needs an experiment or a design "
                                         "that handles confounding."),
})
FIT["intervention"].update({
    "lab_experiment": (_CAUTION, "Shows whether a treatment works under controlled conditions (efficacy), not yet in "
                                 "real use (effectiveness)."),
    "field_experiment": (_GOOD, ""),
})
FIT["characterisation"].update({
    "computational_analysis": (_GOOD, ""), "lab_experiment": (_CAUTION, "Characterisation usually needs no treatment "
                                                                         "groups; a laboratory characterisation design is simpler."),
})
FIT["prediction"].update({"computational_analysis": (_GOOD, "")})
FIT["distribution"].update({"computational_analysis": (_CAUTION, "Only as good as the existing data's coverage.")})
FIT["risk_factors"].update({"field_experiment": (_CAUTION, "Risk factors are usually observed, not assigned; an "
                                                           "experiment answers a causal question instead.")})

# Measures a design cannot produce, whatever the question.
MEASURE_DESIGN_CONFLICTS: dict[tuple[str, str], str] = {
    ("case_control", "prevalence"): "A case-control study chooses animals because they are cases, so the "
                                    "proportion of cases in it is set by you, not by nature: it cannot estimate prevalence.",
    ("case_control", "risk_ratio"): "Case-control studies estimate odds ratios, not risk ratios.",
    ("case_control", "incidence_rate"): "Case-control studies do not follow animals over time, so they cannot measure incidence.",
    ("case_control", "cumulative_incidence"): "Case-control studies cannot measure incidence.",
    ("cross_sectional", "incidence_rate"): "A cross-sectional survey measures prevalence at one time; incidence "
                                           "needs follow-up over time.",
    ("cross_sectional", "cumulative_incidence"): "A cross-sectional survey cannot measure new cases over time.",
    ("cross_sectional", "risk_ratio"): "A cross-sectional survey gives prevalence ratios or prevalence odds "
                                       "ratios, not risk ratios.",
    ("cross_sectional", "hazard_ratio"): "Hazard ratios need time-to-event data from follow-up.",
    ("case_series", "prevalence"): "A case series has no denominator, so it cannot give prevalence.",
}

REPORTING_GUIDELINE: dict[str, str] = {
    "cross_sectional": "STROBE (STROBE-Vet for animal studies)", "case_control": "STROBE (STROBE-Vet for animal studies)",
    "cohort_prospective": "STROBE (STROBE-Vet for animal studies)", "cohort_retrospective": "STROBE / RECORD",
    "ecological": "STROBE / RECORD", "case_series": "CARE (case reports) or STROBE items",
    "rct": "CONSORT (REFLECT for livestock trials)", "quasi_experimental": "TREND",
    "diagnostic_accuracy": "STARD", "records_analysis": "RECORD (routinely collected data)",
    "spatial_analysis": "STROBE / RECORD, with GIS methods reported in full", "modelling": "TRIPOD (prediction) or the modelling checklist your journal asks for",
    "economic_evaluation": "CHEERS", "systematic_review": "PRISMA 2020", "qualitative": "COREQ or SRQR",
    "lab_characterisation": "STROBE items for sampling, plus the journal's laboratory reporting standards",
    "lab_experiment": "ARRIVE 2.0 for animal experiments, MIQE for qPCR; always report replicates, controls and statistics",
    "field_experiment": "Report the design (randomisation, blocking, replication) as ecology and agronomy journals require",
    "computational_analysis": "Share code and data (FAIR principles); MIxS or MINSEQE for sequence data",
}

NEEDS_EXPOSURE = {"risk_factors": "the exposures or risk factors", "causal_effect": "the exposure",
                  "intervention": "the intervention", "diagnostic": "the test being evaluated (index test)",
                  "prediction": "the predictors"}
NEEDS_COMPARATOR = {"causal_effect": "the comparison group (unexposed)", "intervention": "the control (no or usual intervention)",
                    "diagnostic": "the reference standard (best available test)"}
NEEDS_HYPOTHESIS = {"risk_factors", "causal_effect", "intervention"}
REPRESENTATIVE_TYPES = {"prevalence", "incidence", "distribution", "kap"}
SAMPLE_SIZE_DESIGNS = {k for k, v in DESIGNS.items() if v["primary_data"]} - {"qualitative", "case_series"}

# Which sample-size methods suit which question types (see samplesize.py).
SAMPLE_METHODS_FOR: dict[str, list[str]] = {          # the usual method first
    "prevalence": ["proportion", "proportion_imperfect_test", "detect_presence"],
    "distribution": ["proportion", "proportion_imperfect_test"],
    "kap": ["proportion", "mean"],
    "characterisation": ["proportion", "proportion_imperfect_test", "detect_presence"],
    "incidence": ["cohort_rr", "proportion"],
    "risk_factors": ["two_proportions", "case_control", "cohort_rr"],
    "causal_effect": ["cohort_rr", "case_control", "two_proportions", "two_means"],
    "intervention": ["two_proportions", "cohort_rr", "two_means"],
    "diagnostic": ["diagnostic_accuracy"],
    "prediction": ["prediction_epv"],
    "method_development": ["two_means", "diagnostic_accuracy", "proportion"],
}


# Help shown next to each field (the app's form and the research chat use the same text).
FIELD_HELP: dict[str, str] = {
    "question_type": "What kind of question is it? This decides which designs, measures and sample-size "
                     "methods can answer it.",
    "population": "Who or what is studied: species, type of animal or person, and where they come from. "
                  "Example: 'dairy buffaloes over 2 years old on smallholder farms'.",
    "setting": "Where the study happens: district, province, farms, markets, abattoirs, hospitals.",
    "time_frame": "When the data are collected or which period records cover. Example: 'Jan to Jun 2027'.",
    "exposure": "For analytic questions: the factor, intervention, test or predictors whose effect or "
                "association you study.",
    "comparator": "What the exposure is compared with: unexposed animals, usual practice, or for a test "
                  "the reference standard.",
    "outcome": "The disease, infection or condition you measure. Example: 'Brucella seropositivity'.",
    "outcome_measurement": "How a case is decided: the test (with its cut-off) or the case definition. "
                           "Example: 'positive on RBPT and confirmed by indirect ELISA'.",
    "measure": "The number the study will produce, such as a prevalence, an odds ratio or a sensitivity. "
               "It must be one this design can estimate.",
    "hypothesis": "For analytic questions: what you expect, stated so the data can contradict it. Example: "
                  "'Herds that buy animals from markets have higher seroprevalence than closed herds'.",
    "secondary": "Other questions the same data will answer (optional).",
    "unit": "What one observation is: an animal, a farm, a sample, a record. It decides how you sample and "
            "how you analyse.",
    "design": "How the study is set up. Not every design can answer every question.",
    "sampling": "How the units are chosen. Random methods let you generalise to the population; convenience "
                "samples do not.",
}

# Designs where the outcome must have a stated test or case definition.
NEEDS_MEASUREMENT = set(DESIGNS) - {"systematic_review", "modelling", "economic_evaluation", "qualitative"}


@dataclass
class Framing:
    question_type: str | None = None
    population: str | None = None
    exposure: str | None = None
    comparator: str | None = None
    outcome: str | None = None
    outcome_measurement: str | None = None
    measure: str | None = None
    hypothesis: str | None = None
    secondary: str | None = None
    setting: str | None = None
    time_frame: str | None = None
    unit: str | None = None
    design: str | None = None
    sampling: str | None = None
    sample_plan: dict = field(default_factory=dict)


def _issue(level: str, message: str, why: str = "", fix: str = "") -> dict:
    return {"level": level, "message": message, "why": why, "fix": fix}


def _has(v: str | None) -> bool:
    return bool((v or "").strip())


TEXT_FIELDS = {"population": "population", "setting": "setting", "time_frame": "time frame", "exposure": "exposure",
               "comparator": "comparator", "outcome": "outcome", "outcome_measurement": "how the outcome is measured",
               "hypothesis": "hypothesis", "secondary": "secondary questions"}
_PLACEHOLDERS = {"abc", "abcd", "blah", "foo", "idk", "ipsum", "lorem", "na", "qwe", "tba", "tbc", "tbd", "test",
                 "todo", "zxc"}
_SMALL_WORDS = {"a", "an", "and", "at", "by", "for", "from", "in", "of", "on", "or", "the", "to", "with"}
_KEY_ROWS = [r for row in ("qwertyuiop", "asdfghjkl", "zxcvbnm") for r in (row, row[::-1])]
_KEY_RUN = re.compile("|".join(sorted((r[i:j] for r in _KEY_ROWS for i in range(len(r)) for j in range(i + 3, len(r) + 1)),
                                      key=len, reverse=True)))


def _is_mash(word: str) -> bool:
    """A lower-case word that is keys, not language. shortcut: it knows keyboard runs, home-row strings and
    repeated letters, not every made-up word; that needs a dictionary per language."""
    return bool(word in _PLACEHOLDERS or re.search(r"^(.)\1{2,}$|(.)\2{3}|[sdfghjkl]{5}", word)
                or (len(word) > 3 and len(_KEY_RUN.sub("", word)) <= len(word) / 5))


def readable(text: str, numbers: bool = False) -> bool | None:
    """Whether a typed answer is words: False for keyboard mash, a placeholder or no letters, None when it is
    mostly in a script this check cannot judge. numbers=True accepts figures alone (a time frame)."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return numbers and any(c.isdigit() for c in text)
    if 2 * sum(unicodedata.name(c, "").startswith("LATIN") for c in letters) < len(letters):
        return None
    plain = "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))
    if re.sub(r"[\W_]", "", plain) in _PLACEHOLDERS:                                          # "n/a", "T.B.D."
        return False
    words = [w for w in re.findall(r"[^\W_]+", plain) if not w.isdigit() and w not in _SMALL_WORDS]
    mash = [w for w in words if _is_mash(w.rstrip("0123456789"))]
    return len("".join(words)) > 1 and 2 * len(mash) <= len(words)          # a real phrase can hold one odd word


def _typed(f: Framing, answer: bool | None) -> list[tuple[str, str]]:
    """(field name, text) of the typed answers whose readable() is ``answer``."""
    return [(label, getattr(f, k).strip()) for k, label in TEXT_FIELDS.items()
            if _has(getattr(f, k)) and readable(getattr(f, k), numbers=k == "time_frame") is answer]


def check(f: Framing) -> dict:
    """The verdict and the issues for one framed question."""
    issues: list[dict] = []
    t, d, m = f.question_type, f.design, f.measure
    plan = f.sample_plan or {}

    # 1. Required parts
    missing = []
    if not t:
        missing.append("question type")
    if not _has(f.population):
        missing.append("population (who or what is studied)")
    if not _has(f.outcome):
        missing.append("outcome (what is measured)")
    if d in NEEDS_MEASUREMENT and not _has(f.outcome_measurement):
        missing.append("how the outcome is measured (test or case definition)")
    if not d:
        missing.append("study design")
    if not m:
        missing.append("measure (what number the study will estimate)")
    if t in NEEDS_EXPOSURE and not _has(f.exposure):
        missing.append(NEEDS_EXPOSURE[t])
    if t in NEEDS_COMPARATOR and not _has(f.comparator):
        missing.append(NEEDS_COMPARATOR[t])
    if t in NEEDS_HYPOTHESIS and not _has(f.hypothesis):
        missing.append("hypothesis")
    if d in SAMPLE_SIZE_DESIGNS:
        if not f.unit:
            missing.append("unit (what one observation is)")
        if not f.sampling:
            missing.append("sampling method")
        if not plan.get("n_total"):
            missing.append("sample size calculation")
    missing += [f'{label} ("{text}" does not read as an answer)' for label, text in _typed(f, False)]
    for part in missing:
        issues.append(_issue("missing", part[0].upper() + part[1:] + "."))

    # 2. Design against question
    if t and d:
        fit = FIT.get(t, {}).get(d)
        if fit is None:
            good = [DESIGNS[x]["label"] for x, (lvl, _) in FIT.get(t, {}).items() if lvl == _GOOD]
            issues.append(_issue("error", f"A {DESIGNS[d]['label'].lower()} cannot answer a "
                                          f"{QUESTION_TYPES[t]['label'].split(':')[0].lower()} question.",
                                 why=DESIGNS[d]["what"], fix="Designs that can: " + ", ".join(good) + "."))
        elif fit[0] == _CAUTION:
            issues.append(_issue("warning", f"{DESIGNS[d]['label']} for this question needs care.", why=fit[1]))

    # 3. Measure against question and design
    if t and m and m not in MEASURES_FOR.get(t, set()):
        allowed = ", ".join(MEASURES[x].split(" (")[0] for x in sorted(MEASURES_FOR.get(t, set())))
        issues.append(_issue("error", f"{MEASURES[m].split(' (')[0]} does not answer this type of question.",
                             fix=f"Use: {allowed}."))
    if d and m and (d, m) in MEASURE_DESIGN_CONFLICTS:
        issues.append(_issue("error", f"{DESIGNS[d]['label']} cannot estimate {MEASURES[m].split(' (')[0].lower()}.",
                             why=MEASURE_DESIGN_CONFLICTS[(d, m)]))
    if t == "causal_effect" and m == "prevalence_ratio":
        issues.append(_issue("warning", "A prevalence ratio from one survey shows association, not effect.",
                             why="Without knowing whether exposure came before disease, cause cannot be shown."))

    # 4. Sampling
    if t in REPRESENTATIVE_TYPES and f.sampling in ("convenience", "purposive"):
        issues.append(_issue("warning", "Non-random sampling for a how-common question.",
                             why="Animals or farms that are easy to reach may differ from the rest, so the estimate "
                                 "may not represent the population (selection bias).",
                             fix="Use random, stratified or cluster sampling, or describe the result as applying to "
                                 "the animals sampled only."))
    if f.sampling == "cluster_multistage" and plan.get("n_total") and float(plan.get("design_effect") or 1) <= 1:
        issues.append(_issue("warning", "Cluster sampling, but the sample size has no design effect.",
                             why="Animals in the same herd resemble each other, so each adds less new information; "
                                 "ignoring this makes the sample too small and confidence intervals too narrow.",
                             fix="Recalculate with a design effect (often 2, or 1 + (animals per herd - 1) x ICC) "
                                 "and analyse with a method that accounts for herds (mixed or robust models)."))
    if f.unit == "animal" and d in SAMPLE_SIZE_DESIGNS and f.sampling not in (None, "cluster_multistage", "census"):
        issues.append(_issue("info", "Will you take several animals from each farm?",
                             why="Then the farms are clusters, whatever the sampling is called.",
                             fix="If so, choose 'cluster or multistage' sampling so the design effect is applied."))

    # 5. Sample-size method against question
    method = plan.get("method")
    if method and t in SAMPLE_METHODS_FOR and method not in SAMPLE_METHODS_FOR[t]:
        issues.append(_issue("warning", "The sample-size method does not match the question.",
                             fix="Recalculate with a method for this question type: "
                                 + "; ".join(SAMPLE_METHOD_LABELS.get(x, x) for x in SAMPLE_METHODS_FOR[t]) + "."))

    # 6. Helpful notes
    if t == "prevalence" and d in ("cross_sectional", "lab_characterisation"):
        issues.append(_issue("info", "No test is perfect: report apparent and true prevalence.",
                             why="The share of positive tests (apparent prevalence) is not the share of infected "
                                 "animals unless the test is perfect.",
                             fix="Give the test's sensitivity and specificity with a source, and report true "
                                 "prevalence with the Rogan-Gladen estimator."))
    if t == "kap":
        issues.append(_issue("info", "Pre-test the questionnaire.",
                             fix="Try it on 10 to 20 people outside the sample, revise it, and report its reliability "
                                 "(for example Cronbach's alpha for score scales)."))
    if t == "prediction":
        issues.append(_issue("info", "Plan how the model will be validated.",
                             why="A model always fits its own data better than new data.",
                             fix="Use cross-validation or bootstrapping, report discrimination and calibration (TRIPOD)."))
    if t == "spatial":
        issues.append(_issue("info", "Spatial analysis needs locations and the population at risk.",
                             fix="Record district or coordinates for every case, and get animal population per area "
                                 "(livestock census) as the denominator."))
    if t in ("causal_effect", "risk_factors") and d in ("cross_sectional", "case_control", "cohort_prospective",
                                                         "cohort_retrospective", "records_analysis"):
        issues.append(_issue("info", "Decide which variables are confounders before analysing.",
                             fix="Draw a causal diagram (DAG) of exposure, outcome and the factors that affect both."))
    if d:
        issues.append(_issue("info", f"Report it with {REPORTING_GUIDELINE.get(d, 'the guideline for this design')}."))

    unjudged = [label for label, _ in _typed(f, None)]
    if unjudged:
        issues.append(_issue("info", f"Not checked: {', '.join(unjudged)}.",
                             why="The app can read only the Latin alphabet, so it cannot tell whether this answers the question.",
                             fix="Ask your supervisor to check it, or write it in English."))

    levels = {i["level"] for i in issues}
    verdict = ("does_not_fit" if "error" in levels else "incomplete" if "missing" in levels
               else "not_checked" if unjudged else "caution" if "warning" in levels else "fits")
    return {"verdict": verdict, "issues": issues, "sentence": sentence(f), "missing": missing,
            "reporting_guideline": REPORTING_GUIDELINE.get(d) if d else None}


VERDICT_TEXT = {"fits": "the design can answer this type of question; the wording is not checked",
                "caution": "the design can answer this type of question, with cautions; the wording is not checked",
                "not_checked": "not checked: the app cannot read some of the answers",
                "does_not_fit": "the design cannot answer the question", "incomplete": "the question is not fully framed"}


def sentence(f: Framing) -> str | None:
    """The question written out, as it would read in a synopsis."""
    t = f.question_type
    pop = (f.population or "").strip()
    out = (f.outcome or "").strip()
    if not (t and pop and out) or _typed(f, False):
        return None
    where = f" in {f.setting.strip()}" if (f.setting or "").strip() else ""
    when = f" ({f.time_frame.strip()})" if (f.time_frame or "").strip() else ""
    exp = (f.exposure or "").strip()
    comp = (f.comparator or "").strip()
    if t == "prevalence":
        return f"What is the prevalence of {out} among {pop}{where}{when}?"
    if t == "incidence":
        return f"What is the incidence of {out} among {pop}{where}{when}?"
    if t == "distribution":
        return f"How is {out} distributed among {pop}{where}{when}?"
    if t == "kap":
        return f"What are the knowledge, attitudes and practices about {out} among {pop}{where}{when}?"
    if t == "characterisation":
        return f"What are the characteristics of {out} in {pop}{where}{when}?"
    if t == "risk_factors":
        return f"Which factors{(' (' + exp + ')') if exp else ''} are associated with {out} among {pop}{where}{when}?"
    if t == "causal_effect":
        return f"Among {pop}{where}, does {exp or 'the exposure'} increase {out} compared with {comp or 'no exposure'}{when}?"
    if t == "intervention":
        return f"Among {pop}{where}, does {exp or 'the intervention'} reduce {out} compared with {comp or 'no intervention'}{when}?"
    if t == "diagnostic":
        return f"How accurate is {exp or 'the test'} for detecting {out} in {pop}{where}, against {comp or 'a reference standard'}?"
    if t == "prediction":
        return f"Can {exp or 'the predictors'} predict {out} among {pop}{where}{when}?"
    if t == "spatial":
        return f"Where are the clusters and high-risk areas of {out} among {pop}{where}{when}?"
    if t == "economic":
        return f"What is the cost of {out} among {pop}{where}{when}?"
    if t == "review":
        return f"What does the published evidence show about {out} among {pop}{where}?"
    return None


def vocabulary() -> dict:
    """Everything the app needs to build the framing form."""
    return {
        "question_types": QUESTION_TYPES, "designs": DESIGNS, "measures": MEASURES, "sampling": SAMPLING,
        "units": UNITS, "units_plural": UNITS_PLURAL, "measures_for": {k: sorted(v) for k, v in MEASURES_FOR.items()},
        "fit": {t: {d: v[0] for d, v in ds.items()} for t, ds in FIT.items()},
        "needs_exposure": NEEDS_EXPOSURE, "needs_comparator": NEEDS_COMPARATOR,
        "needs_hypothesis": sorted(NEEDS_HYPOTHESIS), "sample_methods_for": {k: list(v) for k, v in SAMPLE_METHODS_FOR.items()},
        "sample_size_designs": sorted(SAMPLE_SIZE_DESIGNS), "reporting": REPORTING_GUIDELINE,
        "needs_measurement": sorted(NEEDS_MEASUREMENT), "help": FIELD_HELP, "verdicts": VERDICT_TEXT,
    }
