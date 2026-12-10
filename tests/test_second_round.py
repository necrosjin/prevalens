"""Second round: impact replaces vet appeal, gap types, opportunities and funding, the outputs plan."""
from __future__ import annotations

import pytest

from thesis_studio.services import opportunities as O
from thesis_studio.services import outputs as OUT
from thesis_studio.services.audit import history
from thesis_studio.services.cards import get_status, get_topic
from thesis_studio.services.common import RuleViolation
from thesis_studio.services.extraction import evidence_map
from thesis_studio.services.papers import add_gap, add_papers, get_paper, gap_summary, set_gap_type
from thesis_studio.services.settings import active_weight_set, get_criteria
from thesis_studio.services.topics import add_topic, set_cost_breakdown
from thesis_studio.services.upgrades import replace_vet_appeal


@pytest.fixture
def topic(promising, claude):
    return add_topic(promising, claude, {"cell": "GI-I", "title": "Salmonella in live-bird markets"})


def _cost(db, actor, code, high_each):
    return set_cost_breakdown(db, actor, code, [
        {"category": "tests", "description": "PCR", "quantity": 100, "unit_cost_low_pkr": high_each,
         "unit_cost_high_pkr": high_each}])


# ------------------------------------------------------------------ impact
def test_hub_import_has_impact_with_vet_appeals_weight(db):
    keys = [c["key"] for c in get_criteria(db)]
    assert "impact" in keys and "vet_appeal" not in keys
    assert active_weight_set(db)["weights"]["impact"] == 10


def test_old_database_upgrade_replaces_vet_appeal(db):
    from thesis_studio.services.seed import VET_APPEAL
    from thesis_studio.services.common import dumps
    # put the database back to how it was before the second round
    db.execute("""INSERT INTO criteria (key, label, description, kind, scored_by, floor, rubric, sort_order, active)
                  VALUES ('vet_appeal', ?, ?, 'judged', 'anyone', NULL, ?, 6, 1)""",
               (VET_APPEAL["label"], VET_APPEAL["description"], dumps(VET_APPEAL["rubric"])))
    db.execute("UPDATE criterion_weights SET criterion_key = 'vet_appeal' WHERE criterion_key = 'impact'")
    db.execute("DELETE FROM criteria WHERE key = 'impact'")
    assert replace_vet_appeal(db) is True
    crit = {c["key"]: c for c in get_criteria(db, active_only=False)}
    assert crit["impact"]["active"] and not crit["vet_appeal"]["active"]
    assert active_weight_set(db)["weights"]["impact"] == 10 and "vet_appeal" not in active_weight_set(db)["weights"]
    assert history(db, entity="criterion")[0]["after"]["replaces"] == "vet_appeal"
    assert replace_vet_appeal(db) is False


# ------------------------------------------------------------------ gap types
def test_gap_types(db, me, claude):
    res = add_papers(db, claude, [{"title": "Salmonella in poultry", "doi": "10.1234/x.1", "year": 2023,
                                   "stated_gaps": ["[methodological] Only culture was used", "No data from rural markets"]}])
    paper = res[0]["code"]
    gaps = get_paper(db, paper)["gaps"]
    assert [(g["text"], g["gap_type"]) for g in gaps] == [("Only culture was used", "methodological"),
                                                           ("No data from rural markets", None)]
    set_gap_type(db, me, gaps[1]["code"], "Population gap")
    code = add_gap(db, claude, paper, "Results disagree between studies", gap_type="evidence")
    with pytest.raises(RuleViolation):
        add_gap(db, claude, paper, "Something else", gap_type="vague")
    summary = gap_summary(db)
    assert summary["by_type"]["population"] == 1 and summary["by_type"]["evidence"] == 1 and summary["total"] == 3
    assert evidence_map(db)["gaps"]["total"] == 3
    assert history(db, entity="gap", entity_id=code)[0]["after"]["gap_type"] == "evidence"


# ------------------------------------------------------------------ opportunities
def test_opportunity_rules_for_claude(db, claude, me, topic):
    with pytest.raises(RuleViolation, match="link"):
        O.add_opportunity(db, claude, {"title": "Small research grant", "amount_pkr": 50000})
    code = O.add_opportunity(db, claude, {"title": "Small research grant", "amount_pkr": 50000, "deadline": "2027-01-15",
                                          "url": "https://example.org/grant"}, topics=[topic])
    with pytest.raises(RuleViolation, match="Only the student"):
        O.update_opportunity(db, claude, code, {"status": "secured"})
    with pytest.raises(RuleViolation):
        O.update_opportunity(db, me, code, {"deadline": "15/01/2027"})
    O.update_opportunity(db, claude, code, {"status": "preparing"})
    assert O.list_opportunities(db, topic=topic)[0]["topics"] == [topic]


def test_secured_funding_raises_the_topics_budget(db, me, claude, topic):
    from thesis_studio.services.settings import set_setting
    # A firm budget, so over-budget is a real fail (a provisional one gives unknown).
    set_setting(db, me, "budget", {"amount_pkr": 150000, "provisional": False, "note": "confirmed"})
    _cost(db, claude, topic, 2000)            # 200,000 against the budget of 150,000
    gate = lambda: next(c for c in get_topic(db, topic)["gate"]["checks"] if c["key"] == "budget")
    assert gate()["result"] == "fail"
    code = O.add_opportunity(db, me, {"title": "Department grant", "amount_pkr": 60000}, topics=[topic])
    assert gate()["result"] == "fail"         # not secured yet
    O.update_opportunity(db, me, code, {"status": "secured"})
    g = gate()
    assert g["result"] == "pass" and "PKR 60,000 of secured funding" in g["justification"]
    assert get_topic(db, topic)["budget"] == {"applies": True, "base": 150000, "secured": 60000, "total": 210000}


def test_deadlines_on_the_overview(db, me):
    O.add_opportunity(db, me, {"title": "Conference abstract", "kind": "conference", "deadline": "2026-12-20"})
    O.add_opportunity(db, me, {"title": "Far away", "deadline": "2028-01-01"})
    soon = O.upcoming_deadlines(db, today="2026-11-29")
    assert [d["title"] for d in soon] == ["Conference abstract"] and soon[0]["days_left"] == 21
    assert "deadlines" in get_status(db)


# ------------------------------------------------------------------ outputs plan
def test_outputs_plan(db, me, claude, topic):
    out = OUT.set_outputs(db, claude, topic, [
        {"kind": "paper", "title": "Prevalence and resistance of Salmonella in markets", "target": "a One Health journal"},
        {"kind": "dataset", "title": "Isolate data", "due": "month 12"}])
    assert [o["kind_label"] for o in out] == ["Research paper", "Dataset"]
    with pytest.raises(RuleViolation):
        OUT.set_outputs(db, me, topic, [{"kind": "tweet", "title": "x"}])
    assert len(get_topic(db, topic)["outputs"]) == 2
    assert history(db, entity="outputs_plan")[0]["after"]["outputs"][1]["title"] == "Isolate data"
