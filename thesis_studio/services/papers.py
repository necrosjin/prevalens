"""Papers library: add (with de-duplication), find, update, and the research gaps papers state.

De-duplication rules
1. Same DOI or same PMID → the existing paper. Blank fields are filled in; filled fields are
   never overwritten (use update_paper for corrections).
2. DOI points to one paper and PMID to another → conflict, nothing written.
3. No identifier match but a near-identical title (same or adjacent year) → reported as a
   possible duplicate and not inserted, unless force_new is set.
"""
from __future__ import annotations

import re
import sqlite3
from difflib import SequenceMatcher
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from ..db.connection import write_tx
from ..research import gap_types
from .audit import diff, log_change
from .common import (Actor, NotFound, RuleViolation, StudioError, clean, dumps, loads, next_code,
                     normalize_text, now_iso, row_to_dict, savepoint)

EvidenceType = Literal["systematic_review", "review", "primary", "preprint", "grey"]
TITLE_MATCH_RATIO = 0.92

_DOI_PREFIX = re.compile(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", re.I)
_DOI_SHAPE = re.compile(r"^10\.\d{4,9}/\S+$")

SCALAR_FIELDS = ("doi", "pmid", "pmcid", "openalex_id", "title", "authors", "year", "journal", "country",
                 "study_design", "sample_size", "host_species", "aim", "method", "key_findings", "abstract",
                 "url", "pdf_path", "evidence_type", "source_tool", "citation_key", "zotero_key", "staged")
UPDATABLE_FIELDS = tuple(f for f in SCALAR_FIELDS if f not in ("doi", "pmid")) + ("tags", "archived")


def normalize_doi(value: str | None) -> str | None:
    value = clean(value)
    if value is None:
        return None
    doi = _DOI_PREFIX.sub("", value.strip()).strip().lower()
    if not _DOI_SHAPE.match(doi):
        raise ValueError(f"{value!r} does not look like a DOI (expected 10.xxxx/...).")
    return doi


def normalize_pmid(value: Any) -> str | None:
    value = clean(str(value)) if value is not None else None
    if value is None:
        return None
    pmid = re.sub(r"^pmid:?\s*", "", value, flags=re.I).strip()
    if not pmid.isdigit():
        raise ValueError(f"{value!r} is not a PMID (digits only).")
    return pmid


class PaperIn(BaseModel):
    """One paper as sent by the research chat or typed into the app."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=3)
    doi: str | None = None
    pmid: str | None = None
    pmcid: str | None = None
    openalex_id: str | None = None
    authors: str | None = None
    year: int | None = Field(default=None, ge=1900, le=2100)
    journal: str | None = None
    country: str | None = None
    study_design: str | None = None
    sample_size: str | None = None
    host_species: str | None = None
    aim: str | None = None
    method: str | None = None
    key_findings: str | None = None
    abstract: str | None = None
    url: str | None = None
    pdf_path: str | None = None
    evidence_type: EvidenceType = "primary"
    source_tool: str | None = None
    citation_key: str | None = None
    zotero_key: str | None = None
    tags: list[str] = Field(default_factory=list)
    staged: bool = Field(default=False, description="Created by a bulk search and not read yet (own filter on the Papers page).")
    stated_gaps: list[str] = Field(default_factory=list, description="Research gaps the paper itself names.")
    force_new: bool = Field(default=False, description="Insert even if a near-identical title exists.")

    @field_validator("doi", mode="before")
    @classmethod
    def _doi(cls, v):
        return normalize_doi(v)

    @field_validator("pmid", mode="before")
    @classmethod
    def _pmid(cls, v):
        return normalize_pmid(v)

    @field_validator("sample_size", mode="before")
    @classmethod
    def _sample_size(cls, v):
        return None if v is None else str(v)


def _parse_paper(p: PaperIn | dict) -> PaperIn:
    if isinstance(p, PaperIn):
        return p
    try:
        return PaperIn.model_validate(p)
    except ValidationError as e:
        problems = "; ".join(f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors())
        raise RuleViolation(f"Paper not valid: {problems}") from None


def _paper_row(conn: sqlite3.Connection, where: str, arg: Any) -> dict | None:
    return row_to_dict(conn.execute(f"SELECT * FROM papers WHERE {where}", (arg,)).fetchone())


def get_paper_row(conn: sqlite3.Connection, code: str) -> dict:
    row = _paper_row(conn, "code = ?", (code or "").strip().upper())
    if row is None:
        raise NotFound(f"No paper {code!r}.")
    return row


def resolve_paper_ids(conn: sqlite3.Connection, codes: list[str]) -> list[int]:
    """Paper codes (P-0001) → ids, in order. Unknown codes raise NotFound naming them all."""
    ids, missing = [], []
    for c in codes:
        row = conn.execute("SELECT id FROM papers WHERE code = ?", ((c or "").strip().upper(),)).fetchone()
        if row is None:
            missing.append(c)
        else:
            ids.append(row["id"])
    if missing:
        raise NotFound(f"Unknown paper code(s): {', '.join(map(str, missing))}.")
    return ids


def _near_duplicate(conn: sqlite3.Connection, title_norm: str, year: int | None) -> dict | None:
    if year is None:
        rows = conn.execute("SELECT id, code, title, title_norm, year FROM papers WHERE archived = 0")
    else:
        rows = conn.execute(
            """SELECT id, code, title, title_norm, year FROM papers
               WHERE archived = 0 AND (year IS NULL OR abs(year - ?) <= 1)""", (year,))
    best, best_ratio = None, 0.0
    for r in rows:
        if r["title_norm"] == title_norm:
            return dict(r)
        m = SequenceMatcher(None, title_norm, r["title_norm"])
        if m.real_quick_ratio() < TITLE_MATCH_RATIO or m.quick_ratio() < TITLE_MATCH_RATIO:
            continue
        ratio = m.ratio()
        if ratio >= TITLE_MATCH_RATIO and ratio > best_ratio:
            best, best_ratio = dict(r), ratio
    return best


def _split_type(text: str) -> tuple[str, str | None]:
    """'[methodological] Only one test was used' -> (text, 'methodological'). Unknown brackets stay in the text."""
    m = re.match(r"^\s*\[([^\]]+)\]\s*(.+)$", text or "", re.S)
    if m:
        try:
            return m.group(2), gap_types.check(m.group(1))
        except ValueError:
            pass
    return text, None


def _add_gaps(conn: sqlite3.Connection, actor: Actor, paper: dict, gaps: list[str],
              gap_type: str | None = None) -> list[str]:
    added = []
    for text in gaps:
        text, typed = _split_type(text)
        kind = typed or gap_type
        text = clean(text)
        if not text:
            continue
        norm = normalize_text(text)
        if conn.execute("SELECT 1 FROM research_gaps WHERE paper_id = ? AND text_norm = ?",
                        (paper["id"], norm)).fetchone():
            continue
        code = next_code(conn, "research_gaps", "G", 4)
        conn.execute(
            """INSERT INTO research_gaps (code, paper_id, text, text_norm, gap_type, created_at, created_by)
               VALUES (?, ?, ?, ?, ?, ?, ?)""", (code, paper["id"], text, norm, kind, now_iso(), actor.who))
        log_change(conn, actor, "gap", code, "create", None, {"paper": paper["code"], "text": text, "gap_type": kind})
        added.append(code)
    return added


def _add_one(conn: sqlite3.Connection, actor: Actor, p: PaperIn) -> dict:
    by_doi = _paper_row(conn, "doi = ?", p.doi) if p.doi else None
    by_pmid = _paper_row(conn, "pmid = ?", p.pmid) if p.pmid else None
    if by_doi and by_pmid and by_doi["id"] != by_pmid["id"]:
        return {"status": "conflict", "title": p.title,
                "message": f"DOI matches {by_doi['code']} but PMID matches {by_pmid['code']}; nothing written."}
    existing = by_doi or by_pmid
    source = p.source_tool or actor.source
    if existing:
        # The other identifier must not belong to a different paper.
        for field in ("doi", "pmid"):
            value = getattr(p, field)
            if value and not existing[field]:
                other = _paper_row(conn, f"{field} = ?", value)
                if other and other["id"] != existing["id"]:
                    return {"status": "conflict", "title": p.title,
                            "message": f"{field.upper()} {value} already belongs to {other['code']}."}
        fill = {}
        for field in SCALAR_FIELDS:
            new = getattr(p, field) if field != "source_tool" else source
            if field == "evidence_type":
                continue  # defaulted field: change it with update_paper, never by merge
            if new not in (None, "") and existing.get(field) in (None, ""):
                fill[field] = new
        old_tags = loads(existing["tags"], [])
        tags = old_tags + [t for t in p.tags if t not in old_tags]
        if tags != old_tags:
            fill["tags"] = dumps(tags)
        if fill:
            sets = ", ".join(f"{k} = ?" for k in fill)
            conn.execute(f"UPDATE papers SET {sets}, updated_at = ? WHERE id = ?",
                         [*fill.values(), now_iso(), existing["id"]])
            before, after = diff(existing, {**existing, **fill})
            log_change(conn, actor, "paper", existing["code"], "update", before, after)
        gaps = _add_gaps(conn, actor, existing, p.stated_gaps)
        status = "merged" if (fill or gaps) else "unchanged"
        return {"status": status, "code": existing["code"], "title": existing["title"],
                "filled": sorted(fill), "gaps_added": gaps}

    title_norm = normalize_text(p.title)
    if not p.force_new:
        near = _near_duplicate(conn, title_norm, p.year)
        if near:
            return {"status": "possible_duplicate", "title": p.title, "matches": near["code"],
                    "message": (f"Looks like {near['code']} ({near['title']!r}, {near['year']}). Not added. "
                                "If it really is a different paper, send it again with force_new=true.")}
    if p.citation_key and _paper_row(conn, "citation_key = ?", p.citation_key):
        raise RuleViolation(f"Citation key {p.citation_key!r} is already used.")
    code = next_code(conn, "papers", "P", 4)
    ts = now_iso()
    values = {f: getattr(p, f) for f in SCALAR_FIELDS}
    values["source_tool"] = source
    values.update(code=code, title_norm=title_norm, tags=dumps(p.tags),
                  created_at=ts, created_by=actor.who, updated_at=ts)
    cols = ", ".join(values)
    conn.execute(f"INSERT INTO papers ({cols}) VALUES ({', '.join('?' * len(values))})", list(values.values()))
    paper = get_paper_row(conn, code)
    log_change(conn, actor, "paper", code, "create", None,
               {k: v for k, v in values.items() if v not in (None, "", "[]") and k != "title_norm"})
    gaps = _add_gaps(conn, actor, paper, p.stated_gaps)
    return {"status": "created", "code": code, "title": p.title, "gaps_added": gaps}


def add_papers(conn: sqlite3.Connection, actor: Actor, papers: list[PaperIn | dict]) -> list[dict]:
    """Add papers one by one. Each result says created, merged, unchanged, possible_duplicate,
    conflict or error; one bad paper never blocks the others."""
    results = []
    with write_tx(conn):
        for raw in papers:
            try:
                p = _parse_paper(raw)
                with savepoint(conn):
                    results.append(_add_one(conn, actor, p))
            except (StudioError, sqlite3.IntegrityError) as e:
                title = raw.get("title") if isinstance(raw, dict) else getattr(raw, "title", None)
                results.append({"status": "error", "title": title, "message": str(e)})
    return results


def update_paper(conn: sqlite3.Connection, actor: Actor, code: str, **fields) -> dict:
    """Correct a paper's fields (overwrites). DOI and PMID cannot be changed here."""
    unknown = set(fields) - set(UPDATABLE_FIELDS)
    if unknown:
        raise RuleViolation(f"Cannot update {', '.join(sorted(unknown))} on a paper.")
    with write_tx(conn):
        paper = get_paper_row(conn, code)
        changes = {}
        for k, v in fields.items():
            if k == "tags":
                changes[k] = dumps(list(v or []))
            elif k in ("archived", "staged"):
                changes[k] = 1 if v else 0
            else:
                changes[k] = clean(v)
        if "title" in changes:
            if not changes["title"]:
                raise RuleViolation("A paper needs a title.")
            changes["title_norm"] = normalize_text(changes["title"])
        if "evidence_type" in changes and changes["evidence_type"] not in EvidenceType.__args__:
            raise RuleViolation(f"evidence_type must be one of {', '.join(EvidenceType.__args__)}.")
        before, after = diff(paper, {**paper, **changes})
        if after:
            sets = ", ".join(f"{k} = ?" for k in after)
            conn.execute(f"UPDATE papers SET {sets}, updated_at = ? WHERE id = ?",
                         [*after.values(), now_iso(), paper["id"]])
            log_change(conn, actor, "paper", paper["code"], "update", before, after)
        return get_paper_row(conn, code)


def add_gap(conn: sqlite3.Connection, actor: Actor, paper_code: str, text: str, quote: str | None = None,
            gap_type: str | None = None) -> str:
    try:
        gap_type = gap_types.check(gap_type)
    except ValueError as e:
        raise RuleViolation(str(e)) from None
    with write_tx(conn):
        paper = get_paper_row(conn, paper_code)
        added = _add_gaps(conn, actor, paper, [text], gap_type)
        if not added:
            raise RuleViolation(f"{paper['code']} already has that gap recorded.")
        if quote:
            conn.execute("UPDATE research_gaps SET quote = ? WHERE code = ?", (clean(quote), added[0]))
        return added[0]


def set_gap_type(conn: sqlite3.Connection, actor: Actor, gap_code: str, gap_type: str | None) -> dict:
    """Label (or clear) the type of a stated research gap."""
    try:
        kind = gap_types.check(gap_type)
    except ValueError as e:
        raise RuleViolation(str(e)) from None
    with write_tx(conn):
        row = conn.execute("SELECT * FROM research_gaps WHERE code = ?", ((gap_code or "").strip().upper(),)).fetchone()
        if row is None:
            raise NotFound(f"No research gap {gap_code!r}. Codes look like G-0001.")
        if row["gap_type"] != kind:
            conn.execute("UPDATE research_gaps SET gap_type = ? WHERE id = ?", (kind, row["id"]))
            log_change(conn, actor, "gap", row["code"], "update", {"gap_type": row["gap_type"]}, {"gap_type": kind})
        return {"code": row["code"], "text": row["text"], "gap_type": kind}


def gap_summary(conn: sqlite3.Connection, paper_ids: list[int] | None = None) -> dict:
    """Stated research gaps by type, for all papers or the given ones."""
    sql = """SELECT g.code, g.text, g.gap_type, p.code AS paper, p.year FROM research_gaps g
             JOIN papers p ON p.id = g.paper_id"""
    args: list = []
    if paper_ids is not None:
        if not paper_ids:
            return {"total": 0, "by_type": {k: 0 for k in gap_types.GAP_TYPES} | {"untyped": 0}, "items": []}
        sql += f" WHERE g.paper_id IN ({', '.join('?' * len(paper_ids))})"
        args = list(paper_ids)
    items = [dict(r) for r in conn.execute(sql + " ORDER BY g.id", args)]
    by_type = {k: 0 for k in gap_types.GAP_TYPES} | {"untyped": 0}
    for it in items:
        by_type[it["gap_type"] or "untyped"] += 1
    return {"total": len(items), "by_type": by_type, "items": items}


def _fts_query(text: str) -> str:
    words = re.findall(r"\w+", text)
    return " ".join(f'"{w}"' for w in words)


def find_papers(conn: sqlite3.Connection, *, text: str | None = None, doi: str | None = None,
                pmid: str | None = None, topic: str | None = None, cell: str | None = None,
                tag: str | None = None, year_from: int | None = None, include_archived: bool = False,
                limit: int = 25, staged: bool | None = False) -> list[dict]:
    """Search the library. Text search covers title, abstract, findings, authors and journal.
    ``staged``: False (default) the read library only, True only staged records, None both."""
    sql = "SELECT p.* FROM papers p"
    where, args = [], []
    if text and _fts_query(text):
        sql += " JOIN papers_fts f ON f.rowid = p.id"
        where.append("papers_fts MATCH ?")
        args.append(_fts_query(text))
    if doi:
        where.append("p.doi = ?")
        args.append(normalize_doi(doi))
    if pmid:
        where.append("p.pmid = ?")
        args.append(normalize_pmid(pmid))
    if topic:
        where.append("p.id IN (SELECT el.paper_id FROM evidence_links el JOIN topics t ON t.id = el.topic_id "
                     "WHERE t.code = ?)")
        args.append(topic.strip().upper())
    if cell:
        where.append("p.id IN (SELECT el.paper_id FROM evidence_links el JOIN framework_cells c "
                     "ON c.id = el.cell_id WHERE c.code = ?)")
        args.append(cell.strip().upper())
    if tag:
        where.append("EXISTS (SELECT 1 FROM json_each(p.tags) WHERE json_each.value = ?)")
        args.append(tag)
    if year_from:
        where.append("p.year >= ?")
        args.append(year_from)
    if not include_archived:
        where.append("p.archived = 0")
    if staged is not None:
        where.append("p.staged = ?")
        args.append(1 if staged else 0)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY " + ("bm25(papers_fts)" if text and _fts_query(text) else "p.year DESC, p.id DESC")
    sql += " LIMIT ?"
    args.append(max(1, min(int(limit), 200)))
    out = []
    for r in conn.execute(sql, args):
        d = dict(r)
        d.pop("title_norm", None)
        d["tags"] = loads(d["tags"], [])
        out.append(d)
    return out


def get_paper(conn: sqlite3.Connection, code: str) -> dict:
    """A paper with its stated gaps, evidence links and the searches that found it."""
    p = get_paper_row(conn, code)
    p.pop("title_norm", None)
    p["tags"] = loads(p["tags"], [])
    p["gaps"] = [dict(r) for r in conn.execute(
        "SELECT code, text, quote, gap_type FROM research_gaps WHERE paper_id = ? ORDER BY id", (p["id"],))]
    p["links"] = [dict(r) for r in conn.execute(
        """SELECT el.role, el.note, t.code AS topic, c.code AS cell, g.code AS gap
           FROM evidence_links el
           LEFT JOIN topics t ON t.id = el.topic_id
           LEFT JOIN framework_cells c ON c.id = el.cell_id
           LEFT JOIN research_gaps g ON g.id = el.gap_id
           WHERE el.paper_id = ? ORDER BY el.id""", (p["id"],))]
    p["found_by"] = [r["code"] for r in conn.execute(
        """SELECT s.code FROM search_results sr JOIN searches s ON s.id = sr.search_id
           WHERE sr.paper_id = ? ORDER BY s.id""", (p["id"],))]
    return p
