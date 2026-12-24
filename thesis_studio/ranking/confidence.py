"""How much a score can be trusted, from the evidence behind it.

Evidence points: each distinct supporting paper counts by its type (systematic review 2, review 1,
primary study 1, preprint 0.5, grey literature 0.3), times 0.6 if older than the recency window, times
its risk of bias from the appraisal (low 1, moderate 0.8, high 0.5; not appraised 1).

Per score:
  high    enough points (4), reviewed by the student, and for novelty a logged disconfirmation search;
  medium  some points (2) or reviewed by the student;
  low     otherwise.
The student's own-judgement criteria (their interest) are always high. A novelty score that disagrees
with the OpenAlex novelty signal by the flag gap drops one level until the difference is explained.
"""
from __future__ import annotations

from typing import Iterable, Mapping

from .model import EvidenceItem, Params, ScoreInput, TopicInput
from .score import normalized_weights

LEVELS = ("low", "medium", "high")
LEVEL_VALUE = {"high": 1.0, "medium": 0.5, "low": 0.0}


def evidence_points(items: Iterable[EvidenceItem], p: Params) -> float:
    total = 0.0
    for it in items:
        w = p.evidence_weights.get(it.evidence_type, 1.0)
        if it.year is not None and p.current_year - it.year > p.recency_years:
            w *= p.old_factor
        w *= p.quality_factors.get(it.risk_of_bias or "unappraised", 1.0)
        total += w
    return total


def _drop(level: str) -> str:
    return LEVELS[max(0, LEVELS.index(level) - 1)]


def signal_disagrees(topic: TopicInput, p: Params) -> bool:
    s = topic.scores.get("novelty")
    return (s is not None and topic.novelty_signal is not None
            and abs(s.value - topic.novelty_signal) >= p.novelty_flag_gap)


def score_confidence(criterion: str, s: ScoreInput, topic: TopicInput, p: Params) -> dict:
    points = evidence_points(s.evidence, p)
    if s.self_scored:
        return {"level": "high", "points": round(points, 2), "reasons": ["Your own judgement"]}
    reasons = [f"{points:.1f} evidence points", "reviewed by you" if s.reviewed else "not reviewed yet"]
    if s.evidence and p.appraisal:
        appraised = sum(1 for e in s.evidence if e.risk_of_bias)
        high = sum(1 for e in s.evidence if e.risk_of_bias == "high")
        reasons.append(f"{appraised} of {len(s.evidence)} papers appraised"
                       + (f", {high} at high risk of bias" if high else ""))
    disconfirmed = topic.disconfirmation_searches > 0
    if criterion == "novelty":
        reasons.append("disconfirmation search logged" if disconfirmed else "no disconfirmation search yet")
    if points >= p.high_min_points and s.reviewed and (criterion != "novelty" or disconfirmed):
        level = "high"
    elif points >= p.medium_min_points or s.reviewed:
        level = "medium"
    else:
        level = "low"
    if criterion == "novelty" and signal_disagrees(topic, p):
        level = _drop(level)
        reasons.append(f"differs from the OpenAlex novelty signal ({topic.novelty_signal:g}) by "
                       f"{abs(s.value - topic.novelty_signal):g} or more")
    return {"level": level, "points": round(points, 2), "reasons": reasons}


def topic_confidence(levels: Mapping[str, str], weights: Mapping[str, float]) -> dict:
    """Weight-averaged confidence over the scored, weighted criteria."""
    w = {k: v for k, v in normalized_weights(weights).items() if k in levels}
    total = sum(w.values())
    if not total:
        return {"label": "low", "value": 0.0}
    value = sum(w[k] * LEVEL_VALUE[levels[k]] for k in w) / total
    label = "high" if value >= 0.75 else "medium" if value >= 0.4 else "low"
    return {"label": label, "value": round(value, 3)}
