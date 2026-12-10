"""Topics (cell rule, status rules, cost, gate) and the score review lifecycle."""
import pytest

from thesis_studio.services.audit import history
from thesis_studio.services.cards import get_status, get_topic, list_topics
from thesis_studio.services.common import RuleViolation
from thesis_studio.services.framework import update_cell
from thesis_studio.services.papers import add_papers
from thesis_studio.services.scoring import pending_reviews, propose_scores, review_score, set_score
from thesis_studio.services.settings import create_weight_set, set_setting
from thesis_studio.services.topics import add_topic, set_cost_breakdown, set_gate_result, update_topic

TOPIC = {"cell": "GI-I", "title": "Spatial risk of Salmonella in live-bird markets of Multan",
         "research_question": "Which markets carry the highest Salmonella risk?", "pathogen": "Salmonella",
         "study_design": "Cross-sectional with spatial analysis", "route": "field"}


def _scores(papers):
    return [
        {"criterion": "novelty", "value": 4, "justification": "No spatial work in Multan markets.",
         "rubric_anchor": 3, "evidence": papers},
        {"criterion": "publishability", "value": 3, "justification": "Fits One Health journals.",
         "rubric_anchor": 3, "evidence": papers},
        {"criterion": "supervisor_fit", "value": 5, "justification": "The supervisor works on foodborne disease.",
         "rubric_anchor": 5, "evidence": papers},
        {"criterion": "phd_fit", "value": 2, "justification": "Loose match.", "rubric_anchor": 1, "evidence": papers},
        {"criterion": "edge", "value": 4, "justification": "Kernel density and clustering.",
         "rubric_anchor": 3, "evidence": papers},
        {"criterion": "impact", "value": 3, "justification": "Poultry markets.", "rubric_anchor": 3,
         "evidence": papers},
    ]


@pytest.fixture
def topic(promising, claude):
    r = add_papers(promising, claude, [{"title": "Salmonella in poultry meat sold in Multan", "doi": "10.1000/sal"}])
    assert r[0]["status"] == "created"
    return add_topic(promising, claude, TOPIC)


# ------------------------------------------------------------------ cell rule and status
def test_topics_only_in_promising_cells(db, claude, me):
    with pytest.raises(RuleViolation, match="promising anchor"):
        add_topic(db, claude, TOPIC)
    with pytest.raises(RuleViolation, match="override"):
        add_topic(db, me, TOPIC)                       # you need a reason to override
    assert add_topic(db, me.with_(reason="Supervisor suggested it"), TOPIC) == "T-001"
    assert history(db, entity="topic", entity_id="T-001")[0]["reason"] == "Supervisor suggested it"


def test_claude_cannot_override_the_cell_rule(db, claude):
    with pytest.raises(RuleViolation):
        add_topic(db, claude.with_(reason="I think it's fine"), TOPIC)


def test_cell_status_change_needs_a_reason(db, me):
    with pytest.raises(RuleViolation, match="reason"):
        update_cell(db, me, "RESP-S", status="promising")
    update_cell(db, me.with_(reason="H5N1 records available"), "RESP-S", status="promising",
                burden_note="Outbreaks 2022-2024")
    h = history(db, entity="cell", entity_id="RESP-S")[0]
    assert h["before"]["status"] == "to_verify" and h["after"]["status"] == "promising"


def test_status_rules(topic, promising, claude, me):
    with pytest.raises(RuleViolation, match="the student's call"):
        update_topic(promising, claude, topic, {"status": "chosen"})
    with pytest.raises(RuleViolation, match="reason"):
        update_topic(promising, claude, topic, {"status": "dropped"})
    update_topic(promising, claude.with_(reason="Prior work found"), topic, {"status": "dropped"})
    update_topic(promising, me, topic, {"status": "shortlisted"})
    assert get_topic(promising, topic)["status"] == "shortlisted"


def test_moving_a_topic_obeys_the_cell_rule(topic, promising, claude):
    with pytest.raises(RuleViolation):
        update_topic(promising, claude, topic, {"cell": "RESP-S"})
    update_topic(promising, claude, topic, {"cell": "VECT-I"})
    assert get_topic(promising, topic)["cell"]["code"] == "VECT-I"


def test_topic_validation(promising, claude):
    with pytest.raises(RuleViolation):
        add_topic(promising, claude, {**TOPIC, "route": "spaceship"})
    with pytest.raises(RuleViolation):
        add_topic(promising, claude, {**TOPIC, "cost_low_pkr": 200, "cost_high_pkr": 100})


# ------------------------------------------------------------------ cost and gate
def test_cost_breakdown_and_budget_gate(topic, promising, claude):
    cost = set_cost_breakdown(promising, claude, topic, [
        {"category": "samples", "description": "Swabs", "quantity": 200, "unit_cost_low_pkr": 150,
         "unit_cost_high_pkr": 250},
        {"category": "tests", "description": "Culture", "quantity": 200, "unit_cost_low_pkr": 300,
         "unit_cost_high_pkr": 450, "source": "University microbiology lab", "is_quote": True},
    ])
    assert cost["low_pkr"] == 90_000 and cost["high_pkr"] == 140_000
    assert cost["band"] == "Low"
    t = get_topic(promising, topic)
    budget_check = next(c for c in t["gate"]["checks"] if c["key"] == "budget")
    assert budget_check["result"] == "pass" and "provisional" in budget_check["justification"]
    set_cost_breakdown(promising, claude, topic, [
        {"category": "tests", "description": "PCR", "quantity": 200, "unit_cost_low_pkr": 700,
         "unit_cost_high_pkr": 900}])
    t = get_topic(promising, topic)
    assert next(c for c in t["gate"]["checks"] if c["key"] == "budget")["result"] == "unknown"  # 140k–180k
    assert t["cost"]["band"] == "Low–Medium"


def test_gate_overall(topic, promising, claude):
    set_cost_breakdown(promising, claude, topic, [
        {"category": "samples", "description": "All", "unit_cost_low_pkr": 50_000, "unit_cost_high_pkr": 90_000}])
    assert get_topic(promising, topic)["gate"]["overall"] == "pending"
    for check in ("samples", "tests", "ethics"):
        set_gate_result(promising, claude, topic, check, "pass", "Checked.")
    assert get_topic(promising, topic)["gate"]["overall"] == "pending"    # timeline not assessed
    set_gate_result(promising, claude, topic, "timeline", "unknown", "Depends on market access.")
    assert get_topic(promising, topic)["gate"]["overall"] == "pending"    # unknown is not a pass
    set_gate_result(promising, claude, topic, "timeline", "pass", "Six months of sampling is enough.")
    assert get_topic(promising, topic)["gate"]["overall"] == "pass"
    set_gate_result(promising, claude, topic, "ethics", "fail", "Market owners refuse.")
    assert get_topic(promising, topic)["gate"]["overall"] == "fail"


def test_gate_rules(topic, promising, claude):
    with pytest.raises(RuleViolation, match="justification"):
        set_gate_result(promising, claude, topic, "samples", "pass", "  ")
    with pytest.raises(RuleViolation, match="computed"):
        set_gate_result(promising, claude, topic, "budget", "pass", "Cheap enough")
    with pytest.raises(RuleViolation):
        set_gate_result(promising, claude, topic, "samples", "maybe", "Hmm")


# ------------------------------------------------------------------ scores
def test_claude_score_rules(topic, promising, claude):
    r = propose_scores(promising, claude, topic, [
        {"criterion": "interest", "value": 5, "justification": "Sounds fun", "rubric_anchor": 5,
         "evidence": ["P-0001"]},
        {"criterion": "novelty", "value": 4, "justification": "New", "rubric_anchor": 3},
        {"criterion": "novelty", "value": 4, "justification": "New", "evidence": ["P-0001"]},
        {"criterion": "novelty", "value": 3.3, "justification": "New", "rubric_anchor": 3, "evidence": ["P-0001"]},
        {"criterion": "novelty", "value": 4, "justification": "New", "rubric_anchor": 3, "evidence": ["P-9999"]},
    ])
    assert [x["status"] for x in r] == ["error"] * 5
    assert "the student only" in r[0]["message"]
    assert "evidence" in r[1]["message"]
    assert "rubric" in r[2]["message"]
    assert "0.5" in r[3]["message"]
    assert "P-9999" in r[4]["message"]


def test_claude_scores_count_but_are_unreviewed(topic, promising, claude, me):
    r = propose_scores(promising, claude, topic, _scores(["P-0001"]))
    assert {x["status"] for x in r} == {"unreviewed"}
    t = get_topic(promising, topic)
    assert t["scores"]["point_score"] is None and t["scores"]["missing"] == ["interest"]
    set_score(promising, me, topic, {"criterion": "interest", "value": 5, "justification": "I love GIS work."})
    t = get_topic(promising, topic)
    # 20*4/5 + 15*3/5 + 15*5/5 + 10*2/5 + 15*4/5 + 15*5/5 + 10*3/5 = 77
    assert t["scores"]["point_score"] == pytest.approx(77.0)
    assert set(t["scores"]["unreviewed"]) == {"novelty", "publishability", "supervisor_fit", "phd_fit", "edge",
                                              "impact"}
    assert len(pending_reviews(promising)) == 6
    # cited papers are linked to the topic as evidence
    assert any(e["code"] == "P-0001" for e in t["evidence"])


def test_your_reviewed_score_is_never_overwritten(topic, promising, claude, me):
    set_score(promising, me, topic, {"criterion": "novelty", "value": 2, "justification": "Seen similar work."})
    r = propose_scores(promising, claude, topic, [_scores(["P-0001"])[0]])
    assert r[0]["status"] == "suggested"
    row = next(c for c in get_topic(promising, topic)["scores"]["criteria"] if c["key"] == "novelty")
    assert row["value"] == 2 and row["status"] == "reviewed" and row["suggestion"]["value"] == 4
    review_score(promising, me, topic, "novelty", accept=True)
    row = next(c for c in get_topic(promising, topic)["scores"]["criteria"] if c["key"] == "novelty")
    assert row["value"] == 4 and row["status"] == "reviewed" and row["suggestion"] is None
    old = promising.execute("SELECT status FROM scores WHERE value = 2").fetchone()["status"]
    assert old == "superseded"


def test_rejecting_a_suggestion_keeps_your_score(topic, promising, claude, me):
    set_score(promising, me, topic, {"criterion": "novelty", "value": 2, "justification": "Seen similar work."})
    propose_scores(promising, claude, topic, [_scores(["P-0001"])[0]])
    review_score(promising, me, topic, "novelty", accept=False)
    row = next(c for c in get_topic(promising, topic)["scores"]["criteria"] if c["key"] == "novelty")
    assert row["value"] == 2 and row["suggestion"] is None


def test_rejecting_the_only_score_leaves_it_unscored(topic, promising, claude, me):
    propose_scores(promising, claude, topic, _scores(["P-0001"]))
    set_score(promising, me, topic, {"criterion": "interest", "value": 4, "justification": "Yes."})
    assert get_topic(promising, topic)["scores"]["point_score"] is not None
    review_score(promising, me, topic, "edge", accept=False)
    t = get_topic(promising, topic)
    assert t["scores"]["point_score"] is None and t["scores"]["missing"] == ["edge"]


def test_new_claude_proposal_replaces_unreviewed_one(topic, promising, claude):
    propose_scores(promising, claude, topic, [_scores(["P-0001"])[0]])
    propose_scores(promising, claude, topic, [{**_scores(["P-0001"])[0], "value": 2.5}])
    statuses = [r["status"] for r in promising.execute(
        "SELECT status FROM scores WHERE criterion_key = 'novelty' ORDER BY id")]
    assert statuses == ["superseded", "unreviewed"]


def test_only_you_review(topic, promising, claude):
    propose_scores(promising, claude, topic, [_scores(["P-0001"])[0]])
    with pytest.raises(RuleViolation):
        review_score(promising, claude, topic, "novelty", accept=True)
    with pytest.raises(RuleViolation):
        set_score(promising, claude, topic, {"criterion": "novelty", "value": 5, "justification": "x"})


def test_list_topics_and_status(topic, promising, claude, me):
    propose_scores(promising, claude, topic, _scores(["P-0001"]))
    set_score(promising, me, topic, {"criterion": "interest", "value": 5, "justification": "Yes."})
    rows = list_topics(promising)
    assert rows[0]["code"] == topic and rows[0]["point_score"] == pytest.approx(77.0)
    assert rows[0]["awaiting_review"] == 6
    s = get_status(promising)
    assert s["counts"]["topics"] == 1 and s["needs_attention"]["scores_awaiting_review"] == 6
    assert s["leaders_by_point_score"] == []     # gate not passed yet: no leaders


# ------------------------------------------------------------------ settings belong to you
def test_claude_cannot_change_the_rules(db, claude, me):
    with pytest.raises(RuleViolation):
        set_setting(db, claude, "budget", {"amount_pkr": 10_000_000})
    with pytest.raises(RuleViolation):
        create_weight_set(db, claude, "Claude's weights", {"novelty": 100})
    set_setting(db, me, "budget", {"amount_pkr": 200_000, "provisional": False})
    assert history(db, entity="setting", entity_id="budget")[0]["actor"] == "me"


def test_ranking_settings_are_validated(db, me):
    from thesis_studio.services.settings import get_setting
    set_setting(db, me, "simulation", {"runs": "5000", "weight_jitter": 0.2, "seed": 1,
                                       "score_spread": {"high": 0.4, "medium": 0.9, "low": 1.2}})
    assert get_setting(db, "simulation")["runs"] == 5000
    for bad in ({"runs": 10, "weight_jitter": 0.2, "seed": 1, "score_spread": {"high": 1, "medium": 1, "low": 1}},
                {"runs": 5000, "weight_jitter": "lots", "seed": 1, "score_spread": {}}):
        with pytest.raises(RuleViolation):
            set_setting(db, me, "simulation", bad)
    with pytest.raises(RuleViolation, match="Minimum finalists"):
        set_setting(db, me, "judgement", {"model_share": 0.6, "finalists_min": 9, "finalists_max": 4})
    with pytest.raises(RuleViolation, match="Medium confidence"):
        set_setting(db, me, "confidence", {"high_min_points": 2, "medium_min_points": 3})


def test_cost_bands_must_be_contiguous(db, me):
    from thesis_studio.services.settings import cost_band, get_setting
    set_setting(db, me, "cost_bands", [{"band": "Low", "max_pkr": 100_000}, {"band": "Medium", "max_pkr": 400_000},
                                       {"band": "High", "max_pkr": 1}])
    bands = get_setting(db, "cost_bands")
    assert bands[1] == {"band": "Medium", "min_pkr": 100_000, "max_pkr": 400_000} and bands[2]["max_pkr"] is None
    assert cost_band(db, 120_000) == "Medium" and cost_band(db, 900_000) == "High"
    with pytest.raises(RuleViolation, match="go up"):
        set_setting(db, me, "cost_bands", [{"band": "Low", "max_pkr": 100_000}, {"band": "Mid", "max_pkr": 50_000},
                                           {"band": "High"}])
