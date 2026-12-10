"""The evidence gap map: extracted papers counted in a grid (for example pathogen x region), with the
risk of bias of the studies in each cell. Empty cells are candidate gaps.

An empty cell means no study in your library, not necessarily none published: the map is only as
complete as your searches, and the coverage line says how many papers in scope are not extracted yet.
"""
from __future__ import annotations

import math
import re

from ..services.common import normalize_text

# The sub-national regions (the "province" field) come from the student's profile.
# Common short forms that papers use for some countries' regions:
PROVINCE_ALIASES = {"kp": "Khyber Pakhtunkhwa", "kpk": "Khyber Pakhtunkhwa", "nwfp": "Khyber Pakhtunkhwa",
                    "ajk": "Azad Jammu and Kashmir", "azad kashmir": "Azad Jammu and Kashmir",
                    "ict": "Islamabad Capital Territory", "islamabad": "Islamabad Capital Territory",
                    "gb": "Gilgit-Baltistan", "gilgit baltistan": "Gilgit-Baltistan", "fata": "Khyber Pakhtunkhwa"}
STUDY_SETTINGS = {"farm": "Farm or herd", "market": "Live-animal market or shop", "abattoir": "Abattoir or slaughterhouse",
                  "veterinary_clinic": "Veterinary clinic or hospital", "hospital": "Human hospital or clinic",
                  "laboratory": "Laboratory or diagnostic records", "community": "Community or households",
                  "wildlife": "Wildlife", "environment": "Environment (water, soil, food)", "mixed": "Several settings"}
PROPORTION_MEASURES = {"prevalence", "cumulative_incidence", "proportion_resistant", "sensitivity_specificity",
                       "knowledge_score"}
RATIO_MEASURES = {"odds_ratio", "risk_ratio", "prevalence_ratio", "hazard_ratio", "incidence_rate"}

DIMENSIONS = {"pathogen": "Organism or disease", "host": "Host or species", "province": "Region",
              "country": "Country", "design": "Study design", "question_type": "Question type",
              "sample_type": "Sample type", "test": "Test", "setting": "Setting", "period": "Study period",
              "risk_of_bias": "Risk of bias"}
MULTI = {"pathogen", "host", "province"}
NOT_REPORTED = "Not reported"
OUTSIDE_HOME = "Outside your country"     # the default; build() words it for the profile's country


def split(value: str | None) -> list[str]:
    return [v.strip() for v in re.split(r"[;\n]", value or "") if v.strip()]


def province(value: str) -> str | None:
    """A province name in its standard form, or None if it is not one."""
    key = normalize_text(value)
    for p in PROVINCES:
        if normalize_text(p) == key:
            return p
    return PROVINCE_ALIASES.get(key)


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float, float]:
    """Proportion and Wilson 95% interval, in per cent."""
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return 100 * p, 100 * max(0.0, centre - half), 100 * min(1.0, centre + half)


def _values(rec: dict, dim: str, labels: dict, home: tuple[str, str] = ("", OUTSIDE_HOME)) -> list[str]:
    if dim == "period":
        y = rec.get("period_end") or rec.get("period_start") or rec.get("year")
        if not y:
            return [NOT_REPORTED]
        start = int(y) - int(y) % 5
        return [f"{start}-{start + 4}"]
    if dim == "risk_of_bias":
        return [{"low": "Low", "moderate": "Moderate", "high": "High"}.get(rec.get("risk_of_bias") or "", "Not appraised")]
    if dim == "province":
        country = normalize_text(rec.get("country"))
        if country and home[0] and country != home[0]:
            return [home[1]]
    raw = split(rec.get(dim)) if dim in MULTI else ([rec[dim]] if rec.get(dim) else [])
    if dim in labels:
        raw = [labels[dim].get(v, v) for v in raw]
    return raw or [NOT_REPORTED]


def build(records: list[dict], rows: str, cols: str, labels: dict | None = None, *,
          regions: list[str] | tuple[str, ...] = (), country: str = "",
          region_label: str = "Region") -> dict:
    """records: one dict per extracted paper with code, year, risk_of_bias and the extraction fields.
    regions, country and region_label come from the profile (sub-national regions and the home country)."""
    outside = f"Outside {country}" if country else OUTSIDE_HOME
    home = (normalize_text(country), outside)
    if rows not in DIMENSIONS or cols not in DIMENSIONS:
        raise ValueError(f"Choose rows and columns from: {', '.join(DIMENSIONS)}.")
    if rows == cols:
        raise ValueError("Rows and columns must be different.")
    labels = labels or {}
    display: dict[str, dict[str, str]] = {"r": {}, "c": {}}

    def key(side: str, v: str) -> str:
        k = normalize_text(v) or v
        display[side].setdefault(k, v)
        return k

    cells: dict[tuple[str, str], dict] = {}
    for rec in records:
        for rv in dict.fromkeys(key("r", v) for v in _values(rec, rows, labels, home)):
            for cv in dict.fromkeys(key("c", v) for v in _values(rec, cols, labels, home)):
                c = cells.setdefault((rv, cv), {"count": 0, "papers": [], "rob": {"low": 0, "moderate": 0, "high": 0,
                                                                                  "unappraised": 0},
                                                "latest_year": None, "estimates": []})
                c["count"] += 1
                c["papers"].append(rec["code"])
                c["rob"][rec.get("risk_of_bias") or "unappraised"] += 1
                y = rec.get("year")
                if y and (c["latest_year"] is None or y > c["latest_year"]):
                    c["latest_year"] = y
                if rec.get("measure") in PROPORTION_MEASURES:
                    est = rec.get("estimate")
                    if rec.get("n") and rec.get("n_positive") is not None:
                        est = 100 * rec["n_positive"] / rec["n"]
                    if est is not None:
                        c["estimates"].append(round(est, 1))
    for (side, dim) in (("r", rows), ("c", cols)):
        if dim == "province":                       # show every region, so empty ones stand out
            for p in regions:
                key(side, p)
    regions = list(regions)
    row_keys = sorted(display["r"], key=lambda k: (-sum(c["count"] for (r, _), c in cells.items() if r == k),
                                                   display["r"][k] in (NOT_REPORTED, outside), display["r"][k]))
    col_keys = sorted(display["c"], key=lambda k: (display["c"][k] in (NOT_REPORTED, outside),
                                                   regions.index(display["c"][k]) if display["c"][k] in regions else 99,
                                                   -sum(c["count"] for (_, cc), c in cells.items() if cc == k),
                                                   display["c"][k]))
    grid = []
    for r in row_keys:
        line = []
        for c in col_keys:
            cell = cells.get((r, c))
            if cell:
                est = cell.pop("estimates")
                cell["estimate_range"] = [min(est), max(est)] if est else None
            line.append(cell)
        grid.append({"label": display["r"][r], "cells": line,
                     "total": len({p for (rr, _), x in cells.items() if rr == r for p in x["papers"]})})
    empty = sum(1 for g in grid for c in g["cells"] if c is None)
    names = {**DIMENSIONS, "province": region_label or "Region"}
    return {"rows": rows, "cols": cols, "row_label": names[rows], "col_label": names[cols],
            "columns": [{"label": display["c"][c],
                         "total": len({p for (_, cc), x in cells.items() if cc == c for p in x["papers"]})}
                        for c in col_keys],
            "grid": grid, "empty_cells": empty, "papers": len(records)}
