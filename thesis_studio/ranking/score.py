"""The weighted score out of 100. Pure functions: no database."""
from __future__ import annotations

from typing import Mapping

MAX_SCORE = 5.0


def normalized_weights(weights: Mapping[str, float]) -> dict[str, float]:
    """Scale weights so they sum to 100. Criteria with weight 0 are dropped."""
    if any(w < 0 for w in weights.values()):
        raise ValueError("Weights cannot be negative.")
    positive = {k: float(w) for k, w in weights.items() if w > 0}
    total = sum(positive.values())
    if total <= 0:
        raise ValueError("At least one criterion needs a weight above 0.")
    return {k: w * 100.0 / total for k, w in positive.items()}


def missing_criteria(scores: Mapping[str, float | None], weights: Mapping[str, float]) -> list[str]:
    """Criteria that carry weight but have no score."""
    return [k for k, w in weights.items() if w > 0 and scores.get(k) is None]


def point_score(scores: Mapping[str, float | None], weights: Mapping[str, float]) -> float | None:
    """Σ wᵢ · sᵢ / 5 with weights normalised to 100.

    Returns None when any weighted criterion is unscored: a missing score is never
    treated as 0 (that would silently rank an unfinished topic low).
    """
    w = normalized_weights(weights)
    if missing_criteria(scores, w):
        return None
    total = 0.0
    for key, weight in w.items():
        s = float(scores[key])
        if not 0 <= s <= MAX_SCORE:
            raise ValueError(f"Score for {key} must be between 0 and 5, got {s}.")
        total += weight * s / MAX_SCORE
    return total


def contributions(scores: Mapping[str, float], weights: Mapping[str, float]) -> dict[str, float]:
    """How many of the 100 points each criterion contributes."""
    w = normalized_weights(weights)
    return {k: w[k] * float(scores[k]) / MAX_SCORE for k in w if scores.get(k) is not None}


def partial_score(scores: Mapping[str, float | None], weights: Mapping[str, float]) -> dict | None:
    """For a topic with unscored criteria (the provisional ranking only):

    point_score  the weighted score over the criteria that ARE scored, renormalised over their weights (out of 100);
    score_range  the lowest and highest weighted total out of 100 once every unscored criterion is filled in
                 (each unscored one at 0, then at 5).

    None when nothing weighted is scored yet. The strict ranking never uses this: it needs every score.
    """
    w = normalized_weights(weights)
    scored = [k for k in w if scores.get(k) is not None]
    if not scored:
        return None
    unscored = [k for k in w if scores.get(k) is None]
    done = 0.0
    for k in scored:
        s = float(scores[k])
        if not 0 <= s <= MAX_SCORE:
            raise ValueError(f"Score for {k} must be between 0 and 5, got {s}.")
        done += w[k] * s / MAX_SCORE
    weight_scored = sum(w[k] for k in scored)
    low = done
    high = done + sum(w[k] for k in unscored)
    return {"point_score": done * 100.0 / weight_scored, "score_range": [low, high],
            "scored": scored, "unscored": unscored}
