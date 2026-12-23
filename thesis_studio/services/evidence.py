"""Evidence links: which papers bear on which topic or map cell, and how."""
from __future__ import annotations

import sqlite3

from ..db.connection import write_tx
from .audit import log_change
from .common import Actor, NotFound, RuleViolation, clean, now_iso
from .profile import refuse_plain
from .papers import get_paper_row

ROLES = {
    "supports_need": "Shows the problem matters (burden, outbreaks, economic loss).",
    "names_gap": "The paper itself names the gap this topic would fill.",
    "prior_work": "Already does something close to this topic (threatens novelty).",
    "method": "A method precedent the topic can follow.",
    "against": "Evidence against importance or feasibility.",
    "context": "Background only.",
}


def _target(conn: sqlite3.Connection, topic: str | None, cell: str | None) -> tuple[str, int, str]:
    if bool(topic) == bool(cell):
        raise RuleViolation("Link papers to exactly one target: a topic or a map cell.")
    if topic:
        row = conn.execute("SELECT id, code FROM topics WHERE code = ?", (topic.strip().upper(),)).fetchone()
        if row is None:
            raise NotFound(f"No topic {topic!r}.")
        return "topic_id", row["id"], row["code"]
    row = conn.execute("SELECT id, code FROM framework_cells WHERE code = ?", (cell.strip().upper(),)).fetchone()
    if row is None:
        refuse_plain(conn)
        raise NotFound(f"No map cell {cell!r}.")
    return "cell_id", row["id"], row["code"]


def link_evidence(conn: sqlite3.Connection, actor: Actor, paper_codes: list[str], role: str, *,
                  topic: str | None = None, cell: str | None = None, gap: str | None = None,
                  note: str | None = None) -> list[dict]:
    """Link papers to a topic or a cell with a role. Re-linking the same way is a no-op."""
    if role not in ROLES:
        raise RuleViolation(f"Role must be one of: {', '.join(ROLES)}.")
    if not paper_codes:
        raise RuleViolation("Give at least one paper code.")
    with write_tx(conn):
        column, target_id, target_code = _target(conn, topic, cell)
        gap_id = None
        if gap:
            g = conn.execute("SELECT id, paper_id FROM research_gaps WHERE code = ?",
                             (gap.strip().upper(),)).fetchone()
            if g is None:
                raise NotFound(f"No research gap {gap!r}.")
            gap_id = g["id"]
        results = []
        for code in paper_codes:
            paper = get_paper_row(conn, code)
            exists = conn.execute(
                f"""SELECT id FROM evidence_links WHERE paper_id = ? AND {column} = ? AND role = ?
                    AND COALESCE(gap_id, 0) = COALESCE(?, 0)""",
                (paper["id"], target_id, role, gap_id)).fetchone()
            if exists:
                results.append({"paper": paper["code"], "status": "already linked"})
                continue
            conn.execute(
                f"""INSERT INTO evidence_links (paper_id, {column}, role, gap_id, note, created_at, created_by)
                    VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (paper["id"], target_id, role, gap_id, clean(note), now_iso(), actor.who))
            log_change(conn, actor, "evidence_link", f"{paper['code']}->{target_code}", "link", None,
                       {"paper": paper["code"], "target": target_code, "role": role,
                        "gap": gap.strip().upper() if gap else None, "note": clean(note)})
            results.append({"paper": paper["code"], "status": "linked"})
        return results


def unlink_evidence(conn: sqlite3.Connection, actor: Actor, paper_code: str, role: str, *,
                    topic: str | None = None, cell: str | None = None) -> int:
    with write_tx(conn):
        column, target_id, target_code = _target(conn, topic, cell)
        paper = get_paper_row(conn, paper_code)
        cur = conn.execute(f"DELETE FROM evidence_links WHERE paper_id = ? AND {column} = ? AND role = ?",
                           (paper["id"], target_id, role))
        if cur.rowcount:
            log_change(conn, actor, "evidence_link", f"{paper['code']}->{target_code}", "unlink",
                       {"paper": paper["code"], "target": target_code, "role": role}, None)
        return cur.rowcount


def evidence_for(conn: sqlite3.Connection, *, topic_id: int | None = None, cell_id: int | None = None) -> list[dict]:
    column, value = ("topic_id", topic_id) if topic_id is not None else ("cell_id", cell_id)
    return [dict(r) for r in conn.execute(
        f"""SELECT el.role, el.note, p.code, p.title, p.year, p.country, p.study_design, p.evidence_type,
                   p.doi, p.pmid, g.code AS gap, g.text AS gap_text
            FROM evidence_links el
            JOIN papers p ON p.id = el.paper_id
            LEFT JOIN research_gaps g ON g.id = el.gap_id
            WHERE el.{column} = ? ORDER BY el.role, p.year DESC""", (value,))]
