"""Robustness: how often each topic stays in the top k (3, or 1 with few topics) when the weights and the
scores are uncertain.

Each run varies every weight by up to ±30% (then rescales to 100) and every score by a triangular error
whose width depends on that score's confidence (high ±0.5, medium ±1, low ±1.5), clipped to 0–5.
Topics are processed in code order and each topic's errors come from its own seeded stream, so the
result does not depend on the order topics are listed in, and the same seed always gives the same result.
"""
from __future__ import annotations

import zlib

import numpy as np

MAX = 5.0


def _topic_seed(code: str) -> int:
    return zlib.crc32(code.encode("utf-8"))


def rank_matrix(totals: np.ndarray) -> np.ndarray:
    """Ranks (1 = best) for each run. Ties go to the earlier column (columns are in code order)."""
    runs, n = totals.shape
    order = np.argsort(-totals, axis=1, kind="stable")
    ranks = np.empty_like(order)
    ranks[np.arange(runs)[:, None], order] = np.arange(1, n + 1)
    return ranks


def simulate(codes: list[str], values: np.ndarray, spreads: np.ndarray, weights: np.ndarray, *,
             runs: int, jitter: float, seed: int, top_k: int = 3) -> dict[str, dict]:
    """codes: n topics in code order; values, spreads: (n, c); weights: (c,) on any scale."""
    n, c = values.shape
    if n == 0:
        return {}
    w_rng = np.random.default_rng([seed, 0])
    w = weights * (w_rng.uniform(1 - jitter, 1 + jitter, size=(runs, c)) if jitter > 0 else np.ones((runs, c)))
    w = w / w.sum(axis=1, keepdims=True) * 100.0
    totals = np.empty((runs, n))
    for i, code in enumerate(codes):
        if np.any(spreads[i] > 0):
            rng = np.random.default_rng([seed, _topic_seed(code)])
            noise = rng.triangular(-1.0, 0.0, 1.0, size=(runs, c)) * spreads[i]
            s = np.clip(values[i] + noise, 0.0, MAX)
        else:
            s = np.broadcast_to(values[i], (runs, c))
        totals[:, i] = (s * w).sum(axis=1) / MAX
    ranks = rank_matrix(totals)
    k = min(top_k, n)
    out = {}
    for i, code in enumerate(codes):
        r = ranks[:, i]
        out[code] = {
            "expected_score": float(totals[:, i].mean()),
            "score_p05": float(np.percentile(totals[:, i], 5)),
            "score_p95": float(np.percentile(totals[:, i], 95)),
            "p_top": float((r <= k).mean()),
            "p_first": float((r == 1).mean()),
            "mean_rank": float(r.mean()),
            "rank_p05": int(np.percentile(r, 5, method="lower")),
            "rank_p95": int(np.percentile(r, 95, method="higher")),
        }
    return out
