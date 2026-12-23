"""Multi-source literature search: run one query on several sources at once, merge the records, and
compare the counts. Pure functions over a :class:`~thesis_studio.literature.http.Http`; nothing here
touches the database (services/literature.py does that).

Why several sources: a novelty verdict from one source is not evidence. Sources index different journals,
search different fields and treat boolean queries differently; a paper found by only one source, or a
source that returns under half of another's count, is exactly what the student needs to see.
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

from ..ranking.novelty import NO_SCORE
from ..services.common import normalize_text
from .http import Http, SourceError
from .sources import COMPARABLE, LABELS, NOT_QUERIED, ORDER, SEARCHERS, SourceResult

__all__ = ["run", "merge", "compare", "headline", "query_warnings", "Http", "SourceError", "ORDER", "LABELS", "NOT_QUERIED"]


def run(http: Http, query: str, *, sources: list[str] | None = None, limit: int = 25,
        from_year: int | None = None, to_year: int | None = None, home: dict | None = None,
        email: str | None = None, searchers: dict | None = None) -> list[SourceResult]:
    """Query every source in parallel. A source that fails returns a result with ``error`` set; the others
    are unaffected. ``home`` = {"name", "code", "region_names", "region_codes"} for country counts."""
    searchers = searchers or SEARCHERS
    keys = [s for s in (sources or ORDER) if s in searchers]
    unknown = [s for s in (sources or []) if s not in SEARCHERS]
    if unknown:
        raise ValueError(f"Unknown source(s) {', '.join(unknown)}. Sources: {', '.join(ORDER)}.")
    years = (from_year, to_year)
    home = home or {}

    def one(key: str) -> SourceResult:
        try:
            if key == "openalex":
                return searchers[key](http, query, limit=limit, years=years, home_code=home.get("code"),
                                      region_codes=home.get("region_codes"), email=email)
            names = home.get("name")
            extra = {"email": email} if key == "crossref" else {}
            return searchers[key](http, query, limit=limit, years=years, home=[names] if names else None,
                                  region=home.get("region_names"), **extra)
        except SourceError as e:
            return SourceResult(key, error=str(e))
        except Exception as e:  # a malformed answer must not sink the other sources
            return SourceResult(key, error=f"{LABELS.get(key, key)}: unexpected answer ({type(e).__name__}: {e})")

    with ThreadPoolExecutor(max_workers=len(keys) or 1) as pool:
        return list(pool.map(one, keys))


# ------------------------------------------------------------------ merging
def identity(rec: dict) -> tuple[str, str]:
    if rec.get("doi"):
        return ("doi", rec["doi"].lower())
    if rec.get("pmid"):
        return ("pmid", str(rec["pmid"]))
    return ("title", normalize_text(rec.get("title")))


def merge(results: list[SourceResult]) -> list[dict]:
    """One record per paper: matched on DOI first, then PMID, then normalised title. ``found_in`` lists
    every source that returned it, in the fixed source order; empty fields are filled from later sources."""
    by_doi: dict[str, dict] = {}
    by_pmid: dict[str, dict] = {}
    by_title: dict[str, dict] = {}
    merged: list[dict] = []
    for res in sorted((r for r in results if r.ok), key=lambda r: ORDER.index(r.source)):
        for rec in res.records:
            if not rec.get("title"):
                continue
            t = normalize_text(rec["title"])
            hit = (by_doi.get(rec["doi"]) if rec.get("doi") else None) or \
                  (by_pmid.get(str(rec["pmid"])) if rec.get("pmid") else None) or by_title.get(t)
            if hit is None:
                hit = {**rec, "found_in": []}
                merged.append(hit)
            else:
                for k, v in rec.items():
                    if v not in (None, "") and hit.get(k) in (None, ""):
                        hit[k] = v
            if LABELS[res.source] not in hit["found_in"]:
                hit["found_in"].append(LABELS[res.source])
            if hit.get("doi"):
                by_doi[hit["doi"]] = hit
            if hit.get("pmid"):
                by_pmid[str(hit["pmid"])] = hit
            by_title[normalize_text(hit["title"])] = hit
    return merged


# ------------------------------------------------------------------ comparing
def headline(sources: list[dict], flags: list[str]) -> str:
    """The one-line result, from the sources' summaries. Agreement needs two sources that found something."""
    counted = [s for s in sources if s["comparable"] and s["total"] is not None]
    if flags:
        return flags[0]
    if not any(s["total"] for s in counted):
        return NO_SCORE
    if len(counted) == 1:
        return f"Only {counted[0]['source']} gave a count that can be compared, so check it by hand too."
    return "The sources broadly agree on the size of this literature."


def compare(results: list[SourceResult]) -> dict:
    """Per-source counts, overlap of the records each returned, and disagreement between comparable
    sources (one returns under half of another). Disagreement is the headline."""
    ok = [r for r in results if r.ok]
    comp = [r for r in ok if COMPARABLE[r.source]]
    names = [LABELS[r.source] for r in comp]
    pooled = merge(comp)
    union = len(pooled)
    inter = sum(1 for x in pooled if len(names) > 1 and set(names) <= set(x["found_in"]))
    only_one = {n: sum(1 for x in pooled if x["found_in"] == [n]) for n in names}
    flags = []
    comparable = [r for r in ok if COMPARABLE[r.source] and r.total is not None]
    for i, a in enumerate(comparable):
        for b in comparable[i + 1:]:
            lo, hi = sorted((a, b), key=lambda r: r.total)
            if hi.total > 0 and lo.total < hi.total / 2:
                flags.append(f"{LABELS[lo.source]} returned {lo.total}, under half of {LABELS[hi.source]} "
                             f"({hi.total}) for the same query.")
    for attr, what in (("home_total", "from the home country"), ("region_total", "from the home region")):
        vals = [r for r in comparable if getattr(r, attr) is not None]
        for i, a in enumerate(vals):
            for b in vals[i + 1:]:
                lo, hi = sorted((a, b), key=lambda r: getattr(r, attr))
                if getattr(hi, attr) > 0 and getattr(lo, attr) < getattr(hi, attr) / 2:
                    flags.append(f"Works {what}: {LABELS[lo.source]} {getattr(lo, attr)} against "
                                 f"{LABELS[hi.source]} {getattr(hi, attr)}.")
    failed = [r.error for r in results if not r.ok]
    if failed:
        flags.insert(0, "Not every source answered, so the comparison is incomplete: " + "; ".join(failed))
    sources = [r.summary() for r in results]
    return {"sources": sources,
            "overlap": {"records_compared": {LABELS[r.source]: len(r.records) for r in comp}, "union": union,
                        "in_every_source": inter, "only_in": only_one,
                        "note": "Among the records each comparable source returned (the first page), not the full "
                                "totals. Crossref is left out: its list is a relevance match."},
            "disagreement": flags,
            "headline": headline(sources, flags)}


# ------------------------------------------------------------------ query checks
def _top_level(query: str) -> list[str]:
    """Tokens outside parentheses and quotes."""
    out, depth, quote, buf = [], 0, False, ""
    for ch in query:
        if ch == '"':
            quote = not quote
        elif not quote and ch == "(":
            depth += 1
        elif not quote and ch == ")":
            depth = max(0, depth - 1)
        elif depth == 0 and not quote:
            buf += ch
            continue
        buf += " "
    out = buf.split()
    return out


QUERY_EXAMPLE = "insomnia AND (smartphone OR tablet)"


def query_warnings(query: str | None, example: str = QUERY_EXAMPLE) -> list[str]:
    """Shapes of query that are known to inflate counts."""
    if not query:
        return []
    top = _top_level(query)
    warnings = []
    if "OR" in top:
        warnings.append("An OR outside brackets joins whole concepts, so the count includes works about either "
                        "side alone. Put synonyms of one concept in brackets and join concepts with AND, for "
                        f"example: {example}.")
    if re.search(r"\b(and|or|not)\b", query) and not re.search(r"\b(AND|OR|NOT)\b", query):
        warnings.append("Lower-case and/or/not are read as words, not operators; write them in capitals.")
    if query.count('"') % 2:
        warnings.append("An unmatched quote mark changes what is searched.")
    if query.count("(") != query.count(")"):
        warnings.append("Brackets do not match.")
    return warnings
