"""Searching several literature sources from the app, logging every search, and checking novelty across
sources. The network part lives in thesis_studio/literature; this module writes the results down.

  search_literature  one query, every machine-queryable source in parallel, merged and de-duplicated, with
                     found_in per record. Each source's search is logged automatically. With add=True the
                     records go into the library, staged (unread) unless staged=False.
  check_novelty      the same query on every source: per-source counts (and home-country and home-region
                     counts where the source can filter by country), overlap, and disagreement flags. Logged
                     as disconfirmation searches and kept as a novelty check (N-001).
  find_for_topic     the app's own "Find papers" button: a query made from the topic, best matches first.
  add_to_topic       the papers the student ticked: into the library, and linked to the topic.

Consensus, Elicit and Wiley Scholar Gateway cannot be queried from here (no public API). They stay manual;
both tools say when each was last swept by hand.
"""
from __future__ import annotations

import re
import sqlite3

from ..db.connection import write_tx
from .. import literature as lit
from ..literature.http import Http, default_cache_dir
from ..literature.sources import LABELS, MANUAL_SOURCES, NOT_QUERIED, SCOPE
from ..research import countries as C
from .audit import log_change
from .common import Actor, NotFound, RuleViolation, StudioError, clean, dumps, loads, next_code, now_iso
from .evidence import link_evidence
from .papers import add_papers
from .profile import get_profile, is_plain, query_example, refuse_plain
from .searches import log_search
from .settings import get_setting

MAX_LIMIT = 100
RECORD_FIELDS = ("title", "doi", "pmid", "pmcid", "openalex_id", "authors", "year", "journal", "abstract", "url",
                 "evidence_type")
PLAIN_SOURCES = ["crossref", "openalex"]        # Europe PMC and PubMed hold medicine and biology only


def _http(http: Http | None) -> Http:
    return http or Http(default_cache_dir())


def lookup_doi(conn: sqlite3.Connection, doi: str, http: Http | None = None) -> dict:
    """A paper's details by its DOI, to fill the "Add a paper" form. Nothing is saved here."""
    from ..config import contact_email
    from ..literature.http import SourceError
    from ..literature.sources import _doi, by_doi
    plain = _doi(doi)
    if not plain:
        raise RuleViolation("This does not look like a DOI. A DOI starts with 10. and has a slash, like 10.1000/abc123.")
    try:
        found = by_doi(_http(http), plain, contact_email((get_setting(conn, "openalex") or {}).get("email")))
    except SourceError as e:
        raise RuleViolation(f"{e} Fill in the details by hand, or try again later.") from None
    if not found:
        raise NotFound("OpenAlex has no paper with this DOI. Fill in the details by hand.")
    return found


def _home(conn: sqlite3.Connection) -> dict:
    p = get_profile(conn)
    if not p.get("country"):
        return {}
    codes = C.region_codes(p["country"])
    return {"name": p["country_name"], "code": p["country"], "region_codes": codes,
            "region_names": [C.country(c)["name"] for c in codes], "region": p.get("world_region")}


def manual_sweeps(conn: sqlite3.Connection) -> list[dict]:
    """When each source that cannot be queried from the app was last used by hand (searches or papers)."""
    out = []
    for name in MANUAL_SOURCES:
        s = conn.execute("SELECT max(searched_on) FROM searches WHERE tool LIKE ?", (f"%{name}%",)).fetchone()[0]
        p = conn.execute("SELECT max(substr(created_at, 1, 10)) FROM papers WHERE source_tool LIKE ?",
                         (f"%{name}%",)).fetchone()[0]
        last = max([d for d in (s, p) if d], default=None)
        full = next(k for k in NOT_QUERIED if k.startswith(name))
        out.append({"source": full, "why": NOT_QUERIED[full], "last_manual_sweep": last})
    return out


def _target(conn: sqlite3.Connection, topic: str | None, cell: str | None) -> dict:
    out = {"topic": None, "cell": None, "topic_id": None, "cell_id": None}
    if topic:
        row = conn.execute("SELECT id, code FROM topics WHERE code = ?", (topic.strip().upper(),)).fetchone()
        if row is None:
            raise NotFound(f"No topic {topic!r}.")
        out.update(topic=row["code"], topic_id=row["id"])
    if cell:
        row = conn.execute("SELECT id, code FROM framework_cells WHERE code = ?", (cell.strip().upper(),)).fetchone()
        if row is None:
            refuse_plain(conn)
            raise NotFound(f"No map cell {cell!r}.")
        out.update(cell=row["code"], cell_id=row["id"])
    return out


def _library_code(conn: sqlite3.Connection, rec: dict) -> str | None:
    for col in ("doi", "pmid"):
        if rec.get(col):
            row = conn.execute(f"SELECT code FROM papers WHERE {col} = ?", (str(rec[col]),)).fetchone()
            if row:
                return row["code"]
    return None


def _years(from_year, to_year) -> str:
    if not from_year and not to_year:
        return "all years"
    return f"years {from_year or '...'} to {to_year or 'now'}"


def _check(conn: sqlite3.Connection, query: str, limit: int, sources: list[str] | None) -> tuple[str, int, list[str] | None]:
    """The query, the limit and the sources to use (None means every source), once they are known to be usable."""
    query = clean(query)
    if not query:
        raise RuleViolation("Give a query.")
    limit = int(limit)
    if not 0 <= limit <= MAX_LIMIT:
        raise RuleViolation(f"limit must be between 0 and {MAX_LIMIT} records per source.")
    bad = [s for s in (sources or []) if s not in LABELS]
    if bad:
        raise RuleViolation(f"Unknown source(s) {', '.join(bad)}. Sources: {', '.join(LABELS)}.")
    if is_plain(conn):
        if set(sources or []) - set(PLAIN_SOURCES):
            raise RuleViolation("For this subject the app searches OpenAlex and Crossref only.")
        sources = sources or PLAIN_SOURCES
    return query, limit, sources


def _warnings(conn: sqlite3.Connection, query: str) -> list[str]:
    return lit.query_warnings(query, query_example(conn, lit.QUERY_EXAMPLE))


def no_source_answered(results) -> str:
    """Why a search got nothing back from any source, with the likely cause when every source failed alike."""
    errors = "; ".join(r.error or LABELS[r.source] for r in results)
    hint = ""
    if any("allow list" in (r.error or "") or "Tunnel connection failed" in (r.error or "") or "proxy" in (r.error or "").lower()
           for r in results):
        hint = (" The connection went through a network filter (a proxy with an allow list) that blocked these sites. "
                "That filter belongs to the place the search ran from, for example a sandboxed chat; run the check again "
                "from a computer or chat without it. Nothing was saved.")
    elif all("could not be reached" in (r.error or "") or "timed out" in (r.error or "") for r in results):
        hint = " This computer seems to be offline. Nothing was saved."
    return f"No source answered: {errors}.{hint}"


def _log(conn, actor, results, query, *, how: str, target: dict, years: str, purpose: str | None,
         disconfirmation: bool, codes_by_source: dict[str, list[str]]) -> list[str]:
    codes = []
    for r in results:
        label = LABELS[r.source]
        notes = f"Source failed: {r.error}" if not r.ok else None
        if r.ok and r.home_total is not None:
            notes = f"From the home country: {r.home_total}; from the home region: {r.region_total}."
        codes.append(log_search(conn, actor.with_(source=label), {
            "tool": f"{label} ({how})", "query": query, "filters": f"{SCOPE[r.source]}; {years}",
            "hits": r.total if r.ok else None, "purpose": purpose, "notes": notes,
            "topic": target["topic"], "cell": target["cell"],
            "is_disconfirmation": disconfirmation and r.ok,      # a search that never ran disconfirms nothing
            "result_papers": codes_by_source.get(label, [])}))
    return codes


def search_literature(conn: sqlite3.Connection, actor: Actor, query: str, *, sources: list[str] | None = None,
                      limit: int = 25, from_year: int | None = None, to_year: int | None = None,
                      topic: str | None = None, cell: str | None = None, purpose: str | None = None,
                      add: bool = False, staged: bool = True, with_abstracts: bool = False,
                      http: Http | None = None, searchers: dict | None = None) -> dict:
    query, limit, sources = _check(conn, query, limit, sources)
    target = _target(conn, topic, cell)
    from ..config import contact_email
    email = contact_email((get_setting(conn, "openalex") or {}).get("email"))
    results = lit.run(_http(http), query, sources=sources, limit=limit, from_year=from_year, to_year=to_year,
                      home=None, email=email, searchers=searchers)
    records = lit.merge(results)
    added = []
    # Records only Crossref returned are relevance matches on loose words, not matches to the query: they are
    # shown, never added.
    addable = [r for r in records if r["found_in"] != [LABELS["crossref"]]]
    if add and addable:
        tool = lambda r: "search_literature: " + ", ".join(r["found_in"])
        payload = [{k: r.get(k) for k in RECORD_FIELDS if r.get(k) not in (None, "")}
                   | {"source_tool": tool(r), "staged": bool(staged)} for r in addable]
        added = add_papers(conn, actor, payload)
    for r in records:
        r["in_library"] = _library_code(conn, r)
    codes_by_source: dict[str, list[str]] = {}
    for r in records:
        if r["in_library"]:
            for s in r["found_in"]:
                codes_by_source.setdefault(s, []).append(r["in_library"])
    with write_tx(conn):
        searches = _log(conn, actor, results, query, how="search_literature", target=target,
                        years=_years(from_year, to_year), purpose=purpose, disconfirmation=False,
                        codes_by_source=codes_by_source)
    if not with_abstracts:
        for r in records:
            r.pop("abstract", None)
    failed = [r.summary() for r in results if not r.ok]
    return {"query": query, "query_warnings": _warnings(conn, query),
            "sources": [r.summary() for r in results],
            "missing": [f["error"] for f in failed],
            "records": records, "unique_records": len(records),
            "only_one_source": sum(1 for r in records if len(r["found_in"]) == 1),
            "added": [{k: a.get(k) for k in ("status", "code", "title", "message")} for a in added],
            "staged": bool(add and staged), "searches_logged": searches,
            "not_added_crossref_only": (len(records) - len(addable)) if add else 0,
            "not_machine_queryable": manual_sweeps(conn)}


# ------------------------------------------------------------------ the "Find papers" button
STOPWORDS = frozenset("""a about after all among an and any are as at be been before being between both but by can could did do
does during each for from had has have how if in into is it its may more most much new no not of on only or other our over
same should so some such than that the their them then there these they this those through to under up use used uses
using via was we were what when where whether which while who whose why will with within without would you your
analysis approach assessment case effect effects evaluation impact role study""".split())
MAX_TERMS = 8


def topic_query(conn: sqlite3.Connection, topic: str) -> str:
    """The topic's saved query, else the words of its title joined with OR. All of a title's words together
    (AND) nearly always find nothing; the order of the results does the narrowing."""
    row = conn.execute("SELECT title, openalex_queries FROM topics WHERE code = ?", (topic.strip().upper(),)).fetchone()
    if row is None:
        raise NotFound(f"No topic {topic!r}.")
    saved = clean((loads(row["openalex_queries"], {}) or {}).get("core"))
    if saved:
        return saved
    words = [w for w in re.findall(r"[^\W_]+(?:-[^\W_]+)*", row["title"])
             if len(w) > 2 and not w.isdigit() and w.lower() not in STOPWORDS]
    words = list({w.lower(): w for w in words}.values())[:MAX_TERMS]
    if not words:
        raise RuleViolation("The title has no words to search with. Type your own search words.")
    return " OR ".join(words)


def _match(query: str, rec: dict) -> int:
    """How many of the query's words a record has; a word in the title counts twice."""
    words = {w.rstrip("s") for w in re.findall(r"[^\W_]+", query.lower()) if len(w) > 2} - {"and", "not"}
    title, abstract = (rec.get("title") or "").lower(), (rec.get("abstract") or "").lower()
    return sum(2 if w in title else 1 if w in abstract else 0 for w in words)


def find_for_topic(conn: sqlite3.Connection, actor: Actor, topic: str, *, query: str | None = None,
                   sources: list[str] | None = None, http: Http | None = None, searchers: dict | None = None) -> dict:
    query = clean(query) or topic_query(conn, topic)
    out = search_literature(conn, actor, query, sources=sources, topic=topic, with_abstracts=True,
                            purpose="Find papers for this topic (the count says nothing about novelty)",
                            http=http, searchers=searchers)
    out["records"].sort(key=lambda r: -_match(query, r))       # stable: ties keep the sources' own order
    return out


def add_to_topic(conn: sqlite3.Connection, actor: Actor, topic: str, records: list[dict]) -> dict:
    if not isinstance(records, list) or not records or not all(isinstance(r, dict) for r in records):
        raise RuleViolation("Choose at least one paper.")
    _target(conn, topic, None)                                 # refuse an unknown topic before adding anything
    payload = [{k: r.get(k) for k in RECORD_FIELDS if r.get(k) not in (None, "")}
               | {"source_tool": "Find papers: " + ", ".join(map(str, r.get("found_in") or []))} for r in records]
    with write_tx(conn):
        results = add_papers(conn, actor, payload)
        codes = [r["code"] for r in results if r.get("code")]
        if codes:
            link_evidence(conn, actor, codes, "context", topic=topic)
    return {"linked": codes, "problems": [r for r in results if not r.get("code")]}


def check_novelty(conn: sqlite3.Connection, actor: Actor, query: str, *, topic: str | None = None,
                  cell: str | None = None, from_year: int | None = None, to_year: int | None = None,
                  limit: int = 50, purpose: str | None = None, http: Http | None = None,
                  searchers: dict | None = None) -> dict:
    query, limit, sources = _check(conn, query, limit, None)
    target = _target(conn, topic, cell)
    from ..config import contact_email
    email = contact_email((get_setting(conn, "openalex") or {}).get("email"))
    home = _home(conn)
    results = lit.run(_http(http), query, sources=sources, limit=limit, from_year=from_year, to_year=to_year, home=home,
                      email=email, searchers=searchers)
    if not any(r.ok for r in results):
        # Nothing to compare: save no check and log no searches, so an outage never looks like a result.
        raise StudioError(no_source_answered(results))
    cmp = lit.compare(results)
    merged = lit.merge([r for r in results if r.ok])
    codes_by_source: dict[str, list[str]] = {}
    for r in merged:
        code = _library_code(conn, r)
        if code:
            for s in r["found_in"]:
                codes_by_source.setdefault(s, []).append(code)
    sweeps = manual_sweeps(conn)
    metrics = None
    if target["topic_id"] or target["cell_id"]:
        from .gaps import latest
        metrics = latest(conn, **({"topic_id": target["topic_id"]} if target["topic_id"] else {"cell_id": target["cell_id"]}))
    result = {"query": query, "query_warnings": _warnings(conn, query), "years": _years(from_year, to_year),
              "home": {"country": home.get("name"), "region": home.get("region")}, **cmp,
              "not_machine_queryable": sweeps,
              "openalex_gap_metrics": None if metrics is None else {
                  "query": metrics["query_core"], "novelty_signal": metrics["novelty_signal"],
                  "disputed": metrics["disputed"], "fetched_at": metrics["fetched_at"]}}
    with write_tx(conn):
        result["searches_logged"] = _log(conn, actor, results, query, how="check_novelty", target=target,
                                         years=_years(from_year, to_year), purpose=purpose or "Cross-source novelty check",
                                         disconfirmation=True, codes_by_source=codes_by_source)
        code = next_code(conn, "novelty_checks", "N", 3)
        conn.execute("""INSERT INTO novelty_checks (code, query, from_year, to_year, topic_id, cell_id, result,
                                                    created_at, created_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                     (code, query, from_year, to_year, target["topic_id"], target["cell_id"], dumps(result),
                      now_iso(), actor.who))
        log_change(conn, actor, "novelty_check", code, "create", None,
                   {"query": query, "topic": target["topic"], "cell": target["cell"],
                    "totals": {s["source"]: s["total"] for s in cmp["sources"]}, "disagreement": cmp["disagreement"]})
    result["code"] = code
    return result


def latest_novelty_check(conn: sqlite3.Connection, *, topic_id: int | None = None) -> dict | None:
    row = conn.execute("SELECT * FROM novelty_checks WHERE topic_id = ? ORDER BY id DESC LIMIT 1", (topic_id,)).fetchone()
    if row is None:
        return None
    result = loads(row["result"], {})
    # Worked out again: checks saved by older versions said "agree" even when nothing was found.
    return {**result, "headline": lit.headline(result["sources"], result["disagreement"]), "code": row["code"],
            "created_at": row["created_at"], "created_by": row["created_by"]}
