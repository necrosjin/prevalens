"""The pure gate and point-score rules. A wrong ranking is the worst bug this app can have."""
import itertools

import pytest

from thesis_studio.ranking.gate import budget_check, overall
from thesis_studio.ranking.score import contributions, missing_criteria, normalized_weights, point_score

W = {"novelty": 20, "publishability": 15, "supervisor_fit": 15, "phd_fit": 10,
     "edge": 15, "interest": 15, "impact": 10}
FULL = {"novelty": 4, "publishability": 3, "supervisor_fit": 5, "phd_fit": 2,
        "edge": 4, "interest": 5, "impact": 3}


# ------------------------------------------------------------------ point score
def test_hand_calculated_example():
    # 20*4/5 + 15*3/5 + 15*5/5 + 10*2/5 + 15*4/5 + 15*5/5 + 10*3/5 = 16+9+15+4+12+15+6 = 77
    assert point_score(FULL, W) == pytest.approx(77.0)


def test_extremes():
    assert point_score({k: 5 for k in W}, W) == pytest.approx(100.0)
    assert point_score({k: 0 for k in W}, W) == pytest.approx(0.0)


@pytest.mark.parametrize("missing", list(W))
def test_missing_score_is_never_zero(missing):
    scores = {k: v for k, v in FULL.items() if k != missing}
    assert point_score(scores, W) is None
    assert missing_criteria(scores, W) == [missing]


def test_none_value_counts_as_missing():
    assert point_score({**FULL, "edge": None}, W) is None


def test_zero_weight_criterion_need_not_be_scored():
    weights = {**W, "impact": 0}
    scores = {k: v for k, v in FULL.items() if k != "impact"}
    assert point_score(scores, weights) is not None


def test_scaling_weights_changes_nothing():
    doubled = {k: w * 2 for k, w in W.items()}
    tiny = {k: w / 7 for k, w in W.items()}
    assert point_score(FULL, doubled) == pytest.approx(point_score(FULL, W))
    assert point_score(FULL, tiny) == pytest.approx(point_score(FULL, W))


def test_normalized_weights_sum_to_100():
    assert sum(normalized_weights({"a": 3, "b": 1}).values()) == pytest.approx(100)
    with pytest.raises(ValueError):
        normalized_weights({"a": 0, "b": 0})
    with pytest.raises(ValueError):
        normalized_weights({"a": -1, "b": 5})


def test_out_of_range_score_rejected():
    with pytest.raises(ValueError):
        point_score({**FULL, "edge": 6}, W)


@pytest.mark.parametrize("key", list(W))
def test_raising_any_score_never_lowers_the_total(key):
    base = point_score(FULL, W)
    for v in (0, 0.5, 1, 2.5, 5):
        if v > FULL[key]:
            assert point_score({**FULL, key: v}, W) > base
        elif v < FULL[key]:
            assert point_score({**FULL, key: v}, W) < base


def test_dominating_topic_scores_higher():
    better = {**FULL, "phd_fit": FULL["phd_fit"] + 1}
    assert point_score(better, W) > point_score(FULL, W)


def test_contributions_add_up_to_total():
    assert sum(contributions(FULL, W).values()) == pytest.approx(point_score(FULL, W))


def test_order_of_criteria_does_not_matter():
    for perm in itertools.islice(itertools.permutations(W), 20):
        reordered = {k: W[k] for k in perm}
        assert point_score(FULL, reordered) == pytest.approx(77.0)


# ------------------------------------------------------------------ gate
@pytest.mark.parametrize("low, high, expected", [
    (100_000, 150_000, "pass"),     # high estimate exactly at the budget passes
    (100_000, 120_000, "pass"),
    (150_001, 200_000, "fail"),     # even the low estimate is over
    (140_000, 160_000, "unknown"),  # straddles the budget
    (None, 120_000, "pass"),
    (160_000, None, "fail"),
    (None, None, "unknown"),
])
def test_budget_check(low, high, expected):
    result, why = budget_check(low, high, 150_000)
    assert result == expected
    assert why


def test_budget_check_without_budget_is_unknown():
    assert budget_check(10, 20, None)[0] == "unknown"


def test_unknown_is_never_a_pass():
    keys = ["budget", "samples", "tests"]
    assert overall({"budget": "pass", "samples": "pass", "tests": "unknown"}, keys) == "pending"
    assert overall({"budget": "pass", "samples": "pass"}, keys) == "pending"      # not assessed yet
    assert overall({"budget": "pass", "samples": "pass", "tests": "pass"}, keys) == "pass"


def test_any_failure_fails_the_gate():
    keys = ["budget", "samples", "tests"]
    assert overall({"budget": "fail", "samples": "unknown"}, keys) == "fail"
    assert overall({"budget": "pass", "samples": "pass", "tests": "fail"}, keys) == "fail"


def test_no_active_checks_is_not_a_pass():
    assert overall({}, []) == "pending"


def test_final_three_keeps_lens_topics_apart():
    from thesis_studio.ranking.portfolio import Candidate, same_area
    a = Candidate("T-001", 0.9, 0.2, 0.5, None, None, ("CR-01", "GR-02"))
    b = Candidate("T-002", 0.8, 0.3, 0.6, None, None, ("CR-01", "GR-02", "ME-01"))
    c = Candidate("T-003", 0.7, 0.4, 0.7, None, None, ("CR-01", "DA-01"))
    d = Candidate("T-004", 0.7, 0.4, 0.7, "GI-I", None, ("CR-01",))
    e = Candidate("T-005", 0.7, 0.4, 0.7, "AMR-I", None, ("CR-01", "GR-02"))
    assert same_area(a, b).startswith("same lens items")      # two shared items
    assert same_area(a, c) is None                             # one shared item, both have others
    assert same_area(d, c) is None
    assert same_area(Candidate("T-006", 0.6, 0.4, 0.7, None, None, ("CR-01",)), c)  # its only item is shared
    assert same_area(d, e) is None                             # different cells: different topics


# ------------------------------------------------------------------ a provisional budget never fails (2026-12-04)
def test_provisional_budget_over_the_ceiling_is_unknown_not_fail():
    result, why = budget_check(215_446, 215_446, 150_000, "PKR", provisional=True)
    assert result == "unknown"
    assert "PKR 215,446" in why and "PKR 150,000" in why and "provisional" in why


def test_firm_budget_over_the_ceiling_still_fails_exactly_as_before():
    assert budget_check(215_446, 215_446, 150_000, "PKR", provisional=False) == \
        ("fail", "Even the low estimate PKR 215,446 is over the budget of PKR 150,000.")
    assert budget_check(215_446, 215_446, 150_000, "PKR") == budget_check(215_446, 215_446, 150_000, "PKR", provisional=False)
    assert budget_check(100_000, 120_000, 150_000, provisional=True)[0] == "pass"      # within it: unchanged
