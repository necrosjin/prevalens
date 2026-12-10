"""Scores and their review lifecycle.

- Claude proposes. With no score yet (or only an unreviewed one), the proposal becomes the
  current score, marked ``unreviewed``: it counts, but lowers confidence and keeps the topic
  out of the final 3 until you review it.
- Once you have set or accepted a score (``reviewed``), Claude's later proposals are stored as
  ``suggested`` and do not count until you accept them.
- "Your interest" (and any criterion marked scored_by = me) is scored by you only.
- Claude's scores need a justification, the rubric step they match, and at least one paper.
  Your scores need a justification.
- Old values are kept as ``superseded`` or ``rejected``; nothing is deleted.
"""
from __future__ import annotations

import sqlite3

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from ..db.connection import write_tx
from .audit import log_change
from .common import Actor, NotFound, RuleViolation, StudioError, clean, now_iso, row_to_dict, savepoint
from .papers import resolve_paper_ids
from .settings import get_criteria, get_criterion
from .topics import get_topic_row

CURRENT = ("unreviewed", "reviewed")


class ScoreIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    criterion: str
    value: float = Field(ge=0, le=5, description="0 to 5, in steps of 0.5")
    justification: str = Field(min_length=1)
    rubric_anchor: int | None = Field(default=None, ge=0, le=5,
                                      description="The rubric step (0-5) this score matches")
    evidence: list[str] = Field(default_factory=list, description="Paper codes backing the score")

    @field_validator("value")
    @classmethod
    def _half_steps(cls, v: float) -> float:
        if abs(v * 2 - round(v * 2)) > 1e-9:
            raise ValueError("scores go in steps of 0.5")
        return float(v)


def _parse(s: ScoreIn | dict) -> ScoreIn:
    if isinstance(s, ScoreIn):
        return s
    try:
        return ScoreIn.model_validate(s)
    except ValidationError as e:
        raise RuleViolation("Score not valid: " + "; ".join(
            f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())) from None


def _current(conn: sqlite3.Connection, topic_id: int, criterion: str) -> dict | None:
    return row_to_dict(conn.execute(
        "SELECT * FROM scores WHERE topic_id = ? AND criterion_key = ? AND status IN ('unreviewed', 'reviewed')",
        (topic_id, criterion)).fetchone())


def _suggestion(conn: sqlite3.Connection, topic_id: int, criterion: str) -> dict | None:
    return row_to_dict(conn.execute(
        """SELECT * FROM scores WHERE topic_id = ? AND criterion_key = ? AND status = 'suggested'
           ORDER BY id DESC LIMIT 1""", (topic_id, criterion)).fetchone())


def _insert(conn: sqlite3.Connection, topic: dict, s: ScoreIn, scored_by: str, status: str,
            paper_ids: list[int]) -> int:
    ts = now_iso()
    cur = conn.execute(
        """INSERT INTO scores (topic_id, criterion_key, value, justification, rubric_anchor, scored_by,
                               status, created_at, reviewed_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (topic["id"], s.criterion, s.value, s.justification, s.rubric_anchor, scored_by, status, ts,
         ts if status == "reviewed" else None))
    score_id = cur.lastrowid
    conn.executemany("INSERT OR IGNORE INTO score_evidence (score_id, paper_id) VALUES (?, ?)",
                     [(score_id, pid) for pid in paper_ids])
    # A paper cited for a score is evidence for the topic: make sure it is linked.
    for pid in paper_ids:
        if not conn.execute("SELECT 1 FROM evidence_links WHERE paper_id = ? AND topic_id = ?",
                            (pid, topic["id"])).fetchone():
            conn.execute(
                """INSERT INTO evidence_links (paper_id, topic_id, role, note, created_at, created_by)
                   VALUES (?, ?, 'context', ?, ?, ?)""",
                (pid, topic["id"], f"Cited for the {s.criterion} score", ts, scored_by))
    return score_id


def _set_status(conn: sqlite3.Connection, score_id: int, status: str) -> None:
    conn.execute("UPDATE scores SET status = ? WHERE id = ?", (status, score_id))


def _summary(s: ScoreIn, status: str) -> dict:
    return {"criterion": s.criterion, "value": s.value, "status": status, "justification": s.justification,
            "rubric_anchor": s.rubric_anchor, "evidence": [e.upper() for e in s.evidence]}


def propose_scores(conn: sqlite3.Connection, actor: Actor, topic_code: str,
                   scores: list[ScoreIn | dict]) -> list[dict]:
    """Claude's proposals (also usable by the app on Claude's behalf). Each criterion is handled on its
    own; one rejected score does not block the others."""
    if actor.is_me:
        raise RuleViolation("Use set_score for your own scores.")
    results = []
    with write_tx(conn):
        topic = get_topic_row(conn, topic_code)
        for raw in scores:
            try:
                s = _parse(raw)
                criterion = get_criterion(conn, s.criterion)
                if not criterion["active"]:
                    raise RuleViolation(f"Criterion {s.criterion} is not in use.")
                if criterion["scored_by"] == "me":
                    raise RuleViolation(f"'{criterion['label']}' is scored by the student only.")
                if s.rubric_anchor is None:
                    raise RuleViolation("Say which rubric step (0-5) the score matches (rubric_anchor).")
                if not s.evidence:
                    raise RuleViolation("Claude's scores need at least one supporting paper (evidence).")
                with savepoint(conn):
                    paper_ids = resolve_paper_ids(conn, s.evidence)
                    current = _current(conn, topic["id"], s.criterion)
                    if current and current["status"] == "reviewed":
                        old = _suggestion(conn, topic["id"], s.criterion)
                        if old:
                            _set_status(conn, old["id"], "superseded")
                        _insert(conn, topic, s, "claude", "suggested", paper_ids)
                        status = "suggested"
                        message = (f"The student's reviewed score ({current['value']:g}) stands; "
                                   "this is stored as a suggestion for review.")
                    else:
                        if current:
                            _set_status(conn, current["id"], "superseded")
                        _insert(conn, topic, s, "claude", "unreviewed", paper_ids)
                        status = "unreviewed"
                        message = "Counts now; marked unreviewed until the student reviews it."
                    log_change(conn, actor, "score", f"{topic['code']}:{s.criterion}", "create",
                               None if not current else {"value": current["value"], "status": current["status"]},
                               _summary(s, status))
                results.append({"criterion": s.criterion, "status": status, "message": message})
            except StudioError as e:
                crit = raw.get("criterion") if isinstance(raw, dict) else getattr(raw, "criterion", None)
                results.append({"criterion": crit, "status": "error", "message": str(e)})
    return results


def set_score(conn: sqlite3.Connection, actor: Actor, topic_code: str, score: ScoreIn | dict) -> dict:
    """Your own score: counts immediately as reviewed. Pending suggestions for it are closed."""
    if not actor.is_me:
        raise RuleViolation("Only the student sets reviewed scores; Claude uses propose_scores.")
    s = _parse(score)
    with write_tx(conn):
        topic = get_topic_row(conn, topic_code)
        get_criterion(conn, s.criterion)
        paper_ids = resolve_paper_ids(conn, s.evidence)
        current = _current(conn, topic["id"], s.criterion)
        if current:
            _set_status(conn, current["id"], "superseded")
        conn.execute("""UPDATE scores SET status = 'superseded'
                        WHERE topic_id = ? AND criterion_key = ? AND status = 'suggested'""",
                     (topic["id"], s.criterion))
        _insert(conn, topic, s, "me", "reviewed", paper_ids)
        log_change(conn, actor, "score", f"{topic['code']}:{s.criterion}", "create" if not current else "update",
                   None if not current else {"value": current["value"], "status": current["status"]},
                   _summary(s, "reviewed"))
        return current_scores(conn, topic["id"])[s.criterion]


def review_score(conn: sqlite3.Connection, actor: Actor, topic_code: str, criterion: str,
                 accept: bool) -> dict | None:
    """Accept or reject Claude's pending suggestion if there is one, otherwise Claude's unreviewed score.

    Rejecting the only score leaves the criterion unscored (the topic then cannot be ranked).
    """
    if not actor.is_me:
        raise RuleViolation("Only the student reviews scores.")
    with write_tx(conn):
        topic = get_topic_row(conn, topic_code)
        get_criterion(conn, criterion)
        current = _current(conn, topic["id"], criterion)
        suggestion = _suggestion(conn, topic["id"], criterion)
        target = suggestion or (current if current and current["status"] == "unreviewed" else None)
        if target is None:
            raise RuleViolation(f"Nothing to review for {topic['code']} / {criterion}.")
        ts = now_iso()
        if accept:
            if suggestion and current:
                _set_status(conn, current["id"], "superseded")
            conn.execute("UPDATE scores SET status = 'reviewed', reviewed_at = ? WHERE id = ?", (ts, target["id"]))
        else:
            conn.execute("UPDATE scores SET status = 'rejected', reviewed_at = ? WHERE id = ?", (ts, target["id"]))
        log_change(conn, actor, "score", f"{topic['code']}:{criterion}", "update",
                   {"value": target["value"], "status": target["status"]},
                   {"value": target["value"], "status": "reviewed" if accept else "rejected"})
        return current_scores(conn, topic["id"]).get(criterion)


def _evidence_codes(conn: sqlite3.Connection, score_id: int) -> list[str]:
    return [r["code"] for r in conn.execute(
        """SELECT p.code FROM score_evidence se JOIN papers p ON p.id = se.paper_id
           WHERE se.score_id = ? ORDER BY p.code""", (score_id,))]


def current_scores(conn: sqlite3.Connection, topic_id: int) -> dict[str, dict]:
    """{criterion: {value, status, scored_by, justification, rubric_anchor, evidence, suggestion}}"""
    out: dict[str, dict] = {}
    for r in conn.execute(
            """SELECT * FROM scores WHERE topic_id = ? AND status IN ('unreviewed', 'reviewed', 'suggested')
               ORDER BY id""", (topic_id,)):
        d = dict(r)
        d["evidence"] = _evidence_codes(conn, d["id"])
        if d["status"] == "suggested":
            out.setdefault(d["criterion_key"], {"value": None, "status": None})["suggestion"] = {
                k: d[k] for k in ("value", "justification", "rubric_anchor", "evidence", "created_at")}
        else:
            entry = out.setdefault(d["criterion_key"], {})
            entry.update({k: d[k] for k in ("value", "status", "scored_by", "justification", "rubric_anchor",
                                            "evidence", "created_at", "reviewed_at")})
    for entry in out.values():
        entry.setdefault("suggestion", None)
    return out


def score_values(conn: sqlite3.Connection, topic_id: int) -> dict[str, float]:
    """Only the scores that count (unreviewed or reviewed)."""
    return {r["criterion_key"]: r["value"] for r in conn.execute(
        "SELECT criterion_key, value FROM scores WHERE topic_id = ? AND status IN ('unreviewed', 'reviewed')",
        (topic_id,))}


def pending_reviews(conn: sqlite3.Connection, limit: int = 200) -> list[dict]:
    """Claude's scores waiting for your review: unreviewed current scores and suggestions."""
    return [dict(r) for r in conn.execute(
        """SELECT t.code AS topic, t.title, s.criterion_key AS criterion, s.value, s.status, s.justification,
                  s.created_at
           FROM scores s JOIN topics t ON t.id = s.topic_id
           WHERE s.status IN ('unreviewed', 'suggested') AND t.archived = 0
           ORDER BY s.created_at LIMIT ?""", (limit,))]


def criteria_keys(conn: sqlite3.Connection) -> list[str]:
    return [c["key"] for c in get_criteria(conn)]
