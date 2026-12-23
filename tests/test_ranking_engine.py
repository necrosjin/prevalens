"""The ranking engine. These are the properties the ranking must never break."""
import random
import time

import numpy as np
import pytest

from thesis_studio.ranking.ahp import judge, priorities
from thesis_studio.ranking.confidence import evidence_points, score_confidence, topic_confidence
from thesis_studio.ranking.engine import eligibility, rank
from thesis_studio.ranking.model import EvidenceItem, Params, ScoreInput, TopicInput
from thesis_studio.ranking.novelty import GapMetrics, novelty_signal, saturation
from thesis_studio.ranking.portfolio import Candidate, pick_three, risk_index
from thesis_studio.ranking.tipping import score_tipping, weight_tipping

W = {"novelty": 20, "publishability": 15, "supervisor_fit": 15, "phd_fit": 10, "edge": 15, "interest": 15, "impact": 10}
STRONG = (EvidenceItem("systematic_review", 2024), EvidenceItem("primary", 2023), EvidenceItem("primary", 2022))
FAST = dict(runs=2000)


def scores(values, reviewed=True, evidence=STRONG):
    if isinstance(values, (int, float)):
        values = {k: values for k in W}
    return {k: ScoreInput(v, reviewed=reviewed, self_scored=(k == "interest"), evidence=evidence) for k, v in values.items()}


def topic(code, values, gate="pass", **kw):
    kw.setdefault("cell", f"CELL-{code}")
    kw.setdefault("pathogen", f"pathogen {code}")
    kw.setdefault("disconfirmation_searches", 1)
    reviewed = kw.pop("reviewed", True)
    evidence = kw.pop("evidence", STRONG)
    return TopicInput(code=code, title=code, gate=gate, scores=scores(values, reviewed, evidence), **kw)


def params(**kw):
    base = dict(weights=W, floors={"interest": 2, "publishability": 2}, budget_pkr=150_000, **FAST)
    base.update(kw)
    return Params(**base)


def by_code(result):
    return {r["code"]: r for r in result["ranked"]}


# ------------------------------------------------------------------ eligibility
def test_gate_failure_never_ranks_even_with_perfect_scores():
    r = rank([topic("T-001", 5, gate="fail"), topic("T-002", 1), topic("T-003", 2), topic("T-004", 3)], params())
    assert "T-001" not in by_code(r)
    assert next(x for x in r["not_ranked"] if x["code"] == "T-001")["reasons"] == ["failed the feasibility gate"]
    assert "T-001" not in [p["code"] for p in r["final_three"]["picks"]]


def test_pending_gate_never_ranks():
    r = rank([topic("T-001", 5, gate="pending"), topic("T-002", 3)], params())
    assert list(by_code(r)) == ["T-002"]


def test_missing_score_is_never_zero():
    values = {k: 5 for k in W if k != "edge"}
    t = TopicInput(code="T-001", gate="pass", scores=scores(values))
    assert eligibility(t, params()) == ["not scored: edge"]


def test_minimum_scores():
    t = topic("T-001", {**{k: 5 for k in W}, "interest": 1.5})
    assert eligibility(t, params()) == ["interest 1.5 is below the minimum 2"]


# ------------------------------------------------------------------ determinism and invariance
def _field(r, f):
    return {x["code"]: x[f] for x in r["ranked"]}


def test_same_seed_same_result():
    ts = [topic(f"T-{i:03d}", 2 + i * 0.25) for i in range(1, 9)]
    a, b = rank(ts, params()), rank(ts, params())
    assert _field(a, "p_top") == _field(b, "p_top") and _field(a, "expected_score") == _field(b, "expected_score")


def test_order_of_topics_does_not_matter():
    ts = [topic(f"T-{i:03d}", 2 + i * 0.25) for i in range(1, 9)]
    shuffled = ts[:]
    random.Random(4).shuffle(shuffled)
    a, b = rank(ts, params()), rank(shuffled, params())
    assert _field(a, "p_top") == _field(b, "p_top")
    assert [x["code"] for x in a["ranked"]] == [x["code"] for x in b["ranked"]]


def test_scaling_all_weights_changes_nothing():
    ts = [topic(f"T-{i:03d}", 2 + i * 0.25) for i in range(1, 9)]
    a = rank(ts, params())
    b = rank(ts, params(weights={k: v * 7 for k, v in W.items()}))
    assert _field(a, "expected_score") == pytest.approx(_field(b, "expected_score"))
    assert _field(a, "p_top") == _field(b, "p_top")


def test_without_uncertainty_the_simulation_equals_the_weighted_score():
    ts = [topic(f"T-{i:03d}", 1 + i * 0.5) for i in range(1, 7)]
    r = rank(ts, params(weight_jitter=0.0, spread={"high": 0, "medium": 0, "low": 0}))
    for x in r["ranked"]:
        assert x["expected_score"] == pytest.approx(x["point_score"])
        assert x["p_top"] == (1.0 if x["code"] in ("T-006", "T-005", "T-004") else 0.0)


# ------------------------------------------------------------------ monotonicity and dominance
@pytest.mark.parametrize("criterion", list(W))
def test_raising_a_score_never_hurts(criterion):
    base = {k: 3 for k in W}
    others = [topic(f"T-{i:03d}", 2.5 + i * 0.3) for i in range(2, 8)]
    before = by_code(rank([topic("T-001", base)] + others, params()))["T-001"]
    after = by_code(rank([topic("T-001", {**base, criterion: 4})] + others, params()))["T-001"]
    assert after["point_score"] > before["point_score"]
    assert after["expected_score"] >= before["expected_score"]
    assert after["p_top"] >= before["p_top"]


def test_a_dominating_topic_ranks_higher():
    a = topic("T-001", {**{k: 3 for k in W}, "edge": 4})
    b = topic("T-002", {k: 3 for k in W})
    others = [topic(f"T-{i:03d}", 3) for i in range(3, 7)]
    r = by_code(rank([a, b] + others, params(runs=10_000)))
    assert r["T-001"]["point_score"] > r["T-002"]["point_score"]
    assert r["T-001"]["expected_score"] > r["T-002"]["expected_score"]
    assert r["T-001"]["p_top"] >= r["T-002"]["p_top"]


def test_thin_evidence_widens_the_uncertainty():
    thin = topic("T-001", 3.5, reviewed=False, evidence=(EvidenceItem("preprint", 2025),))
    solid = topic("T-002", 3.5)
    r = by_code(rank([thin, solid, topic("T-003", 3), topic("T-004", 3.2)], params(runs=10_000)))
    assert r["T-001"]["confidence"]["label"] == "low" and r["T-002"]["confidence"]["label"] == "high"
    width = lambda x: x["score_p95"] - x["score_p05"]
    assert width(r["T-001"]) > 1.5 * width(r["T-002"])


# ------------------------------------------------------------------ confidence
def test_evidence_points_by_type_and_age():
    p = params()
    items = [EvidenceItem("systematic_review", 2024), EvidenceItem("primary", 2018), EvidenceItem("preprint", 2025),
             EvidenceItem("grey", 2026)]
    # 2 + 1 x 0.6 (older than 5 years) + 0.5 + 0.3 = 3.4
    assert evidence_points(items, p) == pytest.approx(3.4)


def test_confidence_rules():
    p = params()
    t = topic("T-001", 3)
    strong = ScoreInput(4, reviewed=True, evidence=STRONG)                     # 4 points
    assert score_confidence("edge", strong, t, p)["level"] == "high"
    assert score_confidence("edge", ScoreInput(4, reviewed=False, evidence=STRONG), t, p)["level"] == "medium"
    assert score_confidence("edge", ScoreInput(4, reviewed=True), t, p)["level"] == "medium"   # your judgement, no papers
    assert score_confidence("edge", ScoreInput(4, evidence=(EvidenceItem("primary", 2024),)), t, p)["level"] == "low"
    assert score_confidence("interest", ScoreInput(5, self_scored=True), t, p)["level"] == "high"
    no_search = topic("T-002", 3, disconfirmation_searches=0)
    assert score_confidence("novelty", strong, no_search, p)["level"] == "medium"
    flagged = topic("T-003", 3, novelty_signal=1.0)
    assert score_confidence("novelty", strong, flagged, p)["level"] == "medium"     # 4 vs signal 1: dropped a level


def test_topic_confidence_is_weighted():
    levels = {k: "high" for k in W}
    assert topic_confidence(levels, W)["label"] == "high"
    levels["novelty"] = levels["edge"] = levels["publishability"] = "low"        # 50 of 100 weight low
    assert topic_confidence(levels, W) == {"label": "medium", "value": 0.5}


# ------------------------------------------------------------------ tipping points (hand calculated)
def test_tipping_points_hand_example():
    codes = ["P", "Q", "R", "S", "U"]
    values = np.array([[5, 0], [0, 5], [4, 4], [3, 3], [2, 2]], dtype=float)
    w = np.array([50.0, 50.0])
    # Scores at 50/50: R 80, S 60, P 50, Q 50 (tie goes to P), U 40. Top 3: R, S, P.
    wt = weight_tipping(codes, ["x", "y"], values, w)
    assert {"criterion": "y", "kind": "weight", "direction": "up", "current": 50.0, "threshold": 50.5,
            "effect": "enters the top"} in wt["Q"]
    assert any(t["criterion"] == "x" and t["direction"] == "down" and t["threshold"] == 49.5 for t in wt["Q"])
    st = score_tipping(codes, ["x", "y"], values, w)
    assert {"criterion": "x", "kind": "score", "current": 5.0, "threshold": 4.5, "effect": "leaves the top"} in st["P"]
    assert {"criterion": "x", "kind": "score", "current": 0.0, "threshold": 0.5, "effect": "enters the top"} in st["Q"]


def test_every_reported_tipping_point_really_flips():
    rng = np.random.default_rng(7)
    codes = [f"T{i}" for i in range(8)]
    values = rng.integers(0, 11, size=(8, 4)) / 2.0
    w = np.array([30.0, 30.0, 20.0, 20.0])

    def top3(v, wt):
        t = v @ (wt / wt.sum() * 100) / 5
        order = sorted(range(len(codes)), key=lambda i: (-t[i], codes[i]))
        return set(order[:3])

    now = top3(values, w)
    for code, tips in weight_tipping(codes, list("abcd"), values, w).items():
        i = codes.index(code)
        for tip in tips:
            j = "abcd".index(tip["criterion"])
            trial = w.copy()
            others = [x for x in range(4) if x != j]
            trial[others] = w[others] * (100 - tip["threshold"]) / w[others].sum()
            trial[j] = tip["threshold"]
            assert (i in top3(values, trial)) != (i in now)


# ------------------------------------------------------------------ your judgement (AHP)
def test_ahp_textbook_example():
    a = np.array([[1, 3, 5], [1 / 3, 1, 3], [1 / 5, 1 / 3, 1]])
    pr = priorities(a)
    assert pr["weights"] == pytest.approx([0.637, 0.258, 0.105], abs=0.001)
    assert pr["lambda_max"] == pytest.approx(3.0385, abs=0.001)
    assert pr["cr"] == pytest.approx(0.033, abs=0.002)


def test_ahp_consistent_and_contradictory():
    good = judge(["A", "B", "C"], {("A", "B"): 1, ("B", "C"): 1, ("A", "C"): 2})
    assert good["complete"] and good["consistent"]
    assert good["priorities"]["A"] > good["priorities"]["B"] > good["priorities"]["C"]
    cycle = judge(["A", "B", "C"], {("A", "B"): 2, ("B", "C"): 2, ("C", "A"): 2})
    assert cycle["cr"] > 0.10 and cycle["consistent"] is False
    flipped = judge(["A", "B", "C"], {("B", "A"): -1, ("C", "B"): -1, ("C", "A"): -2})
    assert flipped["priorities"] == pytest.approx(good["priorities"])
    partial = judge(["A", "B", "C"], {("A", "B"): 1})
    assert not partial["complete"] and partial["missing"] == [("A", "C"), ("B", "C")]


def test_your_judgement_can_lift_a_finalist():
    ts = [topic("T-001", 4.0), topic("T-002", 3.8), topic("T-003", 3.6), topic("T-004", 3.4)]
    model_only = rank(ts, params())
    prefs = {("T-004", "T-001"): 2, ("T-004", "T-002"): 2, ("T-004", "T-003"): 2,
             ("T-001", "T-002"): 0, ("T-001", "T-003"): 0, ("T-002", "T-003"): 0}
    with_me = rank(ts, params(), prefs)
    assert with_me["judgement"]["complete"]
    r = by_code(with_me)
    assert r["T-004"]["judgement_part"] == 1.0
    assert r["T-004"]["combined"] > by_code(model_only)["T-004"]["combined"]
    assert with_me["final_three"]["uses_your_judgement"]


# ------------------------------------------------------------------ the final three
def test_unreviewed_scores_keep_a_topic_out_of_the_final_three():
    ts = [topic("T-001", 5, reviewed=False), topic("T-002", 3), topic("T-003", 3.2), topic("T-004", 3.4)]
    r = rank(ts, params())
    assert by_code(r)["T-001"]["position"] == 1
    assert "T-001" not in r["finalists"]
    assert "T-001" not in [p["code"] for p in r["final_three"]["picks"]]


def test_final_three_never_share_a_cell_or_pathogen_when_avoidable():
    ts = [topic("T-001", 4.5, cell="GI-I"), topic("T-002", 4.4, cell="GI-I"), topic("T-003", 4.3, pathogen="Salmonella"),
          topic("T-004", 4.2, pathogen="salmonella "), topic("T-005", 3.0), topic("T-006", 2.8)]
    picks = rank(ts, params())["final_three"]["picks"]
    codes = [p["code"] for p in picks]
    assert len(codes) == 3 and all(p["conflict"] is None for p in picks)
    assert not {"T-001", "T-002"} <= set(codes) and not {"T-003", "T-004"} <= set(codes)


def test_unavoidable_overlap_is_flagged():
    cands = [Candidate("A", 0.9, 0.2, 0.9, cell="X"), Candidate("B", 0.8, 0.5, 0.8, cell="X"), Candidate("C", 0.7, 0.9, 0.7, cell="X")]
    picks = pick_three(cands)
    assert len(picks) == 3 and sum(p["conflict"] is not None for p in picks) == 2


def test_best_topic_is_always_in_the_final_three():
    rng = random.Random(11)
    for _ in range(40):
        cands = [Candidate(f"T{i}", rng.random(), rng.random(), rng.random()) for i in range(rng.randint(3, 8))]
        best = sorted(cands, key=lambda c: (-c.combined, c.code))[0].code
        assert best in [p["code"] for p in pick_three(cands)]


def test_slots():
    cands = [Candidate("SAFE", 0.70, 0.10, 0.50), Candidate("BOLD", 0.65, 0.90, 0.99),
             Candidate("BEST", 0.90, 0.60, 0.60), Candidate("MID", 0.60, 0.50, 0.40)]
    picks = {p["slot"]: p["code"] for p in pick_three(cands)}
    assert picks == {"safe": "SAFE", "ambitious": "BOLD", "balanced": "BEST"}


def test_not_ready_with_fewer_than_three():
    r = rank([topic("T-001", 4), topic("T-002", 3)], params())
    assert not r["final_three"]["ready"] and "at least 3" in r["final_three"]["reasons"][0]


# ------------------------------------------------------------------ risk and novelty signal
def test_risk_index_hand_example():
    t = TopicInput(code="T-001", cost_high_pkr=150_000, sample_availability="hard", external_dependency=True,
                   duration_months=6, route="lab")
    r = risk_index(t, params())
    # cost 1/1.5, samples 1, dependency 1, timeline 0.5, route 0.8
    expected = 0.30 * (1 / 1.5) + 0.25 * 1 + 0.20 * 1 + 0.15 * 0.5 + 0.10 * 0.8
    assert r["value"] == pytest.approx(expected, abs=0.001)
    easy = risk_index(TopicInput(code="T-002", cost_high_pkr=0, sample_availability="easy", duration_months=3, route="data"), params())
    assert easy["value"] < r["value"]


def test_novelty_signal():
    crowded = GapMetrics(total=2000, pk=50, method=200, reviews_recent=1, preprints_recent=5, recent5=300, prior5=99)
    assert saturation(crowded)["value"] == pytest.approx(1.0) and novelty_signal(crowded) == 0.0
    empty = GapMetrics(total=0, pk=0, method=0, reviews_recent=0, preprints_recent=0, recent5=0, prior5=0)
    assert novelty_signal(empty) is None                    # nothing found is no evidence of a gap
    # local 0, global 1, reviews 0, preprints 0 -> 0.15 / 0.70 = 0.214 -> 5 x 0.786 = 3.93 -> 4.0
    partial = GapMetrics(total=2000, pk=0, reviews_recent=0, preprints_recent=0)
    assert saturation(partial)["value"] == pytest.approx(0.15 / 0.70, abs=1e-4)
    assert novelty_signal(partial) == 4.0
    assert novelty_signal(GapMetrics()) is None


def test_runs_fast_enough_for_a_real_topic_list():
    ts = [topic(f"T-{i:03d}", 2 + (i % 7) * 0.5, cell=f"C{i % 12}") for i in range(1, 121)]   # all above the minimums
    t0 = time.time()
    r = rank(ts, params(runs=10_000))
    assert len(r["ranked"]) == 120 and time.time() - t0 < 20


# ------------------------------------------------------------------ provisional ranking (2026-12-04)
def test_open_gate_checks_rank_provisionally_not_strictly():
    r = rank([topic("T-001", 4, gate="pending"), topic("T-002", 3)], params())
    assert list(by_code(r)) == ["T-002"]                                       # the strict list is unchanged
    row = next(x for x in r["provisional"] if x["code"] == "T-001")
    assert row["provisional"] is True and row["blocking"] == ["gate checks still open"]
    assert row["point_score"] == pytest.approx(80.0) and row["score_range"] == pytest.approx([80.0, 80.0])
    assert "T-001" not in r["finalists"] and all(p["code"] != "T-001" for p in r["final_three"]["picks"])
    assert not any(x["code"] == "T-001" for x in r["not_ranked"])


def test_a_real_gate_failure_stays_excluded():
    r = rank([topic("T-001", 5, gate="fail"), topic("T-002", 3)], params())
    assert not any(x["code"] == "T-001" for x in r["provisional"])
    assert next(x for x in r["not_ranked"] if x["code"] == "T-001")["reasons"] == ["failed the feasibility gate"]


def test_a_design_that_cannot_answer_and_a_score_below_minimum_stay_excluded():
    bad_design = topic("T-001", 4, gate="pending", framing="does_not_fit", framing_note="design does not fit the question")
    low_interest = topic("T-002", {**{k: 4 for k in W}, "interest": 1}, gate="pending")
    r = rank([bad_design, low_interest], params(require_framing=True))
    assert r["provisional"] == [] and {x["code"] for x in r["not_ranked"]} == {"T-001", "T-002"}


def test_score_range_when_one_criterion_is_unscored():
    values = {k: 3.5 for k in W if k != "interest"}                            # interest carries 15 of 100
    r = rank([topic("T-001", values, gate="pending")], params())
    row = r["provisional"][0]
    assert row["blocking"] == ["gate checks still open", "not scored: interest"] and row["unscored"] == ["interest"]
    assert row["point_score"] == pytest.approx(70.0)                           # 3.50 out of 5 over the scored 85%
    assert row["score_range"] == pytest.approx([59.5, 74.5])                    # 2.975 to 3.725 out of 5
    assert r["ranked"] == [] and r["finalists"] == []
