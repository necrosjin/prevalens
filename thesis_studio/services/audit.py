"""The change log: every write records who, when, through what, from which source, and what changed."""
from __future__ import annotations

import sqlite3
from typing import Any

from .common import Actor, dumps, loads, now_iso


def log_change(conn: sqlite3.Connection, actor: Actor, entity: str, entity_id: Any, action: str,
               before: dict | None = None, after: dict | None = None) -> None:
    conn.execute(
        """INSERT INTO change_log (at, actor, channel, tool, source, reason, entity, entity_id,
                                   action, before, after)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (now_iso(), actor.who, actor.channel, actor.tool, actor.source, actor.reason,
         entity, str(entity_id), action,
         None if before is None else dumps(before), None if after is None else dumps(after)))


def diff(before: dict, after: dict) -> tuple[dict, dict]:
    """Only the fields that changed, as (old values, new values)."""
    keys = [k for k in after if before.get(k) != after.get(k)]
    return {k: before.get(k) for k in keys}, {k: after.get(k) for k in keys}


def history(conn: sqlite3.Connection, entity: str | None = None, entity_id: Any = None,
            actor: str | None = None, limit: int = 100, related_to: str | None = None) -> list[dict]:
    """Latest changes first. ``related_to`` (a code such as T-001) also matches the changes made
    under it: its scores and gate results (T-001:novelty) and evidence links (P-0004->T-001)."""
    sql = "SELECT * FROM change_log WHERE 1 = 1"
    args: list[Any] = []
    if related_to:
        sql += " AND (entity_id = ? OR entity_id LIKE ? OR entity_id LIKE ?)"
        args += [related_to, f"{related_to}:%", f"%->{related_to}"]
    if entity:
        sql += " AND entity = ?"
        args.append(entity)
    if entity_id is not None:
        sql += " AND entity_id = ?"
        args.append(str(entity_id))
    if actor:
        sql += " AND actor = ?"
        args.append(actor)
    sql += " ORDER BY id DESC LIMIT ?"
    args.append(limit)
    rows = []
    for r in conn.execute(sql, args):
        d = dict(r)
        d["before"] = loads(d["before"])
        d["after"] = loads(d["after"])
        rows.append(d)
    return rows


def last_change_id(conn: sqlite3.Connection) -> int:
    """Lets the app notice changes made by the MCP server (or another window)."""
    return conn.execute("SELECT COALESCE(MAX(id), 0) FROM change_log").fetchone()[0]
