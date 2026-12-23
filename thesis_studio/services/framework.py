"""The disease map: severity tier × body system, with a status and evidence notes per cell."""
from __future__ import annotations

import sqlite3

from ..db.connection import write_tx
from .audit import diff, log_change
from .common import Actor, NotFound, RuleViolation, clean, now_iso, row_to_dict
from .profile import refuse_plain

CELL_STATUSES = ("to_verify", "verified", "promising", "dropped")
CELL_TEXT_FIELDS = ("examples", "burden_note", "research_volume_note", "sample_sources_note",
                    "test_cost_note", "summary")
STATUS_LABELS = {"to_verify": "to verify", "verified": "verified", "promising": "promising", "dropped": "dropped"}


def normalize_cell_status(status: str) -> str:
    s = (status or "").strip().lower().replace(" ", "_").replace("-", "_")
    if s not in CELL_STATUSES:
        raise RuleViolation(f"Cell status must be one of: to verify, verified, promising, dropped (got {status!r}).")
    return s


def cell_code(system_code: str, tier_key: str) -> str:
    return f"{system_code}-{tier_key[0].upper()}"


def _cell_query() -> str:
    return """SELECT fc.*, t.label AS tier_label, bs.name AS system_name, bs.code AS system_code
              FROM framework_cells fc
              JOIN tiers t ON t.key = fc.tier_key
              JOIN body_systems bs ON bs.id = fc.system_id"""


def get_cell(conn: sqlite3.Connection, code: str) -> dict:
    row = conn.execute(_cell_query() + " WHERE fc.code = ?", ((code or "").strip().upper(),)).fetchone()
    if row is None:
        refuse_plain(conn)
        raise NotFound(f"No topic-map cell {code!r}. Cell codes are the row code, a dash and the column letter "
                       "(for example GI-I). Call get_framework to list them.")
    return dict(row)


def get_cell_by_id(conn: sqlite3.Connection, cell_id: int) -> dict:
    return row_to_dict(conn.execute(_cell_query() + " WHERE fc.id = ?", (cell_id,)).fetchone())


def find_cell(conn: sqlite3.Connection, tier: str, system: str) -> dict | None:
    """Look a cell up by tier key/label and system name/code (case-insensitive)."""
    row = conn.execute(
        _cell_query() + """ WHERE (lower(t.key) = lower(?) OR lower(t.label) = lower(?))
                            AND (lower(bs.name) = lower(?) OR lower(bs.code) = lower(?))""",
        (tier, tier, system, system)).fetchone()
    return row_to_dict(row)


def get_framework(conn: sqlite3.Connection) -> dict:
    tiers = [dict(r) for r in conn.execute("SELECT * FROM tiers ORDER BY sort_order")]
    systems = [dict(r) for r in conn.execute("SELECT * FROM body_systems ORDER BY sort_order")]
    counts = {r["cell_id"]: r["n"] for r in conn.execute(
        "SELECT cell_id, count(*) AS n FROM topics WHERE archived = 0 GROUP BY cell_id")}
    papers = {r["cell_id"]: r["n"] for r in conn.execute(
        "SELECT cell_id, count(DISTINCT paper_id) AS n FROM evidence_links WHERE cell_id IS NOT NULL GROUP BY cell_id")}
    cells = []
    for r in conn.execute(_cell_query() + " ORDER BY bs.sort_order, t.sort_order"):
        d = dict(r)
        d["topic_count"] = counts.get(d["id"], 0)
        d["paper_count"] = papers.get(d["id"], 0)
        cells.append(d)
    status_counts = {s: 0 for s in CELL_STATUSES}
    for c in cells:
        status_counts[c["status"]] += 1
    from .profile import field_info
    return {"tiers": tiers, "systems": systems, "cells": cells, "status_counts": status_counts,
            "map": field_info(conn)}


def update_cell(conn: sqlite3.Connection, actor: Actor, code: str, **fields) -> dict:
    """Change a cell's status and/or notes. A status change needs a reason (actor.reason)."""
    allowed = set(CELL_TEXT_FIELDS) | {"status"}
    unknown = set(fields) - allowed
    if unknown:
        raise RuleViolation(f"Cannot set {', '.join(sorted(unknown))} on a cell. "
                            f"Allowed: {', '.join(sorted(allowed))}.")
    with write_tx(conn):
        cell = get_cell(conn, code)
        changes = {}
        for k, v in fields.items():
            if v is None:
                continue
            changes[k] = normalize_cell_status(v) if k == "status" else clean(v)
        if "status" in changes and changes["status"] != cell["status"] and not clean(actor.reason):
            raise RuleViolation("Changing a cell's status needs a reason (what the evidence showed).")
        before, after = diff(cell, {**cell, **changes})
        if not after:
            return cell
        sets = ", ".join(f"{k} = ?" for k in after)
        conn.execute(f"UPDATE framework_cells SET {sets}, updated_at = ? WHERE id = ?",
                     [*after.values(), now_iso(), cell["id"]])
        log_change(conn, actor, "cell", cell["code"], "update", before, after)
        return get_cell(conn, code)
