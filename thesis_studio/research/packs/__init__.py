"""Field packs: what makes Prevalens fit one area of biology.

A pack gives a field its own topic map (a grid of rows x columns, like the health pack's severity x body
system), its own wording for the seven topic lenses, and its own starter lens items. Everything else
(papers, the design check, sample size, scores, ranking) is shared by all fields.

Format of a pack module (see README.md beside this file for the full rules):

PACK = {
    "key": "microbiology", "label": "...", "covers": "...", "intro": "...",
    "map": {"title": "...", "intro": "...", "rows_label": "...", "columns_label": "...",
            "columns": [{"key", "code" (one capital letter), "label", "definition", "cost_note"}],
            "rows": [{"code" (2-6 capitals), "name"}],
            "cells": {"ROWCODE-COLCODE": "example topics or organisms"}},
    "lenses": {lens_key: {"label", "question", "description"}},        # all seven lens keys
    "lens_items": {lens_key: [{"name", "description", "why_it_matters", "examples", "framing_hint"}]},
}

A pack with "plain": True (general.py) has no map and no lenses. It brings its own words for the plan, the
criteria and the checks instead. services/profile.py turns that flag into profile["plain"], which is what the
rest of the app reads.
"""
from __future__ import annotations

import importlib
import re

LENS_KEYS = ("causes", "groups", "health_system", "data", "methods", "cost", "priorities")
LENS_PREFIX = {"causes": "CR", "groups": "GR", "health_system": "HS", "data": "DA", "methods": "ME", "cost": "CO",
               "priorities": "PR"}
ROLE_FOR = {"causes": "exposure", "groups": "population", "health_system": "setting", "data": "data",
            "methods": "method", "cost": "economic", "priorities": "context"}
PACK_KEYS = ("health", "microbiology", "biotech", "ecology", "general")


def load(key: str) -> dict:
    if key not in PACK_KEYS:
        raise KeyError(f"Unknown field pack {key!r}. Packs: {', '.join(PACK_KEYS)}.")
    return importlib.import_module(f"{__name__}.{key}").PACK


def available() -> list[dict]:
    out = []
    for k in PACK_KEYS:
        try:
            p = load(k)
        except ModuleNotFoundError:
            continue
        out.append({"key": p["key"], "label": p["label"], "covers": p["covers"], "intro": p["intro"],
                    "map_title": (p.get("map") or {}).get("title")})
    return out


def validate(pack: dict) -> list[str]:
    """Problems with a pack; empty when it is valid."""
    from ..design import DESIGNS, MEASURES, QUESTION_TYPES, UNITS
    allowed_hint = {"question_type": QUESTION_TYPES, "design": DESIGNS, "measure": MEASURES, "unit": UNITS}
    problems: list[str] = []

    def need(d, keys, where):
        for k in keys:
            if not isinstance(d.get(k), str) or not d[k].strip():
                problems.append(f"{where}: missing text '{k}'")

    need(pack, ("key", "label", "covers", "intro"), "pack")
    if pack.get("plain"):
        need(pack, ("next_step", "query_example"), "pack")
        unknown = set(pack) - {"key", "label", "covers", "intro", "plain", "query_example", "next_step", "phases", "criteria",
                               "gates"}
        return problems + ([f"pack: unknown keys {sorted(unknown)}"] if unknown else [])
    m = pack.get("map") or {}
    need(m, ("title", "intro", "rows_label", "columns_label"), "map")
    cols, rows, cells = m.get("columns") or [], m.get("rows") or [], m.get("cells") or {}
    if not 3 <= len(cols) <= 6:
        problems.append(f"map: needs 3 to 6 columns, has {len(cols)}")
    if not 4 <= len(rows) <= 10:
        problems.append(f"map: needs 4 to 10 rows, has {len(rows)}")
    ccodes = [c.get("code") for c in cols]
    rcodes = [r.get("code") for r in rows]
    for c in cols:
        need(c, ("key", "code", "label", "definition"), f"column {c.get('key')}")
        if not re.fullmatch(r"[A-Z]", c.get("code") or ""):
            problems.append(f"column {c.get('key')}: code must be one capital letter")
        if not re.fullmatch(r"[a-z_]+", c.get("key") or ""):
            problems.append(f"column {c.get('key')}: key must be lower-case letters")
    for r in rows:
        need(r, ("code", "name"), f"row {r.get('code')}")
        if not re.fullmatch(r"[A-Z]{2,6}", r.get("code") or ""):
            problems.append(f"row {r.get('name')}: code must be 2 to 6 capital letters")
    if len(set(ccodes)) != len(ccodes):
        problems.append("map: column codes must be unique")
    if len(set(rcodes)) != len(rcodes) or len({r.get('name') for r in rows}) != len(rows):
        problems.append("map: row codes and names must be unique")
    expected = {f"{r}-{c}" for r in rcodes for c in ccodes}
    if set(cells) != expected:
        missing, extra = sorted(expected - set(cells)), sorted(set(cells) - expected)
        problems.append(f"map: cells must cover every row x column; missing {missing[:5]}, extra {extra[:5]}")
    for k, v in cells.items():
        if not isinstance(v, str) or not v.strip():
            problems.append(f"cell {k}: needs example text")
    lenses = pack.get("lenses") or {}
    items = pack.get("lens_items") or {}
    for lk in LENS_KEYS:
        if lk not in lenses:
            problems.append(f"lenses: missing {lk}")
        else:
            need(lenses[lk], ("label", "question", "description"), f"lens {lk}")
        its = items.get(lk) or []
        if not 6 <= len(its) <= 24:
            problems.append(f"lens {lk}: needs 6 to 24 starter items, has {len(its)}")
        names = [i.get("name") for i in its]
        if len(set(names)) != len(names):
            problems.append(f"lens {lk}: duplicate item names")
        for it in its:
            need(it, ("name", "description", "why_it_matters", "examples"), f"{lk} item {it.get('name')}")
            h = it.get("framing_hint") or {}
            if h.get("role") != ROLE_FOR[lk]:
                problems.append(f"{lk} item {it.get('name')}: framing_hint role must be '{ROLE_FOR[lk]}'")
            for hk, hv in h.items():
                if hk != "role" and (hk not in allowed_hint or hv not in allowed_hint[hk]):
                    problems.append(f"{lk} item {it.get('name')}: hint {hk}={hv!r} is not in the design vocabulary")
            text = " ".join(str(it.get(k, "")) for k in ("name", "description", "why_it_matters"))
            if re.search(r"\d{2,}|%", text.replace("2030", "")):
                problems.append(f"{lk} item {it.get('name')}: starter text must not contain figures")
            if "—" in text or "–" in text:
                problems.append(f"{lk} item {it.get('name')}: no em or en dashes")
    unknown = set(pack) - {"key", "label", "covers", "intro", "map", "lenses", "lens_items"}
    if unknown:
        problems.append(f"pack: unknown keys {sorted(unknown)}")
    return problems
