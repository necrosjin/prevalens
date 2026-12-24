"""Settings, criteria, weights and gate rules.

Claude can read all of these but change none of them: the rules a topic is judged by
are yours to set.
"""
from __future__ import annotations

import sqlite3
from typing import Any

from ..db.connection import write_tx
from .audit import log_change
from .common import Actor, NotFound, RuleViolation, dumps, loads, now_iso


def _refuse_claude(actor: Actor, what: str) -> None:
    if actor.is_claude:
        raise RuleViolation(f"Claude cannot change {what}. Ask the student to change it in Settings.")


# ------------------------------------------------------------------ key/value settings
def get_setting(conn: sqlite3.Connection, key: str, default: Any = None) -> Any:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return default if row is None else loads(row["value"])


def all_settings(conn: sqlite3.Connection) -> dict[str, Any]:
    return {r["key"]: loads(r["value"]) for r in conn.execute("SELECT key, value FROM settings ORDER BY key")}


def _num(d: dict, k: str, lo: float, hi: float, what: str) -> float:
    try:
        v = float(d[k])
    except (KeyError, TypeError, ValueError):
        raise RuleViolation(f"{what} needs a number.") from None
    if not lo <= v <= hi:
        raise RuleViolation(f"{what} must be between {lo:g} and {hi:g}.")
    return v


def validate_setting(key: str, value: Any) -> Any:
    """Checks the settings the ranking depends on, so a typo cannot break it. Returns the cleaned value."""
    if key in ("simulation", "judgement", "confidence", "evidence_weights", "evidence_recency", "novelty_signal",
               "budget", "evidence_quality", "research_rules") and not isinstance(value, dict):
        raise RuleViolation(f"{key} must be a set of named values.")
    if key == "simulation":
        spread = value.get("score_spread") or {}
        return {"runs": int(_num(value, "runs", 1000, 50_000, "Simulation runs")),
                "weight_jitter": _num(value, "weight_jitter", 0, 0.9, "Weight variation"),
                "seed": int(_num(value, "seed", 0, 2**31 - 1, "Seed")),
                "score_spread": {lvl: _num(spread, lvl, 0, 3, f"Score error for {lvl} confidence")
                                 for lvl in ("high", "medium", "low")}}
    if key == "judgement":
        out = {"model_share": _num(value, "model_share", 0, 1, "Model share"),
               "finalists_min": int(_num(value, "finalists_min", 2, 12, "Minimum finalists")),
               "finalists_max": int(_num(value, "finalists_max", 3, 15, "Maximum finalists"))}
        if out["finalists_min"] > out["finalists_max"]:
            raise RuleViolation("Minimum finalists cannot exceed the maximum.")
        return out
    if key == "confidence":
        out = {"high_min_points": _num(value, "high_min_points", 0, 50, "Points for high confidence"),
               "medium_min_points": _num(value, "medium_min_points", 0, 50, "Points for medium confidence")}
        if out["medium_min_points"] > out["high_min_points"]:
            raise RuleViolation("Medium confidence cannot need more points than high.")
        return out
    if key == "evidence_weights":
        return {t: _num(value, t, 0, 5, f"Weight of {t.replace('_', ' ')}")
                for t in ("systematic_review", "review", "primary", "preprint", "grey")}
    if key == "evidence_recency":
        return {"years": int(_num(value, "years", 1, 30, "Recency window")),
                "old_factor": _num(value, "old_factor", 0, 1, "Factor for older papers")}
    if key == "evidence_quality":
        out = {lvl: _num(value, lvl, 0, 1, f"Weight of papers at {lvl} risk of bias")
               for lvl in ("low", "moderate", "high", "unappraised")}
        if not out["low"] >= out["moderate"] >= out["high"]:
            raise RuleViolation("Papers at higher risk of bias cannot count more than those at lower risk.")
        return out
    if key == "research_rules":
        return {"require_framing": bool(value.get("require_framing", True))}
    if key == "novelty_signal":
        return {"flag_gap": _num(value, "flag_gap", 0.5, 5, "Novelty disagreement gap")}
    if key == "budget":
        amount = value.get("amount_pkr")
        if amount == "":
            amount = None                    # a blank amount is "not set", never 0
        if amount is not None:
            _num({"amount_pkr": amount}, "amount_pkr", 0, 1e9, "Budget")
        return {"applies": bool(value.get("applies", True)),
                "amount_pkr": None if amount is None else float(amount), "provisional": bool(value.get("provisional", True)),
                "note": value.get("note") or None}
    if key == "cost_bands":
        if not isinstance(value, list) or not value:
            raise RuleViolation("Cost bands are a list of bands.")
        bands, prev_max = [], 0.0
        for i, b in enumerate(value):
            name = str(b.get("band") or "").strip()
            if not name:
                raise RuleViolation(f"Cost band {i + 1} needs a name.")
            lo = prev_max
            hi = b.get("max_pkr")
            last = i == len(value) - 1
            if last:
                hi = None
            else:
                hi = _num(b, "max_pkr", 0, 1e9, f"Upper limit of {name}")
                if hi <= lo:
                    raise RuleViolation(f"Each band must start where the previous one ends and go up ({name}).")
            bands.append({"band": name, "min_pkr": lo, "max_pkr": hi})
            prev_max = hi or lo
        return bands
    return value


def set_setting(conn: sqlite3.Connection, actor: Actor, key: str, value: Any) -> None:
    _refuse_claude(actor, "settings")
    value = validate_setting(key, value)
    with write_tx(conn):
        old = get_setting(conn, key)
        if old == value:
            return
        conn.execute(
            """INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)
               ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at""",
            (key, dumps(value), now_iso()))
        log_change(conn, actor, "setting", key, "create" if old is None else "update",
                   None if old is None else {"value": old}, {"value": value})


# ------------------------------------------------------------------ budget and cost bands
def budget(conn: sqlite3.Connection) -> dict:
    """{"applies": bool, "amount_pkr": float | None, "provisional": bool, "note": str | None}

    applies is False when the student chose "No budget limit applies": the budget check is then left out
    of the feasibility gate entirely, and amount_pkr is not used as a ceiling anywhere."""
    b = get_setting(conn, "budget") or {}
    applies = bool(b.get("applies", True))
    return {"applies": applies, "amount_pkr": b.get("amount_pkr") if applies else None,
            "provisional": bool(b.get("provisional", True)), "note": b.get("note")}


def cost_band(conn: sqlite3.Connection, amount: float | None) -> str | None:
    if amount is None:
        return None
    bands = get_setting(conn, "cost_bands") or []
    if len(bands) == 1:                    # no budget yet: one band for any cost says nothing
        return None
    for b in bands:
        lo = b.get("min_pkr") or 0
        hi = b.get("max_pkr")
        if amount >= lo and (hi is None or amount < hi):
            return b["band"]
    return bands[-1]["band"] if bands else None


def cost_band_range(conn: sqlite3.Connection, low: float | None, high: float | None) -> str | None:
    """'Low', or 'Low–Medium' when the estimate crosses a band boundary."""
    a, b = cost_band(conn, low), cost_band(conn, high)
    if a is None or b is None:
        return a or b
    return a if a == b else f"{a}–{b}"


# ------------------------------------------------------------------ criteria and weights
def get_criteria(conn: sqlite3.Connection, active_only: bool = True) -> list[dict]:
    sql = "SELECT * FROM criteria"
    if active_only:
        sql += " WHERE active = 1"
    sql += " ORDER BY sort_order"
    out = []
    for r in conn.execute(sql):
        d = dict(r)
        d["rubric"] = loads(d["rubric"], {})
        out.append(d)
    return out


def get_criterion(conn: sqlite3.Connection, key: str) -> dict:
    row = conn.execute("SELECT * FROM criteria WHERE key = ?", (key,)).fetchone()
    if row is None:
        keys = ", ".join(c["key"] for c in get_criteria(conn))
        raise NotFound(f"No criterion {key!r}. Criteria: {keys}.")
    d = dict(row)
    d["rubric"] = loads(d["rubric"], {})
    return d


def active_weight_set(conn: sqlite3.Connection) -> dict:
    """{"id", "name", "status", "weights": {criterion_key: weight}} for active criteria only."""
    ws = conn.execute("SELECT * FROM weight_sets WHERE is_active = 1").fetchone()
    if ws is None:
        raise NotFound("No active weight set. Import hub_data.json or set weights in Settings.")
    weights = {r["criterion_key"]: r["weight"] for r in conn.execute(
        """SELECT cw.criterion_key, cw.weight FROM criterion_weights cw
           JOIN criteria c ON c.key = cw.criterion_key
           WHERE cw.weight_set_id = ? AND c.active = 1 ORDER BY c.sort_order""", (ws["id"],))}
    return {"id": ws["id"], "name": ws["name"], "status": ws["status"], "note": ws["note"],
            "weights": weights}


def create_weight_set(conn: sqlite3.Connection, actor: Actor, name: str, weights: dict[str, float],
                      status: str = "proposed", activate: bool = True, note: str | None = None) -> int:
    _refuse_claude(actor, "weights")
    if status not in ("proposed", "approved", "archived"):
        raise RuleViolation("Weight set status must be proposed, approved or archived.")
    with write_tx(conn):
        known = {c["key"] for c in get_criteria(conn, active_only=False)}
        unknown = set(weights) - known
        if unknown:
            raise NotFound(f"Unknown criteria: {', '.join(sorted(unknown))}.")
        if any(w < 0 for w in weights.values()) or sum(weights.values()) <= 0:
            raise RuleViolation("Weights must be 0 or more, with at least one above 0.")
        if activate:
            conn.execute("UPDATE weight_sets SET is_active = 0 WHERE is_active = 1")
        cur = conn.execute(
            """INSERT INTO weight_sets (name, status, is_active, note, created_at, created_by)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (name, status, 1 if activate else 0, note, now_iso(), actor.who))
        ws_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO criterion_weights (weight_set_id, criterion_key, weight) VALUES (?, ?, ?)",
            [(ws_id, k, float(w)) for k, w in weights.items()])
        log_change(conn, actor, "weight_set", ws_id, "create", None,
                   {"name": name, "status": status, "active": activate, "weights": weights})
    return ws_id


def list_weight_sets(conn: sqlite3.Connection) -> list[dict]:
    out = []
    for ws in conn.execute("SELECT * FROM weight_sets ORDER BY id DESC"):
        d = dict(ws)
        d["weights"] = {r["criterion_key"]: r["weight"] for r in conn.execute(
            "SELECT criterion_key, weight FROM criterion_weights WHERE weight_set_id = ?", (ws["id"],))}
        out.append(d)
    return out


CRITERION_EDITABLE = ("label", "description", "floor", "rubric", "active", "scored_by")


def update_criterion(conn: sqlite3.Connection, actor: Actor, key: str, **fields) -> dict:
    """Edit a criterion's label, description, minimum score, rubric, who scores it, or switch it off."""
    _refuse_claude(actor, "criteria or rubrics")
    unknown = set(fields) - set(CRITERION_EDITABLE)
    if unknown:
        raise RuleViolation(f"Cannot set {', '.join(sorted(unknown))} on a criterion.")
    with write_tx(conn):
        old = get_criterion(conn, key)
        new: dict[str, Any] = {}
        for k, v in fields.items():
            if k == "rubric":
                if not isinstance(v, dict) or not all(str(s) in {"0", "1", "2", "3", "4", "5"} for s in v):
                    raise RuleViolation("A rubric maps score steps 0-5 to descriptions.")
                new[k] = {str(s): str(t).strip() for s, t in v.items() if str(t).strip()}
            elif k == "floor":
                if v is not None and not 0 <= float(v) <= 5:
                    raise RuleViolation("A minimum score must be between 0 and 5.")
                new[k] = None if v is None else float(v)
            elif k == "active":
                new[k] = 1 if v else 0
            elif k == "scored_by":
                if v not in ("anyone", "me"):
                    raise RuleViolation("scored_by must be 'anyone' or 'me'.")
                new[k] = v
            else:
                text = (v or "").strip() if isinstance(v, str) else v
                if k == "label" and not text:
                    raise RuleViolation("A criterion needs a label.")
                new[k] = text
        changed = {k: v for k, v in new.items() if old.get(k) != v}
        if changed:
            stored = {k: (dumps(v) if k == "rubric" else v) for k, v in changed.items()}
            sets = ", ".join(f"{k} = ?" for k in stored)
            conn.execute(f"UPDATE criteria SET {sets} WHERE key = ?", [*stored.values(), key])
            log_change(conn, actor, "criterion", key, "update", {k: old.get(k) for k in changed}, changed)
        return get_criterion(conn, key)


# ------------------------------------------------------------------ gate checks
def get_gate_checks(conn: sqlite3.Connection, active_only: bool = True) -> list[dict]:
    """The checks in order. With a finish date in the profile the time check is computed, not judged."""
    from .profile import get_profile
    sql = "SELECT * FROM gate_checks"
    if active_only:
        sql += " WHERE active = 1"
    rows = [dict(r) for r in conn.execute(sql + " ORDER BY sort_order")]
    for r in rows:
        if r["key"] == "timeline" and get_profile(conn)["finish_by"]:
            r["mode"] = "computed"
    return rows


def update_gate_check(conn: sqlite3.Connection, actor: Actor, key: str, **fields) -> dict:
    """Edit a gate check's wording or switch it off. Its mode (judged / computed) is fixed."""
    _refuse_claude(actor, "gate rules")
    unknown = set(fields) - {"label", "description", "active"}
    if unknown:
        raise RuleViolation(f"Cannot set {', '.join(sorted(unknown))} on a gate check.")
    with write_tx(conn):
        row = conn.execute("SELECT * FROM gate_checks WHERE key = ?", (key,)).fetchone()
        if row is None:
            raise NotFound(f"No gate check {key!r}.")
        old = dict(row)
        new = {}
        for k, v in fields.items():
            if k == "active":
                new[k] = 1 if v else 0
            else:
                new[k] = (v or "").strip() or None
        if "label" in new and not new["label"]:
            raise RuleViolation("A gate check needs a label.")
        changed = {k: v for k, v in new.items() if old.get(k) != v}
        if changed:
            sets = ", ".join(f"{k} = ?" for k in changed)
            conn.execute(f"UPDATE gate_checks SET {sets} WHERE key = ?", [*changed.values(), key])
            log_change(conn, actor, "gate_check", key, "update", {k: old.get(k) for k in changed}, changed)
        return dict(conn.execute("SELECT * FROM gate_checks WHERE key = ?", (key,)).fetchone())


def get_settings_overview(conn: sqlite3.Connection) -> dict:
    """Everything a reader needs to understand how topics are judged (used by get_settings)."""
    from .profile import is_plain
    return {
        "budget": budget(conn),
        "cost_bands": get_setting(conn, "cost_bands"),
        "weights": active_weight_set(conn),
        "criteria": get_criteria(conn),
        "gate_checks": get_gate_checks(conn),
        "topic_rules": {} if is_plain(conn) else get_setting(conn, "topic_rules"),
        "evidence_weights": get_setting(conn, "evidence_weights"),
        "simulation": get_setting(conn, "simulation"),
        "selection": get_setting(conn, "selection"),
        "evidence_quality": get_setting(conn, "evidence_quality") or {"low": 1.0, "moderate": 0.8, "high": 0.5,
                                                                      "unappraised": 1.0},
        "research_rules": get_setting(conn, "research_rules") or {"require_framing": True},
    }
