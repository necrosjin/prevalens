"""Field scans ("who is working on it") for a topic: run, store, read back."""
from __future__ import annotations

import sqlite3
from datetime import date

from ..db.connection import write_tx
from ..gapmetrics.field import scan
from ..gapmetrics.openalex import OpenAlexError, http_fetch
from .audit import log_change
from .common import Actor, RuleViolation, StudioError, clean, dumps, loads, now_iso
from .profile import get_profile, query_example
from .settings import get_setting
from .topics import get_topic_row, openalex_queries

YEARS_DEFAULT = 5


def latest_scan(conn: sqlite3.Connection, code: str) -> dict | None:
    t = get_topic_row(conn, code)
    r = conn.execute("SELECT * FROM field_scans WHERE topic_id = ? ORDER BY id DESC LIMIT 1", (t["id"],)).fetchone()
    if r is None:
        return None
    return {**loads(r["result"], {}), "fetched_at": r["fetched_at"], "fetched_by": r["fetched_by"]}


def run_scan(conn: sqlite3.Connection, actor: Actor, code: str, *, query: str | None = None, years: int = YEARS_DEFAULT,
             fetch=None, current_year: int | None = None) -> dict:
    """Scan OpenAlex for the topic's core query (or ``query``) over the last ``years`` years."""
    t = get_topic_row(conn, code)
    query = clean(query) or openalex_queries(t).get("core")
    if not query:
        raise RuleViolation(f"{t['code']} has no OpenAlex query yet. Give one here, or set it when refreshing the gap "
                            f"metrics (for example '{query_example(conn, 'brucellosis AND (cattle OR buffalo)')}').")
    if not 1 <= int(years) <= 30:
        raise RuleViolation("Years must be between 1 and 30.")
    cfg = get_setting(conn, "openalex") or {}
    if fetch is None:
        if not cfg.get("enabled", True):
            raise RuleViolation("OpenAlex lookups are switched off in Settings.")
        fetch = http_fetch(cfg.get("email"))
    to_year = current_year or date.today().year
    from_year = to_year - int(years) + 1
    country = get_profile(conn)["country"]
    if not country:
        raise RuleViolation("Set your country in Settings first: the scan separates researchers at home from abroad.")
    try:
        result = scan(query, from_year=from_year, to_year=to_year, fetch=fetch, country=country)
    except OpenAlexError as e:
        raise StudioError(str(e)) from None
    except (KeyError, TypeError, ValueError) as e:
        raise StudioError(f"OpenAlex sent an answer the app could not read ({type(e).__name__}: {e}).") from None
    with write_tx(conn):
        conn.execute("""INSERT INTO field_scans (topic_id, query, from_year, to_year, result, fetched_at, fetched_by)
                        VALUES (?, ?, ?, ?, ?, ?, ?)""",
                     (t["id"], query, from_year, to_year, dumps(result), now_iso(), actor.who))
        log_change(conn, actor.with_(source="OpenAlex"), "field_scan", t["code"], "create", None,
                   {"query": query, "years": f"{from_year}-{to_year}", "works": result["total"],
                    "home_country_works": result["home_total"], "institutions": len(result["institutions"]),
                    "authors_home": len(result["home_authors"]), "authors_abroad": len(result["abroad_authors"])})
    return latest_scan(conn, code)
