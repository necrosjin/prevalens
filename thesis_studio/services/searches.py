"""Search log: every search the research chat (or you) runs, and the papers it produced."""
from __future__ import annotations

import sqlite3

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..db.connection import write_tx
from .audit import log_change
from .common import Actor, NotFound, RuleViolation, next_code, now_iso, today_iso
from .profile import refuse_plain
from .papers import resolve_paper_ids


# SQL, on "searches s": the search looked for work that would kill the novelty, and it ran and found something.
# (Older versions stored failed and empty searches with the flag set.)
DISCONFIRMS = ("(s.is_disconfirmation = 1 AND s.hits IS NOT 0 "
               "AND NOT (s.hits IS NULL AND coalesce(s.notes, '') LIKE 'Source failed:%'))")


class SearchIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    tool: str = Field(min_length=1, description="PubMed, Consensus, Elicit, OpenAlex, medRxiv ...")
    query: str = Field(min_length=1)
    searched_on: str | None = Field(default=None, description="YYYY-MM-DD; defaults to today")
    filters: str | None = None
    hits: int | None = Field(default=None, ge=0)
    relevant: int | None = Field(default=None, ge=0)
    purpose: str | None = None
    notes: str | None = None
    topic: str | None = None
    cell: str | None = None
    is_disconfirmation: bool = Field(default=False,
                                     description="A search aimed at finding work that would kill the topic's novelty. "
                                                 "One with 0 hits is not counted as one.")
    result_papers: list[str] = Field(default_factory=list, description="Codes of library papers this search found.")


def log_search(conn: sqlite3.Connection, actor: Actor, search: SearchIn | dict) -> str:
    try:
        s = search if isinstance(search, SearchIn) else SearchIn.model_validate(search)
    except ValidationError as e:
        raise RuleViolation("Search not valid: " + "; ".join(
            f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())) from None
    if s.hits is not None and s.relevant is not None and s.relevant > s.hits:
        raise RuleViolation("Relevant results cannot exceed hits.")
    with write_tx(conn):
        topic_id = cell_id = None
        if s.topic:
            row = conn.execute("SELECT id FROM topics WHERE code = ?", (s.topic.upper(),)).fetchone()
            if row is None:
                raise NotFound(f"No topic {s.topic!r}.")
            topic_id = row["id"]
        if s.cell:
            row = conn.execute("SELECT id FROM framework_cells WHERE code = ?", (s.cell.upper(),)).fetchone()
            if row is None:
                refuse_plain(conn)
                raise NotFound(f"No disease-map cell {s.cell!r}.")
            cell_id = row["id"]
        paper_ids = resolve_paper_ids(conn, s.result_papers)
        code = next_code(conn, "searches", "S", 3)
        values = {
            "code": code, "searched_on": s.searched_on or today_iso(), "tool": s.tool, "query": s.query,
            "filters": s.filters, "hits": s.hits, "relevant": s.relevant, "purpose": s.purpose,
            "notes": s.notes, "topic_id": topic_id, "cell_id": cell_id,
            "is_disconfirmation": 1 if s.is_disconfirmation and s.hits != 0 else 0,   # a typo also finds nothing
            "created_at": now_iso(), "created_by": actor.who,
        }
        conn.execute(f"INSERT INTO searches ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
                     list(values.values()))
        search_id = conn.execute("SELECT id FROM searches WHERE code = ?", (code,)).fetchone()["id"]
        conn.executemany("INSERT OR IGNORE INTO search_results (search_id, paper_id) VALUES (?, ?)",
                         [(search_id, pid) for pid in paper_ids])
        log_change(conn, actor.with_(source=actor.source or s.tool), "search", code, "create", None,
                   {k: v for k, v in values.items() if v is not None and k not in ("created_at",)}
                   | {"result_papers": [p.upper() for p in s.result_papers]})
        return code


def list_searches(conn: sqlite3.Connection, topic: str | None = None, cell: str | None = None,
                  limit: int = 100) -> list[dict]:
    sql = f"""SELECT s.*, {DISCONFIRMS} AS disconfirms, t.code AS topic, c.code AS cell,
                    (SELECT count(*) FROM search_results sr WHERE sr.search_id = s.id) AS papers_linked
             FROM searches s
             LEFT JOIN topics t ON t.id = s.topic_id
             LEFT JOIN framework_cells c ON c.id = s.cell_id"""
    where, args = [], []
    if topic:
        where.append("t.code = ?")
        args.append(topic.upper())
    if cell:
        where.append("c.code = ?")
        args.append(cell.upper())
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY s.id DESC LIMIT ?"
    args.append(limit)
    return [{**dict(r), "is_disconfirmation": r["disconfirms"]} for r in conn.execute(sql, args)]
