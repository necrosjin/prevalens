"""The student's own head-to-head judgements of the finalists (Analytic Hierarchy Process).

Each comparison is on a 5-point scale: 2 strongly prefer A, 1 prefer A, 0 equal, -1 prefer B,
-2 strongly prefer B, mapped to Saaty's values 5, 3, 1, 1/3, 1/5. Priorities come from the row
geometric means; the consistency ratio (CR) flags contradictions such as A > B, B > C, C > A.
CR up to 0.10 is the usual threshold for acceptable consistency. A single pair cannot contradict itself, so two
topics have no CR.
"""
from __future__ import annotations

from itertools import combinations
from typing import Mapping

import numpy as np

SCALE = {2: 5.0, 1: 3.0, 0: 1.0, -1: 1 / 3, -2: 1 / 5}
RANDOM_INDEX = {1: 0.0, 2: 0.0, 3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45, 10: 1.49}
CONSISTENT_CR = 0.10


def pairs(codes: list[str]) -> list[tuple[str, str]]:
    return list(combinations(sorted(codes), 2))


def build_matrix(codes: list[str], comparisons: Mapping[tuple[str, str], int]) -> tuple[np.ndarray, list[tuple[str, str]]]:
    """comparisons maps (a, b) → preference for a over b, in either order. Returns the matrix (in sorted
    code order) and the pairs still missing."""
    order = sorted(codes)
    idx = {c: i for i, c in enumerate(order)}
    a = np.ones((len(order), len(order)))
    missing = []
    for x, y in pairs(order):
        if (x, y) in comparisons:
            v = SCALE[int(comparisons[(x, y)])]
        elif (y, x) in comparisons:
            v = 1.0 / SCALE[int(comparisons[(y, x)])]
        else:
            missing.append((x, y))
            continue
        a[idx[x], idx[y]] = v
        a[idx[y], idx[x]] = 1.0 / v
    return a, missing


def priorities(a: np.ndarray) -> dict:
    n = a.shape[0]
    gm = np.exp(np.log(a).mean(axis=1))
    w = gm / gm.sum()
    lam = float(((a @ w) / w).mean()) if n else 0.0
    ci = (lam - n) / (n - 1) if n > 2 else 0.0
    ri = RANDOM_INDEX.get(n, 1.49)
    cr = ci / ri if ri else 0.0
    return {"weights": w, "lambda_max": lam, "ci": ci, "cr": max(0.0, cr)}


def judge(codes: list[str], comparisons: Mapping[tuple[str, str], int]) -> dict:
    """Priorities for the finalists if every pair has been compared; otherwise what is missing."""
    order = sorted(codes)
    a, missing = build_matrix(order, comparisons)
    if missing or len(order) < 2:
        return {"complete": False, "missing": missing, "priorities": {}, "cr": None, "consistent": None}
    pr = priorities(a)
    checked = len(order) > 2
    return {"complete": True, "missing": [], "priorities": {c: float(w) for c, w in zip(order, pr["weights"])},
            "cr": round(pr["cr"], 4) if checked else None, "consistent": pr["cr"] <= CONSISTENT_CR if checked else None}
