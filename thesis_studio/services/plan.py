"""The plan: phases, the current phase and the next step."""
from __future__ import annotations

import sqlite3

from ..db.connection import write_tx
from .audit import diff, log_change
from .common import Actor, NotFound, RuleViolation, clean, row_to_dict
from .settings import get_setting, set_setting

PHASE_STATUSES = ("todo", "next", "current", "done")
PHASE_FIELDS = ("name", "period", "status", "work", "output")


def current_step(conn: sqlite3.Connection) -> str | None:
    """The step the student wrote. Where a plain subject still has the app's own first step, it moves on with the topics."""
    from ..research import packs
    from .cards import list_topics, pending_reviews
    from .profile import get_profile
    step = (get_setting(conn, "plan") or {}).get("next_step")
    p = get_profile(conn)
    if not p["plain"] or step != packs.load(p["field_pack"])["next_step"]:
        return step
    topics = [t for t in list_topics(conn) if t["status"] != "dropped"]
    if not topics:
        return step
    if pending_reviews(conn) or any(t["gate"] == "pending" or t["point_score"] is None for t in topics):
        return "Open each topic, then settle its checks and scores."
    return "Compare your topics, then export the page for your supervisor."


def get_plan(conn: sqlite3.Connection) -> dict:
    plan = get_setting(conn, "plan") or {}
    phases = [dict(r) for r in conn.execute("SELECT * FROM phases ORDER BY sort_order")]
    return {"current_phase": plan.get("current_phase"), "next_step": current_step(conn), "phases": phases}


def set_plan(conn: sqlite3.Connection, actor: Actor, current_phase: str | None = None,
             next_step: str | None = None) -> dict:
    plan = dict(get_setting(conn, "plan") or {})
    if current_phase is not None:
        plan["current_phase"] = clean(current_phase)
    if next_step is not None and clean(next_step) != current_step(conn):       # unchanged: keep it moving on
        plan["next_step"] = clean(next_step)
    set_setting(conn, actor, "plan", plan)
    return get_plan(conn)


def update_phase(conn: sqlite3.Connection, actor: Actor, phase_id: int, **fields) -> dict:
    if actor.is_claude:
        raise RuleViolation("Claude cannot edit the plan; ask the student.")
    unknown = set(fields) - set(PHASE_FIELDS)
    if unknown:
        raise RuleViolation(f"Cannot set {', '.join(sorted(unknown))} on a phase.")
    with write_tx(conn):
        phase = row_to_dict(conn.execute("SELECT * FROM phases WHERE id = ?", (phase_id,)).fetchone())
        if phase is None:
            raise NotFound(f"No phase {phase_id}.")
        new = {k: clean(v) for k, v in fields.items() if v is not None}
        if "status" in new and new["status"] not in PHASE_STATUSES:
            raise RuleViolation(f"Phase status must be one of {', '.join(PHASE_STATUSES)}.")
        if "name" in new and not new["name"]:
            raise RuleViolation("A phase needs a name.")
        before, after = diff(phase, {**phase, **new})
        if after:
            sets = ", ".join(f"{k} = ?" for k in after)
            conn.execute(f"UPDATE phases SET {sets} WHERE id = ?", [*after.values(), phase_id])
            log_change(conn, actor, "phase", phase_id, "update", before, after)
        return row_to_dict(conn.execute("SELECT * FROM phases WHERE id = ?", (phase_id,)).fetchone())
