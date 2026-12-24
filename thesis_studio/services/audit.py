"""The change log: every write records who, when, through what, from which source, and what changed."""
from __future__ import annotations

import re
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


def describe(c: dict, labels: dict | None = None) -> str:
    """One change in plain words, for Recent activity and the History tab, e.g. "added topic T-001". labels are the
    criteria's names as the student sees them."""
    entity, action = c["entity"], c["action"]
    if entity == "setup":
        after = c["after"] or {}
        return "set up the app" if action == "create" else f'changed the field to "{after.get("field") or after.get("field_pack")}"'
    if entity == "lenses":
        return "added the starter items to Topic lenses"
    a, *rest = re.split("->|:|~", c["entity_id"].replace(",", ", ").replace("_", " "))
    if rest:
        b = rest[0]
        if action in ("link", "unlink"):
            return f"linked {a} to {b}" if action == "link" else f"unlinked {a} from {b}"
        if entity == "comparison":
            return f"compared {a} and {b}"
        if entity == "score":
            label = (labels or {}).get(c["entity_id"].partition(":")[2])
            return f'scored {a} on "{label}"' if label else f"scored {a} on {b}"
        if entity == "gate_result":
            return f"set the {b} check of {a}"
    verb = {"create": "added", "archive": "archived", "delete": "removed"}.get(action, "updated")
    return f"{verb} {entity.replace('_', ' ')} {' · '.join([a, *rest])}"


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
    labels = {r["key"]: r["label"] for r in conn.execute("SELECT key, label FROM criteria")}
    rows = []
    for r in conn.execute(sql, args):
        d = dict(r)
        d["before"] = loads(d["before"])
        d["after"] = loads(d["after"])
        d["text"] = describe(d, labels)
        rows.append(d)
    return rows


def last_change_id(conn: sqlite3.Connection) -> int:
    """Lets the app notice changes made by the MCP server (or another window)."""
    return conn.execute("SELECT COALESCE(MAX(id), 0) FROM change_log").fetchone()[0]
