"""Read models: the full topic card, the topic list and the dashboard status."""
from __future__ import annotations

import sqlite3

from ..ranking.score import missing_criteria, point_score
from . import gaps
from .common import loads
from .ranking import topic_confidence_block, what_blocks
from .evidence import evidence_for
from .framework import STATUS_LABELS, get_cell_by_id
from .framing import question
from .plan import current_step
from .records import list_open_questions
from .scoring import current_scores, pending_reviews, score_values
from .searches import DISCONFIRMS
from .settings import active_weight_set, budget, get_criteria, get_setting
from .topics import gate_status, get_topic_row, topic_cost


def _scores_block(conn: sqlite3.Connection, topic_id: int, weights: dict[str, float]) -> dict:
    current = current_scores(conn, topic_id)
    values = score_values(conn, topic_id)
    rows = []
    for c in get_criteria(conn):
        cur = current.get(c["key"], {})
        rows.append({"key": c["key"], "label": c["label"], "weight": weights.get(c["key"], 0),
                     "scored_by_rule": c["scored_by"], "value": cur.get("value"), "status": cur.get("status"),
                     "scored_by": cur.get("scored_by"), "justification": cur.get("justification"),
                     "rubric_anchor": cur.get("rubric_anchor"), "evidence": cur.get("evidence", []),
                     "suggestion": cur.get("suggestion")})
    return {
        "criteria": rows,
        "point_score": point_score(values, weights),
        "missing": missing_criteria(values, weights),
        "unreviewed": [r["key"] for r in rows if r["status"] == "unreviewed"],
        "suggestions": [r["key"] for r in rows if r["suggestion"]],
    }


def get_topic(conn: sqlite3.Connection, code: str) -> dict:
    """Everything about one topic: the card, cost, gate, scores, evidence, searches, gap metrics."""
    t = get_topic_row(conn, code)
    weights = active_weight_set(conn)["weights"]
    cell = get_cell_by_id(conn, t["cell_id"]) if t["cell_id"] else None
    variant = conn.execute("SELECT code FROM topics WHERE id = ?", (t["variant_of"],)).fetchone() \
        if t["variant_of"] else None
    searches = [dict(r) for r in conn.execute(
        f"""SELECT code, searched_on, tool, query, hits, relevant, {DISCONFIRMS} AS is_disconfirmation
            FROM searches s WHERE topic_id = ? ORDER BY id""", (t["id"],))]
    card = {k: t[k] for k in ("code", "title", "research_question", "pathogen", "host_species", "study_design",
                              "route", "ai_gis_component", "objectives", "methods_summary", "sample_availability",
                              "sample_cost_pkr", "sample_source", "sample_size_needed", "duration_months",
                              "external_dependency", "status", "status_reason", "notes", "archived",
                              "created_at", "created_by", "updated_at")}
    card["question"] = question(conn, t)
    card["openalex_queries"] = loads(t["openalex_queries"], {})
    card["variant_of"] = variant["code"] if variant else None
    card["cell"] = None if cell is None else {
        "code": cell["code"], "tier": cell["tier_key"], "tier_label": cell["tier_label"],
        "system": cell["system_name"], "status": cell["status"]}
    from .topics import topic_lens_items
    card["lens_items"] = topic_lens_items(conn, t["id"])
    card["sources"] = [dict(r) for r in conn.execute(
        """SELECT s.code, s.kind, s.title, s.issuer, s.year, s.url, s.verified, sl.role, sl.note FROM source_links sl
           JOIN sources s ON s.id = sl.source_id WHERE sl.topic_id = ? ORDER BY s.code""", (t["id"],))]
    card["cost"] = topic_cost(conn, t)
    card["gate"] = gate_status(conn, t)
    from .opportunities import list_opportunities, topic_budget
    from .outputs import outputs_for
    card["budget"] = topic_budget(conn, t["id"])
    card["opportunities"] = list_opportunities(conn, topic=t["code"])
    card["outputs"] = outputs_for(conn, t["id"])
    card["scores"] = _scores_block(conn, t["id"], weights)
    card["evidence"] = evidence_for(conn, topic_id=t["id"])
    card["searches"] = searches
    card["disconfirmation_searches"] = sum(1 for s in searches if s["is_disconfirmation"])
    card["gap_metrics"] = gaps.latest(conn, topic_id=t["id"])
    from .literature import latest_novelty_check
    card["novelty_check"] = latest_novelty_check(conn, topic_id=t["id"])
    card["confidence"] = topic_confidence_block(conn, t["code"])
    card["blocking"] = what_blocks(conn, t)
    return card


def list_topics(conn: sqlite3.Connection, *, status: str | None = None, cell: str | None = None,
                tier: str | None = None, system: str | None = None, gate: str | None = None,
                text: str | None = None, include_archived: bool = False, limit: int = 500,
                lens_item: str | None = None, lens: str | None = None) -> list[dict]:
    """Compact rows for the topic grid and for Claude, sorted by point score (unscored last)."""
    sql = """SELECT t.*, c.code AS cell_code, c.tier_key, bs.name AS system_name
             FROM topics t
             LEFT JOIN framework_cells c ON c.id = t.cell_id
             LEFT JOIN body_systems bs ON bs.id = c.system_id"""
    where, args = [], []
    if status:
        where.append("t.status = ?")
        args.append(status)
    if cell:
        where.append("c.code = ?")
        args.append(cell.strip().upper())
    if tier:
        where.append("c.tier_key = ?")
        args.append(tier.strip().lower())
    if system:
        where.append("(lower(bs.name) = lower(?) OR lower(bs.code) = lower(?))")
        args += [system, system]
    if lens_item:
        where.append("t.id IN (SELECT tl.topic_id FROM topic_lens_items tl JOIN lens_items li ON li.id = tl.item_id "
                     "WHERE li.code = ?)")
        args.append(lens_item.strip().upper())
    if lens:
        where.append("t.id IN (SELECT tl.topic_id FROM topic_lens_items tl JOIN lens_items li ON li.id = tl.item_id "
                     "WHERE li.lens_key = ?)")
        args.append(lens.strip().lower())
    if text:
        where.append("(t.title LIKE ? OR t.research_question LIKE ? OR t.pathogen LIKE ?)")
        args += [f"%{text}%"] * 3
    if not include_archived:
        where.append("t.archived = 0")
    if where:
        sql += " WHERE " + " AND ".join(where)
    weights = active_weight_set(conn)["weights"]
    rows = []
    for t in conn.execute(sql + " ORDER BY t.id", args):
        t = dict(t)
        g = gate_status(conn, t)
        if gate and g["overall"] != gate:
            continue
        values = score_values(conn, t["id"])
        cost = topic_cost(conn, t)
        unreviewed = conn.execute(
            "SELECT count(*) FROM scores WHERE topic_id = ? AND status IN ('unreviewed', 'suggested')",
            (t["id"],)).fetchone()[0]
        rows.append({
            "code": t["code"], "title": t["title"], "cell": t["cell_code"], "tier": t["tier_key"],
            "system": t["system_name"], "design": t["study_design"], "route": t["route"], "status": t["status"],
            "gate": g["overall"], "point_score": point_score(values, weights),
            "scored": sum(k in values for k, w in weights.items() if w > 0), "criteria": sum(w > 0 for w in weights.values()),
            "awaiting_review": unreviewed, "cost_low_pkr": cost["low_pkr"], "cost_high_pkr": cost["high_pkr"],
            "cost_band": cost["band"],
            "lens_items": [r[0] for r in conn.execute(
                """SELECT li.code FROM topic_lens_items tl JOIN lens_items li ON li.id = tl.item_id
                   WHERE tl.topic_id = ? ORDER BY li.code""", (t["id"],))],
        })
    rows.sort(key=lambda r: (r["point_score"] is None, -(r["point_score"] or 0), r["code"]))
    return rows[:limit]


def get_status(conn: sqlite3.Connection) -> dict:
    """The dashboard in one call: phase, next step, counts, current leaders, what needs attention."""
    plan = get_setting(conn, "plan") or {}
    count = lambda sql: conn.execute(sql).fetchone()[0]
    topics = list_topics(conn)
    cells = {r["status"]: r["n"] for r in conn.execute(
        "SELECT status, count(*) AS n FROM framework_cells GROUP BY status")}
    leaders = [t for t in topics if t["gate"] == "pass" and t["point_score"] is not None][:5]
    weights = active_weight_set(conn)
    b = budget(conn)
    from .opportunities import upcoming_deadlines
    from .profile import get_profile
    prof = get_profile(conn)
    return {
        "phase": plan.get("current_phase"),
        "next_step": current_step(conn),
        "counts": {
            "papers": count("SELECT count(*) FROM papers WHERE archived = 0 AND staged = 0"),
            "papers_staged": count("SELECT count(*) FROM papers WHERE archived = 0 AND staged = 1"),
            "topics": len(topics),
            "searches": count("SELECT count(*) FROM searches"),
            "research_gaps": count("SELECT count(*) FROM research_gaps"),
            "decisions": count("SELECT count(*) FROM decisions"),
            "open_questions": len(list_open_questions(conn, "open")),
            "cells": {} if prof["plain"] else {STATUS_LABELS[k]: cells.get(k, 0) for k in STATUS_LABELS},
            "topics_by_gate": {g: sum(1 for t in topics if t["gate"] == g) for g in ("pass", "pending", "fail")},
        },
        "leaders_by_point_score": [{k: t[k] for k in ("code", "title", "point_score", "cell")} for t in leaders],
        "needs_attention": {
            "scores_awaiting_review": len(pending_reviews(conn)),
            "topics_missing_scores": sum(1 for t in topics if t["point_score"] is None),
            "topics_with_pending_gate": sum(1 for t in topics if t["gate"] == "pending"),
        },
        "weights": {"name": weights["name"], "status": weights["status"], "weights": weights["weights"]},
        "budget": b,
        "deadlines": upcoming_deadlines(conn),
        "profile": {k: prof[k] for k in ("student", "degree", "programme", "university", "supervisor", "country_name",
                                         "currency", "field_pack")},
        "note": "Point scores only; get_rankings gives the robust order (simulation and confidence).",
    }
