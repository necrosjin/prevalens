"""A topic's framed research question, the check that its design can answer it, and its sample plan.

The sample plan feeds the cost: cost items marked "per sample" or "per cluster" take their quantity
from the plan, so changing the sample size changes the cost and the budget check at once.
"""
from __future__ import annotations

import sqlite3

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from ..db.connection import write_tx
from ..research import design as D
from ..research import samplesize as S
from .audit import diff, log_change
from .common import Actor, RuleViolation, clean, dumps, loads, now_iso
from .profile import METHOD_NOT_CHECKED, is_plain
from .settings import budget
from .topics import _validation_message, cost_items, get_topic_row, topic_cost

FIELDS = ("question_type", "population", "setting", "time_frame", "exposure", "comparator", "outcome",
          "outcome_measurement", "measure", "hypothesis", "secondary", "unit", "design", "sampling")
VOCAB = {"question_type": D.QUESTION_TYPES, "measure": D.MEASURES, "unit": D.UNITS, "design": D.DESIGNS,
         "sampling": D.SAMPLING}
UNIT_PLURAL = D.UNITS_PLURAL


class FramingIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    question_type: str | None = None
    population: str | None = None
    setting: str | None = None
    time_frame: str | None = None
    exposure: str | None = None
    comparator: str | None = None
    outcome: str | None = None
    outcome_measurement: str | None = None
    measure: str | None = None
    hypothesis: str | None = None
    secondary: str | None = None
    unit: str | None = None
    design: str | None = None
    sampling: str | None = None

    @field_validator("*")
    @classmethod
    def _vocab(cls, v, info):
        if isinstance(v, str) and not v:
            return None
        allowed = VOCAB.get(info.field_name)
        if v is not None and allowed is not None and v not in allowed:
            raise ValueError(f"must be one of: {', '.join(allowed)}")
        return v


# ------------------------------------------------------------------ reading
def _row(conn: sqlite3.Connection, topic_id: int) -> dict | None:
    r = conn.execute("SELECT * FROM topic_framing WHERE topic_id = ?", (topic_id,)).fetchone()
    return dict(r) if r else None


def plan_of(conn: sqlite3.Connection, topic_id: int) -> dict:
    row = _row(conn, topic_id)
    return loads(row["sample_plan"], {}) if row else {}


def framing_of(row: dict | None) -> D.Framing:
    if row is None:
        return D.Framing()
    return D.Framing(**{k: row[k] for k in FIELDS}, sample_plan=loads(row["sample_plan"], {}) or {})


def verdict(conn: sqlite3.Connection, topic: dict) -> tuple[str | None, str | None]:
    """(verdict, a short note for the ranking) — (None, ...) when the topic has not been framed at all."""
    if is_plain(conn):
        return "not_checked", METHOD_NOT_CHECKED
    row = _row(conn, topic["id"])
    if row is None or not any(row[k] for k in FIELDS):
        return None, "research question not framed yet"
    c = D.check(framing_of(row))
    if c["verdict"] == "does_not_fit":
        errors = [i["message"] for i in c["issues"] if i["level"] == "error"]
        return c["verdict"], "design does not fit the question: " + " ".join(errors)
    if c["verdict"] == "incomplete":
        return c["verdict"], "question not fully framed; missing " + "; ".join(c["missing"])
    return c["verdict"], D.VERDICT_TEXT[c["verdict"]]


def question(conn: sqlite3.Connection, topic: dict) -> str | None:
    """The research question as a sentence: the one typed on the topic, else the framed fields written out."""
    return clean(topic["research_question"]) or \
        (None if is_plain(conn) else D.sentence(framing_of(_row(conn, topic["id"]))))


def cost_link(conn: sqlite3.Connection, topic: dict, plan: dict | None = None) -> dict:
    """How the cost depends on the sample size, and how many samples the budget could pay for."""
    plan = plan_of(conn, topic["id"]) if plan is None else plan
    items = cost_items(conn, topic["id"])
    per = {"samples": [0.0, 0.0], "clusters": [0.0, 0.0], None: [0.0, 0.0]}
    for i in items:
        if i["scales_with"]:
            per[i["scales_with"]][0] += i["per_unit"] * i["unit_cost_low_pkr"]
            per[i["scales_with"]][1] += i["per_unit"] * i["unit_cost_high_pkr"]
        else:
            per[None][0] += i["quantity"] * i["unit_cost_low_pkr"]
            per[None][1] += i["quantity"] * i["unit_cost_high_pkr"]
    from .opportunities import topic_budget
    b = topic_budget(conn, topic["id"])["total"]
    affordable = None
    if b is not None and per["samples"][1] > 0:
        m = plan.get("cluster_size")
        per_sample = per["samples"][1] + (per["clusters"][1] / m if m and per["clusters"][1] else 0)
        left = b - per[None][1]
        affordable = max(0, int(left // per_sample)) if per_sample else None
    cost = topic_cost(conn, topic) if items else None
    return {"linked_items": sum(1 for i in items if i["scales_with"]),
            "fixed_pkr": {"low": per[None][0], "high": per[None][1]},
            "per_sample_pkr": {"low": per["samples"][0], "high": per["samples"][1]},
            "per_cluster_pkr": {"low": per["clusters"][0], "high": per["clusters"][1]},
            "budget_pkr": b, "affordable_samples": affordable,
            "total_pkr": {"low": cost["low_pkr"], "high": cost["high_pkr"]} if cost else None,
            "within_budget": (cost["high_pkr"] <= b) if cost and b is not None else None}


def get_framing(conn: sqlite3.Connection, code: str) -> dict:
    topic = get_topic_row(conn, code)
    row = _row(conn, topic["id"])
    f = framing_of(row)
    plan = f.sample_plan or None
    v, note = verdict(conn, topic)
    return {"topic": topic["code"], "framed": v is not None,
            "fields": {k: getattr(f, k) for k in FIELDS}, "sample_plan": plan,
            "check": D.check(f), "verdict": v, "verdict_note": note,
            "suggested_methods": list(D.SAMPLE_METHODS_FOR.get(f.question_type or "", [])),
            "needs_sample_size": f.design in D.SAMPLE_SIZE_DESIGNS,
            "cost_link": cost_link(conn, topic, f.sample_plan),
            "updated_at": row["updated_at"] if row else None, "updated_by": row["updated_by"] if row else None}


# ------------------------------------------------------------------ writing
def _ensure_row(conn: sqlite3.Connection, topic_id: int, actor: Actor) -> dict:
    row = _row(conn, topic_id)
    if row is None:
        conn.execute("INSERT INTO topic_framing (topic_id, updated_at, updated_by) VALUES (?, ?, ?)",
                     (topic_id, now_iso(), actor.who))
        row = _row(conn, topic_id)
    return row


def set_framing(conn: sqlite3.Connection, actor: Actor, code: str, changes: dict) -> dict:
    """Change some or all framing fields. An empty string clears a field."""
    try:
        fields = FramingIn.model_validate(changes).model_dump(exclude_unset=True)
    except ValidationError as e:
        raise RuleViolation(_validation_message("Research question", e)) from None
    with write_tx(conn):
        topic = get_topic_row(conn, code)
        existed = _row(conn, topic["id"]) is not None
        row = _ensure_row(conn, topic["id"], actor)
        before, after = diff({k: row[k] for k in FIELDS}, {**{k: row[k] for k in FIELDS}, **fields})
        if after:
            sets = ", ".join(f"{k} = ?" for k in after)
            conn.execute(f"UPDATE topic_framing SET {sets}, updated_at = ?, updated_by = ? WHERE topic_id = ?",
                         [*after.values(), now_iso(), actor.who, topic["id"]])
            conn.execute("UPDATE topics SET updated_at = ? WHERE id = ?", (now_iso(), topic["id"]))
            log_change(conn, actor, "framing", topic["code"], "update" if existed else "create", before, after)
    return get_framing(conn, code)


def _relink(conn: sqlite3.Connection, topic_id: int, plan: dict) -> list[dict]:
    """Set the quantity of every linked cost item from the plan. Returns what changed."""
    changed = []
    for i in cost_items(conn, topic_id):
        if not i["scales_with"]:
            continue
        units = plan.get("n_total") if i["scales_with"] == "samples" else plan.get("clusters")
        if not units:
            raise RuleViolation(f"Cost item '{i['description']}' is charged per "
                                f"{'cluster' if i['scales_with'] == 'clusters' else 'sample'}, but the sample plan has no "
                                f"{'clusters (give units per cluster)' if i['scales_with'] == 'clusters' else 'sample size'}.")
        qty = units * i["per_unit"]
        if qty != i["quantity"]:
            conn.execute("UPDATE cost_items SET quantity = ? WHERE id = ?", (qty, i["id"]))
            changed.append({"item": i["description"], "from": i["quantity"], "to": qty})
    return changed


def calculate(method: str, inputs: dict, unit: str | None = None) -> dict:
    try:
        return S.calculate(method, inputs, UNIT_PLURAL.get(unit or "", "units"))
    except S.SampleSizeError as e:
        raise RuleViolation(str(e)) from None


def set_sample_plan(conn: sqlite3.Connection, actor: Actor, code: str, method: str, inputs: dict) -> dict:
    """Calculate and save the topic's sample size; linked cost items follow it."""
    with write_tx(conn):
        topic = get_topic_row(conn, code)
        existed = _row(conn, topic["id"]) is not None
        row = _ensure_row(conn, topic["id"], actor)
        result = calculate(method, inputs, row["unit"])
        plan = {k: result[k] for k in ("method", "label", "inputs", "groups", "n_total", "design_effect",
                                        "cluster_size", "clusters", "writeup", "reference", "warnings")}
        plan["calculated_at"] = now_iso()
        old = loads(row["sample_plan"], {}) or {}
        conn.execute("UPDATE topic_framing SET sample_plan = ?, updated_at = ?, updated_by = ? WHERE topic_id = ?",
                     (dumps(plan), now_iso(), actor.who, topic["id"]))
        costs = _relink(conn, topic["id"], plan)
        size_text = f"{plan['n_total']} ({result['label'].lower()})"
        conn.execute("UPDATE topics SET sample_size_needed = ?, updated_at = ? WHERE id = ?",
                     (size_text, now_iso(), topic["id"]))
        summary = lambda p: {k: p.get(k) for k in ("method", "inputs", "n_total", "clusters")} if p else None
        log_change(conn, actor, "sample_plan", topic["code"], "update" if (existed and old) else "create",
                   summary(old), {**summary(plan), "cost_quantities_changed": costs} if costs else summary(plan))
    return {**get_framing(conn, code), "calculation": result}


def clear_sample_plan(conn: sqlite3.Connection, actor: Actor, code: str) -> dict:
    """Remove the sample plan. Linked cost items keep their last quantity but stop following it."""
    with write_tx(conn):
        topic = get_topic_row(conn, code)
        row = _row(conn, topic["id"])
        old = loads(row["sample_plan"], {}) if row else {}
        if not old:
            return get_framing(conn, code)
        conn.execute("UPDATE topic_framing SET sample_plan = '{}', updated_at = ?, updated_by = ? WHERE topic_id = ?",
                     (now_iso(), actor.who, topic["id"]))
        unlinked = conn.execute("UPDATE cost_items SET scales_with = NULL WHERE topic_id = ? AND scales_with IS NOT NULL",
                                (topic["id"],)).rowcount
        log_change(conn, actor, "sample_plan", topic["code"], "delete",
                   {k: old.get(k) for k in ("method", "inputs", "n_total", "clusters")},
                   {"cost_items_unlinked": unlinked} if unlinked else None)
    return get_framing(conn, code)
