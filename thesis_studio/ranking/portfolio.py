"""Risk, upside and the final three: one safe, one ambitious, one balanced pick.

Risk index (0 = easy, 1 = hard), weighted: cost against the budget 0.30, sample access 0.25,
dependence on an outside lab or data owner 0.20, length 0.15, route 0.10.
Upside: the topic's share of the best possible score on novelty, publishability and PhD-lab fit.

Picks, in this order, never two from the same area: the same map cell, the same pathogen or organism, or
(when a map cell does not already tell them apart) the same lens items, meaning two or more shared lens
items, or every lens item of one topic shared by the other:
  safe       best combined score among the lowest-risk third of the finalists;
  ambitious  highest upside among the rest;
  balanced   best combined score among the rest.
If a slot can only be filled by a topic in the same area, that is said out loud.
With exactly three finalists nothing is chosen: they are first, second and third by combined score.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Mapping

from .model import Params, TopicInput

SAMPLE_RISK = {"easy": 0.0, "moderate": 0.5, "hard": 1.0}
ROUTE_RISK = {"data": 0.2, "field": 0.5, "mixed": 0.6, "lab": 0.8}


def risk_index(t: TopicInput, p: Params) -> dict:
    parts = {
        "cost": (min(t.cost_high_pkr / p.budget_pkr, 1.5) / 1.5) if (t.cost_high_pkr is not None and p.budget_pkr) else 0.5,
        "samples": SAMPLE_RISK.get(t.sample_availability or "", 0.5),
        "dependency": 1.0 if t.external_dependency else 0.0,
        "timeline": min(t.duration_months / 12.0, 1.0) if t.duration_months else 0.5,
        "route": ROUTE_RISK.get(t.route or "", 0.5),
    }
    total_w = sum(p.risk_weights.values()) or 1.0
    value = sum(p.risk_weights.get(k, 0) * v for k, v in parts.items()) / total_w
    return {"value": round(value, 3), "parts": {k: round(v, 3) for k, v in parts.items()}}


def upside(scores: Mapping[str, float], p: Params) -> float:
    keys = [k for k in p.upside_criteria if k in scores and p.weights.get(k, 0) > 0]
    if not keys:
        return 0.0
    w = {k: p.weights[k] for k in keys}
    return round(sum(w[k] * scores[k] for k in keys) / (5.0 * sum(w.values())), 4)


def _norm(s: str | None) -> str:
    return " ".join((s or "").lower().split())


def same_area(a: "Candidate", b: "Candidate") -> str | None:
    if a.cell and a.cell == b.cell:
        return f"same cell {a.cell}"
    if _norm(a.pathogen) and _norm(a.pathogen) == _norm(b.pathogen):
        return f"same pathogen ({a.pathogen})"
    if a.cell and b.cell:                       # different cells already make them different topics
        return None
    # Anchors are the lens items plus the cell, so a topic with a cell is never "all shared" with a lens-only one.
    la = set(a.lens_items) | ({f"cell {a.cell}"} if a.cell else set())
    lb = set(b.lens_items) | ({f"cell {b.cell}"} if b.cell else set())
    shared = la & lb
    if shared and (len(shared) >= 2 or shared == la or shared == lb):
        return f"same lens items ({', '.join(sorted(shared))})"
    return None


@dataclass(frozen=True)
class Candidate:
    code: str
    combined: float
    risk: float
    upside: float
    cell: str | None = None
    pathogen: str | None = None
    lens_items: tuple[str, ...] = ()


def pick_three(cands: list[Candidate]) -> list[dict]:
    by_combined = sorted(cands, key=lambda c: (-c.combined, c.code))
    picks: list[dict] = []
    chosen: list[Candidate] = []

    def conflict(c: Candidate) -> str | None:
        for p in chosen:
            why = same_area(c, p)
            if why:
                return f"{why} as {p.code}"
        return None

    def take(slot: str, pool: list[Candidate], key) -> None:
        free = [c for c in pool if c not in chosen]
        if not free:
            return
        ok = [c for c in free if conflict(c) is None]
        best = min(ok or free, key=key)
        picks.append({"slot": slot, "code": best.code, "conflict": None if ok else conflict(best)})
        chosen.append(best)

    if len(cands) == 3:
        for slot, c in zip(("first", "second", "third"), by_combined):
            take(slot, [c], key=None)
        return picks
    n_low = max(1, math.ceil(len(cands) / 3))
    low_risk = sorted(cands, key=lambda c: (c.risk, -c.combined, c.code))[:n_low]
    take("safe", low_risk, key=lambda c: (-c.combined, c.code))
    take("ambitious", cands, key=lambda c: (-c.upside, -c.combined, c.code))
    take("balanced", by_combined, key=lambda c: (-c.combined, c.code))
    return picks
