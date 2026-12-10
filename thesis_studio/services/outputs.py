"""The outputs plan: what a topic should produce beyond the thesis (papers, a review, a conference talk,
a dataset, code, a policy brief). It feeds the final-three report, and it is a good test of a topic: one
that yields only the thesis is weaker than one that yields a paper and a dataset."""
from __future__ import annotations

import sqlite3

from pydantic import BaseModel, Field, ValidationError, field_validator

from ..db.connection import write_tx
from .audit import log_change
from .common import Actor, RuleViolation, now_iso

KINDS = {"paper": "Research paper", "review": "Review paper", "conference": "Conference talk", "poster": "Poster",
         "dataset": "Dataset", "code": "Code or tool", "protocol": "Protocol", "policy_brief": "Policy brief",
         "thesis_chapter": "Thesis chapter", "other": "Other"}
STATUSES = ("planned", "drafting", "submitted", "accepted", "published", "dropped")


class OutputIn(BaseModel):
    kind: str
    title: str = Field(min_length=1)
    target: str | None = None
    due: str | None = None
    status: str = "planned"
    notes: str | None = None

    @field_validator("kind")
    @classmethod
    def _kind(cls, v):
        if v not in KINDS:
            raise ValueError(f"must be one of: {', '.join(KINDS)}")
        return v

    @field_validator("status")
    @classmethod
    def _status(cls, v):
        if v not in STATUSES:
            raise ValueError(f"must be one of: {', '.join(STATUSES)}")
        return v

    @field_validator("title", "target", "due", "notes")
    @classmethod
    def _strip(cls, v):
        return " ".join(v.split()) if isinstance(v, str) else v


def outputs_for(conn: sqlite3.Connection, topic_id: int) -> list[dict]:
    rows = [dict(r) for r in conn.execute("SELECT * FROM topic_outputs WHERE topic_id = ? ORDER BY sort_order, id",
                                          (topic_id,))]
    for r in rows:
        r["kind_label"] = KINDS.get(r["kind"], r["kind"])
    return rows


def set_outputs(conn: sqlite3.Connection, actor: Actor, topic: str, items: list[dict]) -> list[dict]:
    """Replace a topic's outputs plan. Claude may draft it; the student's later edits are kept in the history."""
    from .topics import _validation_message, get_topic_row
    try:
        parsed = [OutputIn.model_validate(i) for i in items or []]
    except ValidationError as e:
        raise RuleViolation(_validation_message("Output", e)) from None
    if len(parsed) > 20:
        raise RuleViolation("Keep the outputs plan to 20 items or fewer.")
    with write_tx(conn):
        t = get_topic_row(conn, topic)
        before = [{k: o[k] for k in ("kind", "title", "target", "due", "status", "notes")} for o in outputs_for(conn, t["id"])]
        after = [p.model_dump() for p in parsed]
        if before == after:
            return outputs_for(conn, t["id"])
        conn.execute("DELETE FROM topic_outputs WHERE topic_id = ?", (t["id"],))
        ts = now_iso()
        for i, p in enumerate(parsed):
            conn.execute("""INSERT INTO topic_outputs (topic_id, kind, title, target, due, status, notes, sort_order,
                                                       created_at, created_by, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                         (t["id"], p.kind, p.title, p.target, p.due, p.status, p.notes, i, ts, actor.who, ts))
        log_change(conn, actor, "outputs_plan", t["code"], "update", {"outputs": before}, {"outputs": after})
        return outputs_for(conn, t["id"])
