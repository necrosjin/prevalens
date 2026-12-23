"""The ranking on real database content: inputs, the final-three report, judgements, snapshots."""
import pytest

from thesis_studio.services import ranking
from thesis_studio.services.cards import get_topic
from thesis_studio.services.common import RuleViolation
from thesis_studio.services.decision import decision
from thesis_studio.services.framework import update_cell
from thesis_studio.services.papers import add_papers
from thesis_studio.services.scoring import propose_scores, review_score, set_score
from thesis_studio.services.searches import log_search
from thesis_studio.services.settings import set_setting, update_criterion
from thesis_studio.services.topics import add_topic, set_cost_breakdown, set_gate_result, update_topic
from thesis_studio.services.evidence import link_evidence
from thesis_studio.services.framing import set_framing

CRITERIA = ("novelty", "publishability", "supervisor_fit", "phd_fit", "edge", "impact")
CELLS = ("GI-I", "VECT-I", "REPRO-I", "SKIN-I", "NEURO-I")


def frame(db, actor, code):
    """A framed spatial question on existing records: no sample size needed, the design fits."""
    return set_framing(db, actor, code, {
        "question_type": "spatial", "population": "Livestock in Punjab", "outcome": "Reported outbreaks",
        "outcome_measurement": "Outbreaks confirmed by the district laboratory", "measure": "spatial_cluster",
        "design": "records_analysis", "unit": "record"})


@pytest.fixture
def world(db, me, claude):
    """Five topics in five promising cells, all gated, scored and reviewed, with costs and evidence."""
    set_setting(db, me, "simulation", {"runs": 2000, "weight_jitter": 0.3, "seed": 7,
                                       "score_spread": {"high": 0.5, "medium": 1.0, "low": 1.5}})
    for c in CELLS:
        update_cell(db, me.with_(reason="setup"), c, status="promising")
    add_papers(db, claude, [
        {"title": "Systematic review of zoonoses in South Asia", "doi": "10.5555/w.1", "year": 2024,
         "evidence_type": "systematic_review", "stated_gaps": ["No spatial risk maps for Punjab"]},
        {"title": "Cross-sectional study of livestock disease in Punjab", "doi": "10.5555/w.2", "year": 2023},
        {"title": "Older survey of animal health in Sindh", "doi": "10.5555/w.3", "year": 2012},
    ])
    codes = []
    for i, cell in enumerate(CELLS):
        code = add_topic(db, claude, {"cell": cell, "title": f"Spatial risk study number {i + 1}", "pathogen": f"agent {i}",
                                      "route": "data" if i % 2 else "field", "sample_availability": "easy",
                                      "duration_months": 6 + i})
        frame(db, claude, code)
        set_cost_breakdown(db, me, code, [{"category": "tests", "description": "Tests", "quantity": 100,
                                           "unit_cost_low_pkr": 300 + 100 * i, "unit_cost_high_pkr": 500 + 100 * i}])
        for check in ("samples", "tests", "ethics", "timeline"):
            set_gate_result(db, claude, code, check, "pass", "Checked")
        base = 2.5 + 0.5 * i
        propose_scores(db, claude, code, [{"criterion": k, "value": min(5, base), "rubric_anchor": 3, "justification": "x",
                                           "evidence": ["P-0001", "P-0002"]} for k in CRITERIA])
        for k in CRITERIA:
            review_score(db, me, code, k, accept=True)
        set_score(db, me, code, {"criterion": "interest", "value": 4, "justification": "Interested"})
        link_evidence(db, claude, ["P-0001"], "names_gap", topic=code, gap="G-0001")
        log_search(db, claude, {"tool": "OpenAlex", "query": f"q{i}", "topic": code, "is_disconfirmation": True})
        codes.append(code)
    return codes


def test_ranking_on_the_database(world, db):
    r = ranking.compute(db)
    assert [x["code"] for x in r["ranked"]][:3] == ["T-005", "T-004", "T-003"]
    assert r["not_ranked"] == [] and len(r["finalists"]) == 5
    assert r["final_three"]["ready"]
    report = r["final_three"]["report"]
    assert {p["slot"] for p in report} == {"safe", "ambitious", "balanced"}
    top = next(p for p in report if p["code"] == "T-005")
    assert any("simulated weightings" in w for w in top["why"])
    assert any("Fills a gap named by 1 paper" in w for w in top["why"])
    assert top["key_papers"][0]["role"] == "names_gap"
    assert top["questions_for_supervisor"] and any("budget ceiling" in q for q in top["questions_for_supervisor"])
    assert top["what_would_change_it"]


def test_evidence_and_review_drive_confidence(world, db):
    block = ranking.topic_confidence_block(db, "T-005")
    # SR 2 + primary 1 = 3 points, reviewed -> medium; interest is your own -> high
    assert block["by_criterion"]["edge"]["level"] == "medium"
    assert block["by_criterion"]["interest"]["level"] == "high"
    assert get_topic(db, "T-005")["confidence"]["label"] == "medium"


def test_unreviewed_scores_block_the_final_three(world, db, claude):
    for code in ("T-003", "T-004", "T-005"):
        propose_scores(db, claude, code, [])   # nothing
    # A new Claude proposal on a reviewed score is only a suggestion, so make one unreviewed score instead:
    db.execute("UPDATE scores SET status = 'unreviewed' WHERE criterion_key = 'edge' AND status = 'reviewed'")
    r = ranking.compute(db)
    assert r["finalists"] == [] and not r["final_three"]["ready"]
    assert "waiting for your review" in r["final_three"]["reasons"][-1]


def test_the_topic_page_lists_only_what_the_engine_waits_for(world, db, me):
    def blocking(code):
        r = ranking.compute(db)
        out = get_topic(db, code)["blocking"]
        assert (out == []) == (code in [x["code"] for x in r["ranked"]])
        return out
    db.execute("DELETE FROM searches WHERE topic_id = (SELECT id FROM topics WHERE code = 'T-001')")
    log_search(db, me, {"tool": "OpenAlex", "query": "another topic", "topic": "T-002"})
    assert get_topic(db, "T-001")["disconfirmation_searches"] == 0 and blocking("T-001") == []
    set_framing(db, me, "T-002", {"design": ""})
    assert blocking("T-002") == ["framing"]
    set_gate_result(db, me, "T-003", "ethics", "unknown", "Not asked yet")
    assert blocking("T-003") == ["gate"]
    update_criterion(db, me, "novelty", floor=3)
    assert blocking("T-001") == ["minimum"]
    code = add_topic(db, me, {"cell": "GI-I", "title": "A topic with nothing filled in"})
    assert blocking(code) == ["gate", "framing", "scores"]
    set_setting(db, me, "research_rules", {"require_framing": False})
    assert blocking("T-002") == []


def test_a_framed_topic_shows_its_question_even_when_nobody_typed_one(world, db, me):
    written = get_topic(db, "T-001")["question"]
    assert get_topic(db, "T-001")["research_question"] is None
    assert "Livestock in Punjab" in written and "Reported outbreaks" in written
    assert next(t for t in decision(db, ["T-001"])["topics"])["question"] == written
    assert {p["research_question"] for p in ranking.compute(db)["final_three"]["report"]} == {written}
    update_topic(db, me, "T-001", {"research_question": "Where do outbreaks cluster?"})
    assert get_topic(db, "T-001")["question"] == "Where do outbreaks cluster?"
    assert get_topic(db, add_topic(db, me, {"cell": "GI-I", "title": "A topic with nothing filled in"}))["question"] is None


def test_dropped_topics_are_left_out(world, db, claude):
    update_topic(db, claude.with_(reason="Prior work found"), "T-005", {"status": "dropped"})
    r = ranking.compute(db)
    assert "T-005" not in [x["code"] for x in r["ranked"]]
    assert r["dropped"] == [{"code": "T-005", "title": "Spatial risk study number 5"}]


def test_your_judgements(world, db, me, claude):
    with pytest.raises(RuleViolation):
        ranking.set_comparison(db, claude, "T-001", "T-002", 1)
    with pytest.raises(RuleViolation):
        ranking.set_comparison(db, me, "T-001", "T-001", 1)
    fin = ranking.compute(db)["finalists"]
    for i, a in enumerate(fin):
        for b in fin[i + 1:]:
            ranking.set_comparison(db, me, b, a, 1 if a == "T-005" else 0)   # stored as b-vs-a; prefers T-005 only when b is T-005
    ranking.set_comparison(db, me, "T-001", "T-005", 2)                      # latest judgement wins: strongly T-001
    r = ranking.compute(db)
    assert r["judgement"]["complete"]
    assert r["judgement"]["priorities"]["T-001"] == max(r["judgement"]["priorities"].values())
    assert r["final_three"]["uses_your_judgement"]


def test_snapshots(world, db, me):
    snap = ranking.save_snapshot(db, me, "Before meeting the supervisor")
    runs = ranking.list_snapshots(db)
    assert runs[0]["id"] == snap["id"] and runs[0]["label"] == "Before meeting the supervisor"
    assert runs[0]["top"][0] == "T-005" and len(runs[0]["final_three"]) == 3
    assert ranking.save_snapshot(db, me)["inputs_hash"] == snap["inputs_hash"]      # same data, same hash


def test_empty_database_is_not_ready(db):
    r = ranking.compute(db)
    assert r["ranked"] == [] and not r["final_three"]["ready"]


def test_ranking_is_cached_until_the_data_changes(world, db, me, monkeypatch):
    calls = []
    real = ranking._compute
    monkeypatch.setattr(ranking, "_compute", lambda conn, report: calls.append(report) or real(conn, report=report))
    ranking._CACHE.clear()
    a = ranking.compute(db)
    b = ranking.compute(db)
    assert len(calls) == 1 and a == b
    a["ranked"].clear()                                    # callers get copies, never the cached object
    assert ranking.compute(db)["ranked"]
    ranking.set_comparison(db, me, "T-001", "T-002", 1)    # any write invalidates
    ranking.compute(db)
    assert len(calls) == 2


# ------------------------------------------------------------------ provisional ranking through the app (2026-12-04)
def test_over_budget_topic_ranks_provisionally_while_the_budget_is_provisional(promising, me, claude):
    from thesis_studio.services.settings import set_setting
    from thesis_studio.services.topics import add_topic, set_cost_breakdown
    code = add_topic(promising, claude, {"cell": "GI-I", "title": "Costly topic"})
    set_cost_breakdown(promising, claude, code, [{"category": "tests", "description": "Sequencing", "quantity": 1,
                                                  "unit_cost_low_pkr": 215_446}])
    r = ranking.compute(promising)
    row = next(x for x in r["provisional"] if x["code"] == code)
    assert "gate checks still open" in row["blocking"] and not any(x["code"] == code for x in r["not_ranked"])
    assert code not in r["finalists"]
    set_setting(promising, me, "budget", {"amount_pkr": 150_000, "provisional": False, "note": "confirmed"})
    r = ranking.compute(promising)
    assert "failed the feasibility gate" in next(x for x in r["not_ranked"] if x["code"] == code)["reasons"]
    assert not any(x["code"] == code for x in r["provisional"])
