"""Paper extraction, critical appraisal, the evidence gap map, and risk of bias in confidence."""
import pytest

from thesis_studio.ranking.confidence import evidence_points
from thesis_studio.ranking.model import EvidenceItem, Params
from thesis_studio.research import countries as C
from thesis_studio.research import evidence_map as M
from thesis_studio.services import extraction as X
from thesis_studio.services.audit import history
from thesis_studio.services.common import RuleViolation
from thesis_studio.services.evidence import link_evidence
from thesis_studio.services.papers import add_papers
from thesis_studio.services.topics import add_topic


@pytest.fixture
def lib(promising, claude):
    add_papers(promising, claude, [
        {"title": "Seroprevalence of brucellosis in buffaloes of Punjab", "doi": "10.5555/x.1", "year": 2021,
         "country": "Pakistan", "host_species": "Buffalo"},
        {"title": "Brucellosis in sheep and goats of Sindh", "doi": "10.5555/x.2", "year": 2019},
        {"title": "Risk factors for bovine brucellosis in Khyber Pakhtunkhwa", "doi": "10.5555/x.3", "year": 2023},
        {"title": "Not extracted yet", "doi": "10.5555/x.4", "year": 2022},
    ])
    return promising


SURVEY = {"question_type": "prevalence", "design": "cross_sectional", "country": "Pakistan", "province": "punjab",
          "host": "Buffalo; Cattle", "pathogen": "Brucella abortus", "test": "RBPT", "sampling": "cluster_multistage",
          "n": 400, "n_positive": 48, "measure": "prevalence", "estimate": 12.0, "ci_low": 9.2, "ci_high": 15.6,
          "period_start": 2019, "period_end": 2020, "extracted_from": "full_text"}


def test_extraction_is_checked_and_logged(lib, claude):
    out = X.set_extraction(lib, claude, "P-0001", SURVEY)
    e = out["extraction"]
    assert e["province"] == "Punjab" and e["extracted_by"] == "claude"
    assert out["derived"]["proportion_pct"] == 12.0
    assert out["derived"]["wilson_low_pct"] == pytest.approx(9.17, abs=0.01)
    assert out["derived"]["wilson_high_pct"] == pytest.approx(15.6, abs=0.05)
    assert out["warnings"] == [] and out["suggested_tool"] == "jbi_prevalence"
    assert history(lib, entity="extraction")[0]["after"]["n"] == 400

    out = X.set_extraction(lib, claude, "P-0001", {"estimate": 14.5})
    assert "differs from positives / tested" in out["warnings"][0]


@pytest.mark.parametrize("change, text", [
    ({"n_positive": 500}, "cannot exceed"),
    ({"period_start": 2022}, "cannot end before"),
    ({"estimate": 0.12, "ci_low": 9.2}, "lower confidence limit"),
    ({"measure": "odds_ratio", "estimate": -1, "ci_low": None, "ci_high": None}, "above 0"),
    ({"estimate": 120, "ci_high": 130}, "per cent"),
    ({"province": "Multan"}, "not one of your provinces"),
    ({"country": "India"}, "Regions are for studies in Pakistan"),
    ({"design": "survey"}, "must be one of"),
])
def test_impossible_extractions_are_refused(lib, claude, change, text):
    X.set_extraction(lib, claude, "P-0001", SURVEY)
    with pytest.raises(RuleViolation, match=text):
        X.set_extraction(lib, claude, "P-0001", change)


def test_design_mismatch_and_abstract_warnings(lib, claude):
    out = X.set_extraction(lib, claude, "P-0002", {"question_type": "prevalence", "design": "case_control",
                                                   "extracted_from": "abstract"})
    assert any("cannot properly answer" in w for w in out["warnings"])
    assert any("abstract only" in w for w in out["warnings"])


def test_appraisal_suggestion_override_and_reason(lib, me, claude):
    X.set_extraction(lib, claude, "P-0001", SURVEY)
    out = X.set_appraisal(lib, claude, "P-0001", answers={str(i): "yes" for i in range(1, 6)}, appraised_from="full_text")
    a = out["appraisal"]
    assert a["tool"] == "jbi_prevalence" and a["overall"] is None and a["suggestion"]["level"] is None
    out = X.set_appraisal(lib, claude, "P-0001", answers={"6": "yes", "7": "no", "8": "no", "9": "unclear"})
    a = out["appraisal"]
    assert a["overall"] == "moderate" and a["overall_source"] == "suggested" and len(a["answers"]) == 9
    with pytest.raises(RuleViolation, match="reason"):
        X.set_appraisal(lib, me, "P-0001", overall="high")
    out = X.set_appraisal(lib, me, "P-0001", overall="high", reason="Convenience farms only; no response rate")
    assert out["appraisal"]["overall"] == "high" and out["appraisal"]["overall_source"] == "own"
    out = X.set_appraisal(lib, claude, "P-0001", answers={"9": "yes"})    # own judgement is kept
    assert out["appraisal"]["overall"] == "high"
    h = history(lib, entity="appraisal")
    assert h[0]["after"]["answers"]["9"] == "yes" and h[1]["actor"] == "me"


def test_appraisal_without_checklist_needs_a_reason(lib, me, claude):
    X.set_extraction(lib, claude, "P-0002", {"design": "modelling", "question_type": "prediction"})
    with pytest.raises(RuleViolation, match="reason"):
        X.set_appraisal(lib, me, "P-0002", overall="moderate")
    out = X.set_appraisal(lib, me, "P-0002", overall="moderate", reason="Model not validated externally")
    assert out["appraisal"]["tool"] == "none"
    with pytest.raises(RuleViolation, match="items 1 to 4"):
        X.set_appraisal(lib, me, "P-0003", tool="quadas2", answers={"5": "low"})


def test_risk_of_bias_lowers_evidence_points():
    p = Params(weights={"a": 1}, current_year=2026)
    assert evidence_points([EvidenceItem("primary", 2024, "low")], p) == 1.0
    assert evidence_points([EvidenceItem("primary", 2024, "moderate")], p) == 0.8
    assert evidence_points([EvidenceItem("primary", 2024, "high")], p) == 0.5
    assert evidence_points([EvidenceItem("primary", 2024)], p) == 1.0
    assert evidence_points([EvidenceItem("systematic_review", 2015, "high")], p) == pytest.approx(2 * 0.6 * 0.5)


def test_evidence_map_shows_gaps_and_coverage(lib, me, claude):
    X.set_extraction(lib, claude, "P-0001", SURVEY)
    X.set_extraction(lib, claude, "P-0002", {"question_type": "prevalence", "design": "cross_sectional",
                                             "country": "Pakistan", "province": "Sindh", "host": "Sheep; Goat",
                                             "pathogen": "Brucella melitensis", "n": 200, "n_positive": 10,
                                             "measure": "prevalence", "period_end": 2018})
    X.set_extraction(lib, claude, "P-0003", {"question_type": "risk_factors", "design": "cross_sectional",
                                             "country": "Pakistan", "province": "KPK", "host": "cattle",
                                             "pathogen": "Brucella abortus", "measure": "odds_ratio", "estimate": 2.4})
    X.set_appraisal(lib, me, "P-0001", answers={str(i): "yes" for i in range(1, 10)})
    m = X.evidence_map(lib, "host", "province")
    cols = [c["label"] for c in m["columns"]]
    assert cols[:7] == list(C.SUBNATIONAL["PK"]["regions"])                     # every province shown, empty ones included
    rows = {g["label"]: g for g in m["grid"]}
    assert set(rows) == {"Buffalo", "Cattle", "Sheep", "Goat"}
    cattle = rows["Cattle"]["cells"]
    assert cattle[0]["count"] == 1 and cattle[0]["rob"]["low"] == 1      # Punjab, from P-0001 ("Cattle")
    assert cattle[2]["papers"] == ["P-0003"]                              # "cattle" grouped with "Cattle"
    assert cattle[1] is None and m["empty_cells"] > 0                     # no cattle study from Sindh: a gap
    assert rows["Buffalo"]["cells"][0]["estimate_range"] == [12.0, 12.0]
    assert m["coverage"] == {"in_scope": 4, "extracted": 3, "appraised": 1, "not_extracted": ["P-0004"],
                             "abstract_only": 0}
    assert "extract the other 1" in m["caveat"]

    by_period = X.evidence_map(lib, "pathogen", "period")
    assert {c["label"] for c in by_period["columns"]} == {"2020-2024", "2015-2019"}
    assert X.evidence_map(lib, "pathogen", "design", text="melitensis")["papers"] == 1
    with pytest.raises(RuleViolation, match="different"):
        X.evidence_map(lib, "host", "host")


def test_evidence_map_for_one_topic(lib, claude):
    code = add_topic(lib, claude, {"cell": "GI-I", "title": "Brucella in Punjab buffaloes"})
    link_evidence(lib, claude, ["P-0001"], "prior_work", topic=code)
    X.set_extraction(lib, claude, "P-0001", SURVEY)
    X.set_extraction(lib, claude, "P-0002", {"pathogen": "Brucella melitensis"})
    m = X.evidence_map(lib, "pathogen", "province", topic=code)
    assert m["coverage"]["in_scope"] == 1 and m["papers"] == 1
    assert X.evidence_map(lib, "pathogen", "province", cell="GI-I")["papers"] == 1


def test_wilson_interval():
    p, lo, hi = M.wilson(0, 50)
    assert p == 0 and lo == 0 and hi == pytest.approx(7.13, abs=0.01)


def test_staged_papers_are_not_in_the_evidence_maps_scope(lib, claude):
    from thesis_studio.services.papers import add_papers
    before = X.evidence_map(lib, "pathogen", "province")["coverage"]
    r = add_papers(lib, claude, [{"title": "A search result nobody has read yet", "doi": "10.5555/staged.1", "staged": True}])
    after = X.evidence_map(lib, "pathogen", "province")["coverage"]
    assert after["in_scope"] == before["in_scope"]                    # unread search results are not the library
    assert r[0]["code"] not in after["not_extracted"]
