"""Decisions, open questions, supervisor meetings and free notes."""
from __future__ import annotations

import sqlite3

from ..db.connection import write_tx
from .audit import log_change
from .common import Actor, NotFound, RuleViolation, clean, next_code, now_iso, require_text, row_to_dict, today_iso

QUESTION_STATUSES = ("open", "later", "done")


# ------------------------------------------------------------------ decisions
def add_decision(conn: sqlite3.Connection, actor: Actor, decision: str, rationale: str | None = None,
                 decided_on: str | None = None, topic: str | None = None) -> str:
    decision = require_text(decision, "The decision")
    with write_tx(conn):
        topic_id = None
        if topic:
            row = conn.execute("SELECT id FROM topics WHERE code = ?", (topic.strip().upper(),)).fetchone()
            if row is None:
                raise NotFound(f"No topic {topic!r}.")
            topic_id = row["id"]
        code = next_code(conn, "decisions", "D", 3)
        values = (code, decided_on or today_iso(), decision, clean(rationale), topic_id, now_iso(), actor.who)
        conn.execute("""INSERT INTO decisions (code, decided_on, decision, rationale, topic_id, created_at, created_by)
                        VALUES (?, ?, ?, ?, ?, ?, ?)""", values)
        log_change(conn, actor, "decision", code, "create", None,
                   {"decided_on": values[1], "decision": decision, "rationale": clean(rationale), "topic": topic})
        return code


def update_decision(conn: sqlite3.Connection, actor: Actor, code: str, *, decision: str | None = None,
                    rationale: str | None = None, decided_on: str | None = None) -> dict:
    """Correct a decision's wording, reason or date (the history keeps the old text)."""
    if actor.is_claude:
        raise RuleViolation("Claude cannot edit recorded decisions; add a new decision instead.")
    with write_tx(conn):
        row = row_to_dict(conn.execute("SELECT * FROM decisions WHERE code = ?", ((code or "").strip().upper(),)).fetchone())
        if row is None:
            raise NotFound(f"No decision {code!r}.")
        new = {}
        if decision is not None:
            new["decision"] = require_text(decision, "The decision")
        if rationale is not None:
            new["rationale"] = clean(rationale)
        if decided_on is not None:
            new["decided_on"] = require_text(decided_on, "The date")
        changed = {k: v for k, v in new.items() if row[k] != v}
        if changed:
            sets = ", ".join(f"{k} = ?" for k in changed)
            conn.execute(f"UPDATE decisions SET {sets} WHERE id = ?", [*changed.values(), row["id"]])
            log_change(conn, actor, "decision", row["code"], "update", {k: row[k] for k in changed}, changed)
        return row_to_dict(conn.execute("SELECT * FROM decisions WHERE id = ?", (row["id"],)).fetchone())


def list_decisions(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute(
        """SELECT d.*, t.code AS topic FROM decisions d LEFT JOIN topics t ON t.id = d.topic_id
           ORDER BY d.decided_on, d.id""")]


# ------------------------------------------------------------------ open questions
def _normalize_status(status: str) -> str:
    s = (status or "").strip().lower()
    if s not in QUESTION_STATUSES:
        raise RuleViolation(f"Question status must be one of {', '.join(QUESTION_STATUSES)}.")
    return s


def add_open_question(conn: sqlite3.Connection, actor: Actor, question: str, owner: str | None = None,
                      status: str = "open", question_id: int | None = None) -> int:
    question = require_text(question, "The question")
    status = _normalize_status(status)
    with write_tx(conn):
        if question_id is not None and conn.execute(
                "SELECT 1 FROM open_questions WHERE id = ?", (question_id,)).fetchone():
            raise RuleViolation(f"Open question {question_id} already exists.")
        cur = conn.execute(
            """INSERT INTO open_questions (id, question, owner, status, created_at, created_by)
               VALUES (?, ?, ?, ?, ?, ?)""", (question_id, question, clean(owner), status, now_iso(), actor.who))
        qid = cur.lastrowid
        log_change(conn, actor, "open_question", qid, "create", None,
                   {"question": question, "owner": clean(owner), "status": status})
        return qid


def get_open_question(conn: sqlite3.Connection, question_id: int) -> dict:
    row = row_to_dict(conn.execute("SELECT * FROM open_questions WHERE id = ?", (question_id,)).fetchone())
    if row is None:
        raise NotFound(f"No open question {question_id}.")
    return row


def update_open_question(conn: sqlite3.Connection, actor: Actor, question_id: int, *, status: str | None = None,
                         owner: str | None = None, question: str | None = None) -> dict:
    with write_tx(conn):
        q = get_open_question(conn, question_id)
        new = {}
        if status is not None:
            new["status"] = _normalize_status(status)
        if owner is not None:
            new["owner"] = clean(owner)
        if question is not None:
            new["question"] = require_text(question, "The question")
        changed = {k: v for k, v in new.items() if q[k] != v}
        if changed:
            sets = ", ".join(f"{k} = ?" for k in changed)
            conn.execute(f"UPDATE open_questions SET {sets} WHERE id = ?", [*changed.values(), question_id])
            log_change(conn, actor, "open_question", question_id, "update", {k: q[k] for k in changed}, changed)
        return get_open_question(conn, question_id)


def resolve_open_question(conn: sqlite3.Connection, actor: Actor, question_id: int, answer: str) -> dict:
    answer = require_text(answer, "The answer")
    with write_tx(conn):
        q = get_open_question(conn, question_id)
        ts = now_iso()
        conn.execute("UPDATE open_questions SET status = 'done', answer = ?, resolved_at = ? WHERE id = ?",
                     (answer, ts, question_id))
        log_change(conn, actor, "open_question", question_id, "update",
                   {"status": q["status"], "answer": q["answer"]}, {"status": "done", "answer": answer})
        return get_open_question(conn, question_id)


def list_open_questions(conn: sqlite3.Connection, status: str | None = None) -> list[dict]:
    if status:
        return [dict(r) for r in conn.execute("SELECT * FROM open_questions WHERE status = ? ORDER BY id",
                                              (_normalize_status(status),))]
    return [dict(r) for r in conn.execute("SELECT * FROM open_questions ORDER BY id")]


# ------------------------------------------------------------------ meetings and notes
def add_meeting(conn: sqlite3.Connection, actor: Actor, held_on: str, title: str, notes: str | None = None,
                attendees: str | None = None, action_items: str | None = None) -> int:
    title = require_text(title, "The meeting title")
    held_on = require_text(held_on, "The meeting date")
    with write_tx(conn):
        cur = conn.execute(
            """INSERT INTO meetings (held_on, title, attendees, notes, action_items, created_at, created_by)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (held_on, title, clean(attendees), clean(notes), clean(action_items), now_iso(), actor.who))
        log_change(conn, actor, "meeting", cur.lastrowid, "create", None,
                   {"held_on": held_on, "title": title, "attendees": clean(attendees)})
        return cur.lastrowid


def update_meeting(conn: sqlite3.Connection, actor: Actor, meeting_id: int, **fields) -> dict:
    allowed = {"held_on", "title", "attendees", "notes", "action_items"}
    unknown = set(fields) - allowed
    if unknown:
        raise RuleViolation(f"Cannot set {', '.join(sorted(unknown))} on a meeting.")
    with write_tx(conn):
        row = row_to_dict(conn.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,)).fetchone())
        if row is None:
            raise NotFound(f"No meeting {meeting_id}.")
        new = {k: (require_text(v, f"The meeting {k.replace('_', ' ')}") if k in ("held_on", "title") else clean(v))
               for k, v in fields.items() if v is not None}
        changed = {k: v for k, v in new.items() if row[k] != v}
        if changed:
            sets = ", ".join(f"{k} = ?" for k in changed)
            conn.execute(f"UPDATE meetings SET {sets} WHERE id = ?", [*changed.values(), meeting_id])
            log_change(conn, actor, "meeting", meeting_id, "update", {k: row[k] for k in changed}, changed)
        return row_to_dict(conn.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,)).fetchone())


def list_meetings(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM meetings ORDER BY held_on DESC, id DESC")]


def add_note(conn: sqlite3.Connection, actor: Actor, entity_type: str, entity_id: int, body: str) -> int:
    body = require_text(body, "The note")
    with write_tx(conn):
        cur = conn.execute(
            "INSERT INTO notes (entity_type, entity_id, body, created_at, created_by) VALUES (?, ?, ?, ?, ?)",
            (entity_type, entity_id, body, now_iso(), actor.who))
        log_change(conn, actor, "note", cur.lastrowid, "create", None,
                   {"entity_type": entity_type, "entity_id": entity_id, "body": body})
        return cur.lastrowid


def list_notes(conn: sqlite3.Connection, entity_type: str, entity_id: int) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT * FROM notes WHERE entity_type = ? AND entity_id = ? ORDER BY id", (entity_type, entity_id))]
