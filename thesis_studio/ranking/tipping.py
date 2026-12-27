"""What would change the ranking: one change at a time, everything else fixed.

Weight tipping: how far one criterion's weight has to move (others rescaled to 100) before a topic
enters or leaves the top k (3, or 1 with few topics). Score tipping: the smallest change to one of its
own scores (in steps of 0.5) that does the same.
"""
from __future__ import annotations

import numpy as np

from .simulate import rank_matrix

STEP = 0.5


def _in_top(values: np.ndarray, weights: np.ndarray, k: int) -> np.ndarray:
    """values (n, c); weights (g, c) → bool (g, n): topic i in the top k under weight row g."""
    w = weights / weights.sum(axis=1, keepdims=True) * 100.0
    totals = values @ w.T / 5.0            # (n, g)
    return rank_matrix(totals.T) <= k


def weight_tipping(codes: list[str], criteria: list[str], values: np.ndarray, weights: np.ndarray,
                   k: int = 3) -> dict[str, list[dict]]:
    n = len(codes)
    if n <= k:
        return {}
    base = weights / weights.sum() * 100.0
    now = _in_top(values, base[None, :], k)[0]
    grid = np.round(np.arange(0.0, 100.0 + STEP, STEP), 2)
    out: dict[str, list[dict]] = {code: [] for code in codes}
    for j, crit in enumerate(criteria):
        rows = np.repeat(base[None, :], len(grid), axis=0)
        others = np.delete(base, j)
        scale = (100.0 - grid) / others.sum() if others.sum() > 0 else np.zeros_like(grid)
        rows[:, [x for x in range(len(criteria)) if x != j]] = others[None, :] * scale[:, None]
        rows[:, j] = grid
        valid = rows.sum(axis=1) > 0
        inside = _in_top(values, np.where(valid[:, None], rows, 1.0), k)
        for i, code in enumerate(codes):
            flips = np.where((inside[:, i] != now[i]) & valid)[0]
            if not len(flips):
                continue
            below = flips[grid[flips] < base[j]]
            above = flips[grid[flips] > base[j]]
            if len(below):
                g = grid[below.max()]
                out[code].append({"criterion": crit, "kind": "weight", "direction": "down", "current": round(float(base[j]), 1),
                                  "threshold": float(g), "effect": "leaves the top" if now[i] else "enters the top"})
            if len(above):
                g = grid[above.min()]
                out[code].append({"criterion": crit, "kind": "weight", "direction": "up", "current": round(float(base[j]), 1),
                                  "threshold": float(g), "effect": "leaves the top" if now[i] else "enters the top"})
    return out


def score_tipping(codes: list[str], criteria: list[str], values: np.ndarray, weights: np.ndarray,
                  k: int = 3) -> dict[str, list[dict]]:
    n = len(codes)
    if n <= k:
        return {}
    w = weights / weights.sum() * 100.0
    totals = values @ w / 5.0
    ranks = rank_matrix(totals[None, :])[0]
    out: dict[str, list[dict]] = {code: [] for code in codes}
    for i, code in enumerate(codes):
        inside = ranks[i] <= k
        for j, crit in enumerate(criteria):
            if w[j] == 0:
                continue
            direction = -1 if inside else 1
            v = values[i, j]
            step = v
            while 0.0 <= step + direction * STEP <= 5.0:
                step = round(step + direction * STEP, 2)
                trial = values.copy()
                trial[i, j] = step
                t = trial @ w / 5.0
                r = rank_matrix(t[None, :])[0][i]
                if (r <= k) != inside:
                    out[code].append({"criterion": crit, "kind": "score", "current": float(v), "threshold": float(step),
                                      "effect": "leaves the top" if inside else "enters the top"})
                    break
    return out
