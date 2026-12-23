"""The OpenAlex novelty signal. It informs the novelty score; it never sets it.

Saturation (0 = untouched, 1 = crowded) mixes, on a log scale against reference counts:
  local    works with an author in your country       (weight 0.35, reference 50)
  global   all works matching the topic query           (0.15, reference 2000)
  method   works on the topic with AI / GIS methods     (0.20, reference 200)
  reviews  at least one review in the last 5 years      (0.10)
  preprints preprints in the last 2 years               (0.10, reference 5)
  growth   last 5 years against the 5 before            (0.10, reference 3x)
Missing parts are left out and the rest rescaled. Novelty signal = 5 x (1 - saturation), to 0.5.
A search that found nothing (or failed) has no signal: a misspelled query is not an untouched topic.
Counts depend on how the query is worded, which is why the signal is a check, not a score.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

WEIGHTS = {"local": 0.35, "global": 0.15, "method": 0.20, "reviews": 0.10, "preprints": 0.10, "growth": 0.10}
REFS = {"local": 50, "global": 2000, "method": 200, "preprints": 5, "growth": 3.0}
NO_SCORE = "No score yet: this search found no matching papers. Check the spelling, or use wider words."


@dataclass(frozen=True)
class GapMetrics:
    total: int | None = None
    pk: int | None = None
    south_asia: int | None = None
    recent5: int | None = None
    prior5: int | None = None
    reviews_recent: int | None = None
    preprints_recent: int | None = None
    method: int | None = None


def _log_share(count: int, ref: float) -> float:
    return min(1.0, math.log1p(max(count, 0)) / math.log1p(ref))


def saturation(m: GapMetrics) -> dict:
    if not m.total:
        return {"value": None, "parts": {}}
    parts = {"global": _log_share(m.total, REFS["global"])}
    if m.pk is not None:
        parts["local"] = _log_share(m.pk, REFS["local"])
    if m.method is not None:
        parts["method"] = _log_share(m.method, REFS["method"])
    if m.reviews_recent is not None:
        parts["reviews"] = 1.0 if m.reviews_recent > 0 else 0.0
    if m.preprints_recent is not None:
        parts["preprints"] = min(1.0, m.preprints_recent / REFS["preprints"])
    if m.recent5 is not None and m.prior5 is not None:
        parts["growth"] = min(1.0, (m.recent5 / (m.prior5 + 1)) / REFS["growth"])
    total_w = sum(WEIGHTS[k] for k in parts)
    value = sum(WEIGHTS[k] * v for k, v in parts.items()) / total_w
    return {"value": round(value, 4), "parts": {k: round(v, 4) for k, v in parts.items()}}


def novelty_signal(m: GapMetrics) -> float | None:
    s = saturation(m)["value"]
    if s is None:
        return None
    return round(5.0 * (1.0 - s) * 2) / 2
