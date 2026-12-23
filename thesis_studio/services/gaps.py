"""Gap metrics: fetch OpenAlex counts for a topic or a map cell, store them, and turn the latest
ones into the novelty signal. The signal informs the novelty score and flags disagreements; it never
sets the score."""
from __future__ import annotations

import sqlite3
from datetime import date

from ..db.connection import write_tx
from ..gapmetrics.openalex import Fetch, OpenAlexError, fetch_metrics, http_fetch
from ..ranking.novelty import NO_SCORE, GapMetrics, novelty_signal, saturation
from .audit import log_change
from .common import Actor, RuleViolation, StudioError, clean, dumps, loads, now_iso
from .framework import get_cell
from ..literature import query_warnings
from .profile import get_profile, is_plain, query_example, refuse_plain, region_codes
from .settings import get_setting
from .topics import get_topic_row, update_topic

FIELDS = ("total_count", "pk_count", "south_asia_count", "recent5_count", "prior5_count",
          "reviews_recent_count", "preprints_recent_count", "method_count")


def _as_metrics(row: dict) -> GapMetrics:
    return GapMetrics(total=row["total_count"], pk=row["pk_count"], south_asia=row["south_asia_count"],
                      recent5=row["recent5_count"], prior5=row["prior5_count"], reviews_recent=row["reviews_recent_count"],
                      preprints_recent=row["preprints_recent_count"], method=row["method_count"])


def describe(row: dict | None) -> dict | None:
    if row is None:
        return None
    m = _as_metrics(row)
    sat = saturation(m)
    return {
        "fetched_at": row["fetched_at"], "query_core": row["query_core"], "query_method": row["query_method"],
        "counts": {k.replace("_count", ""): row[k] for k in FIELDS},
        "by_year": loads(row["by_year"], {}),
        "saturation": sat["value"], "parts": sat["parts"], "novelty_signal": novelty_signal(m),
        "no_score": NO_SCORE if sat["value"] is None else None,
        "source": row.get("source") or "openalex",
        "query_warnings": query_warnings(row["query_core"]),
        "disputed": bool(row.get("disputed")), "dispute_reason": row.get("dispute_reason"),
        "disputed_at": row.get("disputed_at"), "disputed_by": row.get("disputed_by"),
    }


def dispute(conn: sqlite3.Connection, actor: Actor, *, topic: str | None = None, cell: str | None = None,
            reason: str | None = None, disputed: bool = True) -> dict:
    """Mark the latest novelty signal of a topic or cell as disputed (checked against other sources and found
    wrong), or clear the mark. Nothing in the counts changes; the reason is kept with the signal."""
    refuse_plain(conn)
    if bool(topic) == bool(cell):
        raise RuleViolation("Dispute the signal of exactly one topic or one cell.")
    reason = clean(reason)
    if disputed and not reason:
        raise RuleViolation("Say why the signal is disputed, for example which source disagrees and by how much.")
    target = {"topic_id": get_topic_row(conn, topic)["id"]} if topic else {"cell_id": get_cell(conn, cell)["id"]}
    col, val = next(iter(target.items()))
    label = (topic or cell).strip().upper()
    with write_tx(conn):
        row = conn.execute(f"SELECT * FROM gap_metrics WHERE {col} = ? ORDER BY id DESC LIMIT 1", (val,)).fetchone()
        if row is None:
            raise RuleViolation(f"{label} has no novelty signal yet; refresh the gap metrics first.")
        before = {k: row[k] for k in ("disputed", "dispute_reason")}
        after = {"disputed": 1 if disputed else 0, "dispute_reason": reason if disputed else None,
                 "disputed_at": now_iso() if disputed else None, "disputed_by": actor.who if disputed else None}
        conn.execute("UPDATE gap_metrics SET disputed = ?, dispute_reason = ?, disputed_at = ?, disputed_by = ? "
                     "WHERE id = ?", (*after.values(), row["id"]))
        log_change(conn, actor.with_(reason=reason or actor.reason), "gap_metrics", label, "update", before,
                   {k: after[k] for k in ("disputed", "dispute_reason")})
    return latest(conn, **target)


def latest(conn: sqlite3.Connection, *, topic_id: int | None = None, cell_id: int | None = None) -> dict | None:
    col, val = ("topic_id", topic_id) if topic_id is not None else ("cell_id", cell_id)
    row = conn.execute(f"SELECT * FROM gap_metrics WHERE {col} = ? ORDER BY id DESC LIMIT 1", (val,)).fetchone()
    out = describe(dict(row)) if row else None
    if out and is_plain(conn):
        # The signal's limits were set on health papers, so another subject sees the counts only.
        out |= dict.fromkeys(("saturation", "parts", "novelty_signal", "no_score"))
        out["query_warnings"] = query_warnings(out["query_core"], query_example(conn, ""))
    return out


def refresh(conn: sqlite3.Connection, actor: Actor, *, topic: str | None = None, cell: str | None = None,
            core: str | None = None, method: str | None = None, fetch: Fetch | None = None,
            current_year: int | None = None) -> dict:
    """Fetch counts now and store them. For a topic, new queries are saved on the topic."""
    if bool(topic) == bool(cell):
        raise RuleViolation("Refresh gap metrics for exactly one topic or one cell.")
    cfg = get_setting(conn, "openalex") or {}
    if fetch is None:
        if not cfg.get("enabled", True):
            raise RuleViolation("OpenAlex lookups are switched off in Settings.")
        fetch = http_fetch(cfg.get("email"))
    core, method = clean(core), clean(method)
    if topic:
        t = get_topic_row(conn, topic)
        queries = loads(t["openalex_queries"], {}) or {}
        if core or method:
            queries = {**queries, **({"core": core} if core else {}), **({"method": method} if method else {})}
            update_topic(conn, actor, t["code"], {"openalex_queries": queries})
        core, method = queries.get("core"), queries.get("method")
        target = {"topic_id": t["id"], "cell_id": None}
        label = t["code"]
    else:
        c = get_cell(conn, cell)
        if not core:
            prev = conn.execute("SELECT query_core, query_method FROM gap_metrics WHERE cell_id = ? ORDER BY id DESC LIMIT 1",
                                (c["id"],)).fetchone()
            core, method = (prev["query_core"], method or prev["query_method"]) if prev else (None, method)
        target = {"topic_id": None, "cell_id": c["id"]}
        label = c["code"]
    if not core:
        raise RuleViolation(f"{label} has no OpenAlex query yet. Give a core query (for example "
                            f"'{query_example(conn, 'brucellosis AND (cattle OR buffalo)')}')"
                            + ("." if is_plain(conn) else " and, optionally, one with AI/GIS terms."))
    try:
        p = get_profile(conn)
        if not p["country"]:
            raise RuleViolation("Set your country in Settings first: the counts include work from your country.")
        got = fetch_metrics(core, method, current_year=current_year or date.today().year, fetch=fetch,
                            country=p["country"], region="|".join(region_codes(p)) or p["country"])
    except OpenAlexError as e:
        raise StudioError(str(e)) from None
    m = got["metrics"]
    with write_tx(conn):
        values = {**target, "query_core": core, "query_method": method, "total_count": m["total"], "pk_count": m["pk"],
                  "south_asia_count": m["south_asia"], "recent5_count": m["recent5"], "prior5_count": m["prior5"],
                  "reviews_recent_count": m["reviews_recent"], "preprints_recent_count": m["preprints_recent"],
                  "method_count": m["method"], "by_year": dumps(got["by_year"]), "fetched_at": now_iso(),
                  "source": "openalex"}
        conn.execute(f"INSERT INTO gap_metrics ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
                     list(values.values()))
        result = latest(conn, **{k: v for k, v in target.items() if v is not None})
        log_change(conn, actor.with_(source="OpenAlex"), "gap_metrics", label, "create", None,
                   {"query_core": core, "query_method": method, **result["counts"]}
                   | ({} if is_plain(conn) else {"novelty_signal": result["novelty_signal"]}))
    return result
