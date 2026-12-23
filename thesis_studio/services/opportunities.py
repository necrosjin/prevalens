"""Opportunities and funding: grants, scholarships, conferences, calls for papers, training, collaborations.

Each opportunity has a deadline and a status and can be linked to topics. Secured funding linked to a topic
raises that topic's budget ceiling for the budget check (the amount counts for every topic it is linked to,
since only one topic will be chosen). Claude can add and link opportunities it finds, with the link to
check; only the student marks one secured, unsuccessful or closed.
"""
from __future__ import annotations

import re
import sqlite3
from datetime import date

from ..db.connection import write_tx
from .audit import diff, log_change
from .common import Actor, NotFound, RuleViolation, clean, next_code, now_iso, row_to_dict
from .profile import is_plain

KINDS = {"funding": "Funding or grant", "scholarship": "Scholarship or fellowship", "conference": "Conference",
         "call_for_papers": "Call for papers or special issue", "training": "Training or workshop",
         "collaboration": "Collaboration or lab access", "equipment_access": "Equipment or facility access",
         "other": "Other"}
STATUSES = {"watching": "Watching", "preparing": "Preparing", "submitted": "Submitted", "secured": "Secured",
            "unsuccessful": "Unsuccessful", "closed": "Closed"}
STUDENT_ONLY = {"secured", "unsuccessful", "closed"}
FIELDS = ("kind", "title", "provider", "url", "amount_pkr", "deadline", "status", "eligibility", "notes")


def kinds(conn: sqlite3.Connection) -> dict[str, str]:
    """The kinds and their labels; a plain field has no laboratory to share."""
    return {**KINDS, "collaboration": "Collaboration"} if is_plain(conn) else KINDS


def _clean_fields(fields: dict) -> dict:
    unknown = set(fields) - set(FIELDS)
    if unknown:
        raise RuleViolation(f"Cannot set {', '.join(sorted(unknown))} on an opportunity. Allowed: {', '.join(FIELDS)}.")
    out = {}
    for k, v in fields.items():
        if k == "amount_pkr":
            if v in (None, ""):
                out[k] = None
                continue
            try:
                out[k] = float(v)
            except (TypeError, ValueError):
                raise RuleViolation("The amount needs a number.") from None
            if out[k] < 0:
                raise RuleViolation("The amount cannot be negative.")
        elif k == "deadline":
            v = clean(v)
            if v and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
                raise RuleViolation("Give the deadline as YYYY-MM-DD.")
            if v:
                try:
                    date.fromisoformat(v)
                except ValueError:
                    raise RuleViolation(f"{v} is not a real date.") from None
            out[k] = v
        elif k == "kind":
            if v not in KINDS:
                raise RuleViolation(f"Kind must be one of: {', '.join(KINDS)}.")
            out[k] = v
        elif k == "status":
            if v not in STATUSES:
                raise RuleViolation(f"Status must be one of: {', '.join(STATUSES)}.")
            out[k] = v
        else:
            out[k] = clean(v)
    if "title" in out and not out["title"]:
        raise RuleViolation("An opportunity needs a title.")
    return out


def get_row(conn: sqlite3.Connection, code: str) -> dict:
    row = conn.execute("SELECT * FROM opportunities WHERE code = ?", ((code or "").strip().upper(),)).fetchone()
    if row is None:
        raise NotFound(f"No opportunity {code!r}. Codes look like O-001.")
    return dict(row)


def _out(conn: sqlite3.Connection, r: dict, today: str | None = None) -> dict:
    d = dict(r)
    d["topics"] = [x["code"] for x in conn.execute(
        """SELECT t.code FROM opportunity_topics ot JOIN topics t ON t.id = ot.topic_id
           WHERE ot.opportunity_id = ? ORDER BY t.code""", (d["id"],))]
    today = today or date.today().isoformat()
    d["days_left"] = (date.fromisoformat(d["deadline"]) - date.fromisoformat(today)).days if d.get("deadline") else None
    d["kind_label"], d["status_label"] = kinds(conn).get(d["kind"], d["kind"]), STATUSES.get(d["status"], d["status"])
    return d


def add_opportunity(conn: sqlite3.Connection, actor: Actor, fields: dict, topics: list[str] | None = None) -> str:
    f = _clean_fields({"kind": "funding", "status": "watching", **fields})
    if not f.get("title"):
        raise RuleViolation("An opportunity needs a title.")
    if actor.is_claude:
        if f["status"] in STUDENT_ONLY:
            raise RuleViolation(f"Only the student marks an opportunity {f['status']}.")
        if not f.get("url"):
            raise RuleViolation("Give the link where the student can check the opportunity (url).")
    ts = now_iso()
    with write_tx(conn):
        code = next_code(conn, "opportunities", "O", 3)
        values = {**{k: None for k in FIELDS}, **f, "code": code, "created_at": ts, "created_by": actor.who,
                  "updated_at": ts}
        cur = conn.execute(f"INSERT INTO opportunities ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
                           list(values.values()))
        log_change(conn, actor, "opportunity", code, "create", None, f)
        for t in topics or []:
            _link(conn, actor, cur.lastrowid, code, t, None)
    return code


def update_opportunity(conn: sqlite3.Connection, actor: Actor, code: str, changes: dict) -> dict:
    f = _clean_fields(changes)
    with write_tx(conn):
        o = get_row(conn, code)
        if actor.is_claude and (f.get("status") in STUDENT_ONLY or o["status"] in STUDENT_ONLY and "status" in f):
            raise RuleViolation("Only the student marks an opportunity secured, unsuccessful or closed, or reopens one.")
        before, after = diff(o, {**o, **f})
        if after:
            conn.execute(f"UPDATE opportunities SET {', '.join(f'{k} = ?' for k in after)}, updated_at = ? WHERE id = ?",
                         [*after.values(), now_iso(), o["id"]])
            log_change(conn, actor, "opportunity", o["code"], "update", before, after)
        return _out(conn, get_row(conn, code))


def archive_opportunity(conn: sqlite3.Connection, actor: Actor, code: str, archived: bool = True) -> dict:
    if actor.is_claude:
        raise RuleViolation("Only the student archives opportunities.")
    with write_tx(conn):
        o = get_row(conn, code)
        if bool(o["archived"]) != archived:
            conn.execute("UPDATE opportunities SET archived = ?, updated_at = ? WHERE id = ?",
                         (1 if archived else 0, now_iso(), o["id"]))
            log_change(conn, actor, "opportunity", o["code"], "archive" if archived else "update",
                       {"archived": bool(o["archived"])}, {"archived": archived})
        return _out(conn, get_row(conn, code))


def _link(conn, actor, opp_id, opp_code, topic_code, note):
    from .topics import get_topic_row
    t = get_topic_row(conn, topic_code)
    if conn.execute("SELECT 1 FROM opportunity_topics WHERE opportunity_id = ? AND topic_id = ?",
                    (opp_id, t["id"])).fetchone():
        return
    conn.execute("""INSERT INTO opportunity_topics (opportunity_id, topic_id, note, created_at, created_by)
                    VALUES (?, ?, ?, ?, ?)""", (opp_id, t["id"], clean(note), now_iso(), actor.who))
    log_change(conn, actor, "opportunity_topic", f"{opp_code}:{t['code']}", "link", None, {"note": clean(note)})


def link_topic(conn: sqlite3.Connection, actor: Actor, code: str, topic: str, note: str | None = None,
               unlink: bool = False) -> dict:
    from .topics import get_topic_row
    with write_tx(conn):
        o = get_row(conn, code)
        if unlink:
            if actor.is_claude:
                raise RuleViolation("Only the student unlinks an opportunity from a topic.")
            t = get_topic_row(conn, topic)
            conn.execute("DELETE FROM opportunity_topics WHERE opportunity_id = ? AND topic_id = ?", (o["id"], t["id"]))
            log_change(conn, actor, "opportunity_topic", f"{o['code']}:{t['code']}", "unlink", None, None)
        else:
            _link(conn, actor, o["id"], o["code"], topic, note)
        return _out(conn, o)


def list_opportunities(conn: sqlite3.Connection, *, include_archived: bool = False, topic: str | None = None,
                       today: str | None = None) -> list[dict]:
    sql, args = "SELECT o.* FROM opportunities o", []
    where = [] if include_archived else ["o.archived = 0"]
    if topic:
        from .topics import get_topic_row
        where.append("o.id IN (SELECT opportunity_id FROM opportunity_topics WHERE topic_id = ?)")
        args.append(get_topic_row(conn, topic)["id"])
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY o.deadline IS NULL, o.deadline, o.id"
    return [_out(conn, dict(r), today) for r in conn.execute(sql, args)]


def upcoming_deadlines(conn: sqlite3.Connection, days: int = 60, today: str | None = None) -> list[dict]:
    """Open opportunities whose deadline is within ``days`` (or just passed, up to a week ago)."""
    out = []
    for o in list_opportunities(conn, today=today):
        if o["status"] in ("watching", "preparing") and o["days_left"] is not None and -7 <= o["days_left"] <= days:
            out.append({k: o[k] for k in ("code", "title", "kind_label", "deadline", "days_left", "status_label",
                                          "topics", "url")})
    return out


def secured_for(conn: sqlite3.Connection, topic_id: int) -> float:
    """Secured funding linked to a topic, added to its budget ceiling."""
    row = conn.execute("""SELECT coalesce(sum(o.amount_pkr), 0) FROM opportunities o
                          JOIN opportunity_topics ot ON ot.opportunity_id = o.id
                          WHERE ot.topic_id = ? AND o.status = 'secured' AND o.archived = 0""", (topic_id,)).fetchone()
    return float(row[0] or 0)


def topic_budget(conn: sqlite3.Connection, topic_id: int) -> dict:
    """{"base": the thesis budget, "secured": linked secured funding, "total": base + secured (None if no base)}"""
    from .settings import budget
    b = budget(conn)
    base = b["amount_pkr"]
    sec = secured_for(conn, topic_id)
    total = None if base is None and not sec else (base or 0) + sec
    return {"applies": b["applies"], "base": base, "secured": sec, "total": total}
