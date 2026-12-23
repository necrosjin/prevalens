"""Framing a research question, checking the design, and the sample-size formulas against textbook values."""
import math

import pytest

from thesis_studio.research import appraisal as A
from thesis_studio.research import design as D
from thesis_studio.research import samplesize as S
from thesis_studio.services import framing, ranking
from thesis_studio.services.audit import history
from thesis_studio.services.common import RuleViolation
from thesis_studio.services.topics import add_topic, gate_status, set_cost_breakdown, get_topic_row


# ------------------------------------------------------------------ vocabulary is consistent
def test_vocabulary_cross_references():
    for t, designs in D.FIT.items():
        assert t in D.QUESTION_TYPES
        assert set(designs) <= set(D.DESIGNS)
        assert any(level == "good" for level, _ in designs.values()), t
    assert set(D.FIT) == set(D.QUESTION_TYPES) == set(D.MEASURES_FOR)
    for t, ms in D.MEASURES_FOR.items():
        assert ms <= set(D.MEASURES), t
    for (d, m) in D.MEASURE_DESIGN_CONFLICTS:
        assert d in D.DESIGNS and m in D.MEASURES
    for t, methods in D.SAMPLE_METHODS_FOR.items():
        assert t in D.QUESTION_TYPES and set(methods) <= set(S.METHODS) and len(set(methods)) == len(methods)
    assert set(D.REPORTING_GUIDELINE) == set(D.DESIGNS)
    assert set(D.FIELD_HELP) == set(framing.FIELDS)
    for d in D.DESIGNS:
        assert A.tool_for(d) in A.TOOLS


# ------------------------------------------------------------------ the design check
PLAN = {"method": "proportion", "n_total": 385, "design_effect": 1}


def prevalence(**over):
    base = dict(question_type="prevalence", population="Dairy buffaloes on smallholder farms", setting="Exampletown",
                outcome="Brucella seropositivity", outcome_measurement="RBPT confirmed by iELISA",
                measure="prevalence", design="cross_sectional", unit="animal", sampling="simple_random",
                sample_plan=dict(PLAN))
    base.update(over)
    return D.Framing(**base)


def levels(c):
    return [i["level"] for i in c["issues"]]


def test_a_complete_prevalence_survey_fits():
    c = D.check(prevalence())
    assert c["verdict"] == "fits" and c["missing"] == []
    assert c["reporting_guideline"].startswith("STROBE")
    assert c["sentence"] == ("What is the prevalence of Brucella seropositivity among Dairy buffaloes on smallholder "
                             "farms in Exampletown?")
    assert any("Rogan-Gladen" in i["fix"] for i in c["issues"])          # teaching note, not a problem


def test_nothing_filled_is_incomplete():
    c = D.check(D.Framing())
    assert c["verdict"] == "incomplete"
    assert {"question type", "study design"} <= set(c["missing"])
    assert c["sentence"] is None


def test_primary_data_needs_unit_sampling_test_and_sample_size():
    c = D.check(prevalence(unit=None, sampling=None, sample_plan={}, outcome_measurement=None))
    assert c["verdict"] == "incomplete"
    assert set(c["missing"]) == {"unit (what one observation is)", "sampling method", "sample size calculation",
                                 "how the outcome is measured (test or case definition)"}


def test_records_and_reviews_need_no_sample_size():
    c = D.check(prevalence(design="records_analysis", unit="record", sampling=None, sample_plan={}))
    assert "sample size calculation" not in c["missing"] and c["verdict"] == "caution"   # records under-report
    review = D.Framing(question_type="review", population="Cattle in Pakistan", outcome="Brucellosis",
                       measure="pooled_estimate", design="systematic_review")
    assert D.check(review)["verdict"] == "fits"


def test_case_control_cannot_give_prevalence():
    c = D.check(prevalence(design="case_control"))
    assert c["verdict"] == "does_not_fit"
    msgs = " ".join(i["message"] + i["why"] for i in c["issues"] if i["level"] == "error")
    assert "cannot answer a prevalence question" in msgs and "cannot estimate prevalence" in msgs


def test_cross_sectional_cannot_measure_incidence():
    f = prevalence(question_type="incidence", measure="incidence_rate")
    c = D.check(f)
    assert c["verdict"] == "does_not_fit"


def test_measure_must_answer_the_question():
    c = D.check(prevalence(measure="odds_ratio"))
    assert c["verdict"] == "does_not_fit"
    assert any("does not answer this type of question" in i["message"] for i in c["issues"])


def test_convenience_sampling_for_prevalence_is_a_caution():
    c = D.check(prevalence(sampling="convenience"))
    assert c["verdict"] == "caution"
    assert any("selection bias" in i["why"] for i in c["issues"])


def test_cluster_sampling_needs_a_design_effect():
    c = D.check(prevalence(sampling="cluster_multistage"))
    assert c["verdict"] == "caution" and any("design effect" in i["message"] for i in c["issues"])
    ok = D.check(prevalence(sampling="cluster_multistage", sample_plan={**PLAN, "design_effect": 2}))
    assert ok["verdict"] == "fits"


def test_analytic_questions_need_exposure_comparator_and_hypothesis():
    f = D.Framing(question_type="causal_effect", population="Broiler farms", outcome="Salmonella",
                  outcome_measurement="Culture", measure="risk_ratio", design="cohort_prospective", unit="herd_farm",
                  sampling="simple_random", sample_plan={"method": "cohort_rr", "n_total": 200})
    c = D.check(f)
    assert set(c["missing"]) == {"the exposure", "the comparison group (unexposed)", "hypothesis"}
    f.exposure, f.comparator, f.hypothesis = "Open-market supply", "Integrated supply", "Open-market farms have more"
    assert D.check(f)["verdict"] == "fits"
    f.design, f.measure = "cross_sectional", "prevalence_ratio"
    f.sample_plan = {"method": "two_proportions", "n_total": 200}
    c = D.check(f)
    assert c["verdict"] == "caution" and any("temporality" in i["why"] for i in c["issues"])


def test_diagnostic_study_needs_a_reference_standard():
    f = D.Framing(question_type="diagnostic", population="Buffaloes", outcome="Brucellosis", exposure="RBPT",
                  outcome_measurement="iELISA", measure="sensitivity_specificity", design="diagnostic_accuracy",
                  unit="animal", sampling="consecutive", sample_plan={"method": "diagnostic_accuracy", "n_total": 692})
    assert "the reference standard (best available test)" in D.check(f)["missing"]
    f.comparator = "iELISA"
    assert D.check(f)["verdict"] == "fits"


def test_sample_size_method_must_suit_the_question():
    f = prevalence(question_type="risk_factors", measure="odds_ratio", exposure="Herd size", hypothesis="Bigger herds")
    c = D.check(f)
    assert c["verdict"] == "caution"
    assert any("does not match the question" in i["message"] for i in c["issues"])


# ------------------------------------------------------------------ sample sizes against textbook values
@pytest.mark.parametrize("method, inputs, groups", [
    ("proportion", {"expected_p": 0.5, "precision": 0.05}, [385]),
    ("proportion", {"expected_p": 0.2, "precision": 0.05}, [246]),
    ("proportion", {"expected_p": 0.5, "precision": 0.05, "population_size": 1000}, [278]),
    ("proportion_imperfect_test", {"expected_p": 0.2, "precision": 0.05, "sensitivity": 0.9, "specificity": 0.95}, [365]),
    ("detect_presence", {"design_prevalence": 0.05}, [59]),
    ("detect_presence", {"design_prevalence": 0.05, "population_size": 1000}, [57]),    # Cannon & Roe table
    ("detect_presence", {"design_prevalence": 0.05, "sensitivity": 0.9}, [66]),
    ("mean", {"sd": 10, "precision": 2}, [97]),
    ("two_proportions", {"p1": 0.4, "p2": 0.2, "continuity_correction": False}, [82, 82]),
    ("two_proportions", {"p1": 0.4, "p2": 0.2}, [91, 91]),
    ("case_control", {"p0": 0.3, "odds_ratio": 2, "continuity_correction": False}, [141, 141]),
    ("case_control", {"p0": 0.3, "odds_ratio": 2}, [153, 153]),
    ("two_means", {"sd": 10, "difference": 5}, [63, 63]),
    ("diagnostic_accuracy", {"sensitivity": 0.9, "specificity": 0.9, "precision": 0.05, "prevalence": 0.2}, [692]),
    ("prediction_epv", {"predictors": 10, "outcome_prevalence": 0.2}, [500]),
])
def test_reference_values(method, inputs, groups):
    r = S.calculate(method, inputs)
    assert [g["n"] for g in r["groups"]] == groups
    assert r["n_total"] == sum(groups)
    assert r["steps"] and r["reference"] and r["writeup"].startswith("The sample size was calculated")


def test_cluster_design_effect_losses_and_clusters():
    r = S.calculate("proportion", {"expected_p": 0.5, "precision": 0.05, "icc": 0.2, "cluster_size": 6,
                                   "expected_loss": 0.1}, unit="animals")
    assert r["design_effect"] == 2.0
    assert r["n_total"] == math.ceil(384.1459 * 2 / 0.9) == 854
    assert r["clusters"] == 143
    assert "854 animals after allowing for a design effect of 2 and 10% expected losses" in r["writeup"]
    assert "143 clusters of 6" in r["writeup"]


def test_unequal_groups():
    r = S.calculate("case_control", {"p0": 0.3, "odds_ratio": 2, "ratio": 2})
    cases, controls = (g["n"] for g in r["groups"])
    assert controls in (2 * cases - 1, 2 * cases)
    assert cases < 153                                          # more controls means fewer cases


def test_warnings_for_a_margin_too_wide():
    assert S.calculate("proportion", {"expected_p": 0.04, "precision": 0.05})["warnings"]
    assert S.calculate("proportion", {"expected_p": 0.06, "precision": 0.05})["warnings"]      # d > p/2
    assert not S.calculate("proportion", {"expected_p": 0.06, "precision": 0.03})["warnings"]


@pytest.mark.parametrize("method, inputs, text", [
    ("proportion_imperfect_test", {"expected_p": 0.2, "sensitivity": 0.5, "specificity": 0.5}, "above 1"),
    ("two_proportions", {"p1": 0.3, "p2": 0.3}, "equal"),
    ("case_control", {"p0": 0.3, "odds_ratio": 1}, "no association"),
    ("cohort_rr", {"p0": 0.6, "risk_ratio": 2}, "below 100%"),
    ("proportion", {"expected_p": 1.2}, "below 1"),
    ("proportion", {"expected_p": 0.5, "icc": 0.1}, "units per cluster"),
    ("proportion", {"expected_p": 0.5, "icc": 0.1, "cluster_size": 5, "design_effect": 2}, "not both"),
    ("proportion", {"expected_p": 0.5, "odds_ratio": 2}, "does not use"),
    ("mean", {"sd": 10}, "Give"),
    ("detect_presence", {"design_prevalence": 0.01, "sensitivity": 0.3, "population_size": 20, "confidence": 0.99},
     "Even testing every unit"),
    ("nope", {}, "Unknown method"),
])
def test_impossible_inputs_are_refused(method, inputs, text):
    with pytest.raises(S.SampleSizeError, match=text):
        S.calculate(method, inputs)


# ------------------------------------------------------------------ appraisal tools
def test_tool_follows_design_and_question():
    assert A.tool_for("cross_sectional", "prevalence") == "jbi_prevalence"
    assert A.tool_for("cross_sectional", "risk_factors") == "jbi_analytical_cross_sectional"
    assert A.tool_for("case_control") == "jbi_case_control"
    assert A.tool_for("diagnostic_accuracy") == "quadas2"
    assert A.tool_for("rct") == "rob2"
    assert A.tool_for("modelling") == "none"
    assert len(A.TOOLS["jbi_prevalence"]["items"]) == 9
    assert len(A.TOOLS["jbi_cohort"]["items"]) == 11


def test_checklist_suggestion():
    yes = {str(i): "yes" for i in range(1, 10)}
    assert A.suggest("jbi_prevalence", yes)["level"] == "low"
    six = {**yes, "7": "no", "8": "no", "9": "unclear"}               # 6 of 9 = 67%
    assert A.suggest("jbi_prevalence", six)["level"] == "moderate"
    na = {**six, "9": "na"}                                           # 6 of 8 = 75%
    assert A.suggest("jbi_prevalence", na)["level"] == "low"
    four = {**yes, **{str(i): "no" for i in range(5, 10)}}           # 4 of 9
    assert A.suggest("jbi_prevalence", four)["level"] == "high"
    assert A.suggest("jbi_prevalence", {"1": "yes"})["level"] is None


def test_domain_suggestion():
    assert A.suggest("quadas2", {"1": "low", "2": "low", "3": "low", "4": "low"})["level"] == "low"
    assert A.suggest("quadas2", {"1": "low", "2": "unclear", "3": "low", "4": "low"})["level"] == "moderate"
    assert A.suggest("rob2", {"1": "low", "2": "some_concerns", "3": "high", "4": "low", "5": "low"})["level"] == "high"


def test_answers_are_validated():
    assert A.validate_answers("jbi_prevalence", {1: "Yes", "2": "N/A", "3": ""}) == {"1": "yes", "2": "na"}
    with pytest.raises(ValueError, match="items 1 to 9"):
        A.validate_answers("jbi_prevalence", {"10": "yes"})
    with pytest.raises(ValueError, match="one of"):
        A.validate_answers("quadas2", {"1": "yes"})


# ------------------------------------------------------------------ on the database
FRAMED = {"question_type": "prevalence", "population": "Dairy buffaloes", "setting": "Exampletown",
          "outcome": "Brucella seropositivity", "outcome_measurement": "RBPT then iELISA", "measure": "prevalence",
          "design": "cross_sectional", "unit": "animal", "sampling": "cluster_multistage"}


@pytest.fixture
def topic(promising, claude):
    return add_topic(promising, claude, {"cell": "GI-I", "title": "Brucella seroprevalence in Exampletown buffaloes"})


def test_framing_is_validated_and_logged(promising, claude, topic):
    with pytest.raises(RuleViolation, match="question_type"):
        framing.set_framing(promising, claude, topic, {"question_type": "prevalance"})
    with pytest.raises(RuleViolation, match="Extra inputs"):
        framing.set_framing(promising, claude, topic, {"colour": "blue"})
    out = framing.set_framing(promising, claude, topic, FRAMED)
    assert out["verdict"] == "incomplete" and out["check"]["missing"] == ["sample size calculation"]
    assert out["suggested_methods"] == ["proportion", "proportion_imperfect_test", "detect_presence"]
    h = history(promising, related_to=topic)
    assert h[0]["entity"] == "framing" and h[0]["actor"] == "claude" and h[0]["after"]["design"] == "cross_sectional"
    out = framing.set_framing(promising, claude, topic, {"setting": ""})
    assert out["fields"]["setting"] is None


def test_sample_plan_drives_cost_and_budget(promising, me, claude, topic):
    framing.set_framing(promising, claude, topic, FRAMED)
    with pytest.raises(RuleViolation, match="no sample-size calculation"):
        set_cost_breakdown(promising, me, topic, [{"category": "tests", "description": "iELISA", "unit_cost_low_pkr": 300,
                                                   "scales_with": "samples"}])
    out = framing.set_sample_plan(promising, claude, topic, "proportion",
                                  {"expected_p": 0.2, "precision": 0.05, "design_effect": 2, "cluster_size": 10})
    assert out["sample_plan"]["n_total"] == 492 and out["sample_plan"]["clusters"] == 50
    assert out["verdict"] == "fits"
    assert get_topic_row(promising, topic)["sample_size_needed"].startswith("492")
    cost = set_cost_breakdown(promising, me, topic, [
        {"category": "tests", "description": "RBPT and iELISA", "unit_cost_low_pkr": 250, "unit_cost_high_pkr": 300,
         "scales_with": "samples", "per_unit": 1},
        {"category": "travel", "description": "Farm visits", "unit_cost_low_pkr": 1000, "scales_with": "clusters"},
        {"category": "ethics", "description": "Ethics fee", "unit_cost_low_pkr": 5000}])
    assert cost["high_pkr"] == 492 * 300 + 50 * 1000 + 5000
    gate = {c["key"]: c for c in gate_status(promising, get_topic_row(promising, topic))["checks"]}
    # 202,600 > 150,000 even at the low end, but the fixture's budget is provisional: unknown, never fail
    assert gate["budget"]["result"] == "unknown" and "provisional budget of PKR 150,000" in gate["budget"]["justification"]
    link = framing.get_framing(promising, topic)["cost_link"]
    assert link["per_sample_pkr"]["high"] == 300 and link["affordable_samples"] == (150_000 - 5000) // (300 + 100)

    out = framing.set_sample_plan(promising, claude, topic, "proportion",
                                  {"expected_p": 0.2, "precision": 0.07, "design_effect": 2, "cluster_size": 10})
    t = get_topic_row(promising, topic)
    from thesis_studio.services.topics import topic_cost
    assert topic_cost(promising, t)["high_pkr"] == out["sample_plan"]["n_total"] * 300 + out["sample_plan"]["clusters"] * 1000 + 5000
    assert history(promising, entity="sample_plan")[0]["after"]["cost_quantities_changed"]

    with pytest.raises(RuleViolation, match="no clusters"):
        framing.set_sample_plan(promising, claude, topic, "proportion", {"expected_p": 0.2, "precision": 0.07})
    out = framing.clear_sample_plan(promising, me, topic)
    assert out["sample_plan"] is None and out["cost_link"]["linked_items"] == 0
    assert out["verdict"] == "incomplete"


def test_ranking_names_the_framing_problem(promising, claude, topic):
    r = ranking.compute(promising)
    row = next(x for x in r["provisional"] if x["code"] == topic)        # not framed yet: an open item
    assert "research question not framed yet" in row["blocking"]
    framing.set_framing(promising, claude, topic, {**FRAMED, "design": "case_control"})
    r = ranking.compute(promising)
    row = next(x for x in r["not_ranked"] if x["code"] == topic)
    assert any(reason.startswith("design does not fit the question") for reason in row["reasons"])
