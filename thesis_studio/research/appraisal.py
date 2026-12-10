"""Critical appraisal: how far each paper's result can be trusted (risk of bias).

The tool is chosen from the paper's design (and, for surveys, whether the question is descriptive or
analytic), the way systematic reviewers do it:
  JBI critical appraisal checklists (Joanna Briggs Institute, Adelaide; jbi.global/critical-appraisal-tools)
  QUADAS-2 for diagnostic accuracy (Whiting et al., Ann Intern Med 2011;155:529-536)
  RoB 2 for randomised trials (Sterne et al., BMJ 2019;366:l4898)

The overall judgement is yours. For the JBI checklists the app suggests one from the share of "yes"
answers (70% or more: low risk; 50-69%: moderate; under 50%: high). That cut-off is a convention many
published reviews use, not a JBI rule: JBI asks reviewers to decide which items matter most. For the
domain tools the suggestion follows the tools' own guidance (any domain high: high; all low: low).
"""
from __future__ import annotations

YES_NO = ("yes", "no", "unclear", "na")
LEVELS = ("low", "moderate", "high")
LEVEL_TEXT = {"low": "low risk of bias", "moderate": "moderate risk of bias", "high": "high risk of bias"}

TOOLS: dict[str, dict] = {
    "jbi_prevalence": {
        "name": "JBI checklist for prevalence studies", "kind": "checklist",
        "items": [
            "Was the sample frame appropriate to address the target population?",
            "Were study participants sampled in an appropriate way?",
            "Was the sample size adequate?",
            "Were the study subjects and the setting described in detail?",
            "Was the data analysis conducted with sufficient coverage of the identified sample?",
            "Were valid methods used for the identification of the condition?",
            "Was the condition measured in a standard, reliable way for all participants?",
            "Was there appropriate statistical analysis?",
            "Was the response rate adequate, and if not, was the low response rate managed appropriately?",
        ],
        "reference": "Munn Z, Moola S, Lisy K, Riitano D, Tufanaru C. Int J Evid Based Healthc 2015;13:147-153.",
    },
    "jbi_analytical_cross_sectional": {
        "name": "JBI checklist for analytical cross-sectional studies", "kind": "checklist",
        "items": [
            "Were the criteria for inclusion in the sample clearly defined?",
            "Were the study subjects and the setting described in detail?",
            "Was the exposure measured in a valid and reliable way?",
            "Were objective, standard criteria used for measurement of the condition?",
            "Were confounding factors identified?",
            "Were strategies to deal with confounding factors stated?",
            "Were the outcomes measured in a valid and reliable way?",
            "Was appropriate statistical analysis used?",
        ],
        "reference": "Moola S et al. Chapter 7: Systematic reviews of etiology and risk. JBI Manual for Evidence Synthesis, 2020.",
    },
    "jbi_case_control": {
        "name": "JBI checklist for case-control studies", "kind": "checklist",
        "items": [
            "Were the groups comparable other than the presence of disease in cases or the absence of disease in controls?",
            "Were cases and controls matched appropriately?",
            "Were the same criteria used for identification of cases and controls?",
            "Was exposure measured in a standard, valid and reliable way?",
            "Was exposure measured in the same way for cases and controls?",
            "Were confounding factors identified?",
            "Were strategies to deal with confounding factors stated?",
            "Were outcomes assessed in a standard, valid and reliable way for cases and controls?",
            "Was the exposure period of interest long enough to be meaningful?",
            "Was appropriate statistical analysis used?",
        ],
        "reference": "Moola S et al. Chapter 7: Systematic reviews of etiology and risk. JBI Manual for Evidence Synthesis, 2020.",
    },
    "jbi_cohort": {
        "name": "JBI checklist for cohort studies", "kind": "checklist",
        "items": [
            "Were the two groups similar and recruited from the same population?",
            "Were the exposures measured similarly to assign people to both exposed and unexposed groups?",
            "Was the exposure measured in a valid and reliable way?",
            "Were confounding factors identified?",
            "Were strategies to deal with confounding factors stated?",
            "Were the groups free of the outcome at the start of the study (or at the moment of exposure)?",
            "Were the outcomes measured in a valid and reliable way?",
            "Was the follow-up time reported and long enough for outcomes to occur?",
            "Was follow-up complete, and if not, were the reasons for loss to follow-up described and explored?",
            "Were strategies to address incomplete follow-up used?",
            "Was appropriate statistical analysis used?",
        ],
        "reference": "Moola S et al. Chapter 7: Systematic reviews of etiology and risk. JBI Manual for Evidence Synthesis, 2020.",
    },
    "jbi_case_series": {
        "name": "JBI checklist for case series", "kind": "checklist",
        "items": [
            "Were there clear criteria for inclusion in the case series?",
            "Was the condition measured in a standard, reliable way for all participants?",
            "Were valid methods used for identification of the condition for all participants?",
            "Did the case series have consecutive inclusion of participants?",
            "Did the case series have complete inclusion of participants?",
            "Was there clear reporting of the demographics of the participants?",
            "Was there clear reporting of clinical information of the participants?",
            "Were the outcomes or follow-up results of cases clearly reported?",
            "Was there clear reporting of the presenting sites' or clinics' demographic information?",
            "Was statistical analysis appropriate?",
        ],
        "reference": "Munn Z et al. JBI Evid Synth 2020;18:2127-2133.",
    },
    "jbi_quasi_experimental": {
        "name": "JBI checklist for quasi-experimental studies", "kind": "checklist",
        "items": [
            "Is it clear in the study what is the cause and what is the effect?",
            "Were the participants included in any comparisons similar?",
            "Were the participants in any comparisons receiving similar treatment or care, other than the exposure or intervention of interest?",
            "Was there a control group?",
            "Were there multiple measurements of the outcome both before and after the intervention or exposure?",
            "Was follow-up complete, and if not, were differences between groups in follow-up adequately described and analysed?",
            "Were the outcomes of participants in any comparisons measured in the same way?",
            "Were outcomes measured in a reliable way?",
            "Was appropriate statistical analysis used?",
        ],
        "reference": "Tufanaru C et al. Chapter 3: Systematic reviews of effectiveness. JBI Manual for Evidence Synthesis, 2020.",
    },
    "jbi_qualitative": {
        "name": "JBI checklist for qualitative research", "kind": "checklist",
        "items": [
            "Is there congruity between the stated philosophical perspective and the research methodology?",
            "Is there congruity between the research methodology and the research question or objectives?",
            "Is there congruity between the research methodology and the methods used to collect data?",
            "Is there congruity between the research methodology and the representation and analysis of data?",
            "Is there congruity between the research methodology and the interpretation of results?",
            "Is there a statement locating the researcher culturally or theoretically?",
            "Is the influence of the researcher on the research, and vice versa, addressed?",
            "Are participants, and their voices, adequately represented?",
            "Is the research ethical according to current criteria, or is there evidence of ethical approval by an appropriate body?",
            "Do the conclusions drawn in the research report flow from the analysis or interpretation of the data?",
        ],
        "reference": "Lockwood C, Munn Z, Porritt K. Int J Evid Based Healthc 2015;13:179-187.",
    },
    "jbi_systematic_review": {
        "name": "JBI checklist for systematic reviews", "kind": "checklist",
        "items": [
            "Is the review question clearly and explicitly stated?",
            "Were the inclusion criteria appropriate for the review question?",
            "Was the search strategy appropriate?",
            "Were the sources and resources used to search for studies adequate?",
            "Were the criteria for appraising studies appropriate?",
            "Was critical appraisal conducted by two or more reviewers independently?",
            "Were there methods to minimise errors in data extraction?",
            "Were the methods used to combine studies appropriate?",
            "Was the likelihood of publication bias assessed?",
            "Were recommendations for policy or practice supported by the reported data?",
            "Were the specific directives for new research appropriate?",
        ],
        "reference": "Aromataris E et al. Int J Evid Based Healthc 2015;13:132-140.",
    },
    "quadas2": {
        "name": "QUADAS-2 (diagnostic accuracy)", "kind": "domains", "answers": ("low", "high", "unclear"),
        "items": [
            "Patient (animal) selection: could the selection of animals have introduced bias?",
            "Index test: could the conduct or interpretation of the test have introduced bias?",
            "Reference standard: could the reference standard, its conduct or interpretation have introduced bias?",
            "Flow and timing: could the flow of animals through the study have introduced bias?",
        ],
        "reference": "Whiting PF et al. Ann Intern Med 2011;155:529-536.",
    },
    "rob2": {
        "name": "RoB 2 (randomised trials)", "kind": "domains", "answers": ("low", "some_concerns", "high"),
        "items": [
            "Bias arising from the randomisation process",
            "Bias due to deviations from intended interventions",
            "Bias due to missing outcome data",
            "Bias in measurement of the outcome",
            "Bias in selection of the reported result",
        ],
        "reference": "Sterne JAC et al. BMJ 2019;366:l4898.",
    },
    "none": {
        "name": "No built-in checklist for this design", "kind": "judgement", "items": [],
        "reference": "",
        "advice": "Give your own overall judgement and the reason. For ecological, spatial and modelling studies, "
                  "look at data sources and completeness, the population at risk used, and whether results were "
                  "validated. For economic evaluations, the CHEC list or the JBI economic evaluation checklist.",
    },
}

DESCRIPTIVE = {"prevalence", "incidence", "distribution", "kap", "characterisation"}


def tool_for(design: str | None, question_type: str | None = None) -> str:
    """The usual appraisal tool for a paper's design."""
    if design in ("cross_sectional", "records_analysis", "lab_characterisation"):
        return "jbi_prevalence" if (question_type in DESCRIPTIVE or question_type is None) else "jbi_analytical_cross_sectional"
    return {
        "case_control": "jbi_case_control", "cohort_prospective": "jbi_cohort", "cohort_retrospective": "jbi_cohort",
        "case_series": "jbi_case_series", "quasi_experimental": "jbi_quasi_experimental", "rct": "rob2",
        "diagnostic_accuracy": "quadas2", "systematic_review": "jbi_systematic_review", "qualitative": "jbi_qualitative",
    }.get(design or "", "none")


def allowed_answers(tool: str) -> tuple[str, ...]:
    t = TOOLS[tool]
    return t.get("answers", YES_NO) if t["kind"] != "judgement" else ()


def validate_answers(tool: str, answers: dict) -> dict[str, str]:
    """Answers keyed by item number ("1", "2" ...). Raises ValueError with a readable message."""
    if tool not in TOOLS:
        raise ValueError(f"Unknown appraisal tool {tool!r}. Tools: {', '.join(TOOLS)}.")
    t = TOOLS[tool]
    allowed = allowed_answers(tool)
    out: dict[str, str] = {}
    for k, v in (answers or {}).items():
        key = str(k).strip()
        if not key.isdigit() or not 1 <= int(key) <= len(t["items"]):
            raise ValueError(f"{t['name']} has items 1 to {len(t['items'])}; got {k!r}.")
        val = str(v).strip().lower().replace(" ", "_")
        if val in ("", "none"):
            continue
        if val == "n/a":
            val = "na"
        if val not in allowed:
            raise ValueError(f"Item {key}: answer must be one of {', '.join(allowed)}.")
        out[str(int(key))] = val
    return out


def suggest(tool: str, answers: dict[str, str]) -> dict:
    """A suggested overall risk of bias, or None with the reason why not yet."""
    t = TOOLS[tool]
    n = len(t["items"])
    if t["kind"] == "judgement":
        return {"level": None, "why": "No checklist for this design: give your own judgement."}
    answered = [answers.get(str(i)) for i in range(1, n + 1)]
    if any(a is None for a in answered):
        left = sum(a is None for a in answered)
        return {"level": None, "why": f"{left} of {n} items not answered yet."}
    if t["kind"] == "checklist":
        applicable = [a for a in answered if a != "na"]
        if not applicable:
            return {"level": None, "why": "Every item is marked not applicable."}
        yes = sum(a == "yes" for a in applicable)
        share = yes / len(applicable)
        level = "low" if share >= 0.7 else "moderate" if share >= 0.5 else "high"
        return {"level": level, "why": f"{yes} of {len(applicable)} applicable items answered yes ({share:.0%}); "
                                       f"70% or more counts as low risk and under 50% as high (a common convention, "
                                       f"not a JBI rule)."}
    if any(a == "high" for a in answered):
        return {"level": "high", "why": "At least one domain is at high risk of bias."}
    if all(a == "low" for a in answered):
        return {"level": "low", "why": "Every domain is at low risk of bias."}
    return {"level": "moderate", "why": "No domain is high, but at least one is unclear or has some concerns."}


def catalogue() -> dict:
    return {k: {"name": v["name"], "kind": v["kind"], "items": v["items"], "answers": list(allowed_answers(k)),
                "reference": v["reference"], "advice": v.get("advice")} for k, v in TOOLS.items()}
