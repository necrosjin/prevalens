"""Importing reference files into the library and exporting the library for Zotero."""
from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from ..dataio.references import make_citation_key, parse_references, to_bibtex, to_ris
from ..db.connection import write_tx
from .common import Actor, RuleViolation, clean, loads
from .papers import add_papers, find_papers, update_paper

MAX_IMPORT = 2000


def import_references(conn: sqlite3.Connection, actor: Actor, text: str, *, source_tool: str | None = None,
                      tags: list[str] | None = None) -> dict:
    """Parse BibTeX, RIS or MEDLINE text and add the papers (de-duplicated by DOI and PMID).

    Papers without a citation key get one, so they can be exported to Zotero and cited later."""
    parsed = parse_references(text or "")
    if parsed["format"] is None:
        raise RuleViolation(parsed["problems"][0])
    papers = parsed["papers"][:MAX_IMPORT]
    taken = {r[0] for r in conn.execute("SELECT citation_key FROM papers WHERE citation_key IS NOT NULL")}
    extra_tags = [t for t in (tags or []) if t]
    for p in papers:
        if source_tool:
            p["source_tool"] = source_tool
        p["tags"] = list(dict.fromkeys((p.get("tags") or []) + extra_tags))
        key = p.get("citation_key")
        if not key or key in taken:
            p["citation_key"] = make_citation_key(p, taken)
        else:
            taken.add(key)
    results = add_papers(conn, actor.with_(source=source_tool or f"{parsed['format']} import"), papers)
    counts: dict[str, int] = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    problems = parsed["problems"] + ([f"Only the first {MAX_IMPORT} entries were read."] if len(parsed["papers"]) > MAX_IMPORT else [])
    return {"format": parsed["format"], "found": len(parsed["papers"]), "counts": counts, "results": results,
            "problems": problems}


def assign_citation_keys(conn: sqlite3.Connection, actor: Actor) -> int:
    """Give every paper without a citation key a stable one (surname + year + first title word)."""
    taken = {r[0] for r in conn.execute("SELECT citation_key FROM papers WHERE citation_key IS NOT NULL")}
    rows = [dict(r) for r in conn.execute("SELECT code, title, authors, year FROM papers WHERE citation_key IS NULL ORDER BY id")]
    with write_tx(conn):
        for r in rows:
            update_paper(conn, actor.with_(reason="Citation key for export"), r["code"], citation_key=make_citation_key(r, taken))
    return len(rows)


def export_references(conn: sqlite3.Connection, actor: Actor, out_dir: str | Path, fmt: str = "bibtex", *,
                      tag: str | None = None, topic: str | None = None) -> dict:
    if fmt not in ("bibtex", "ris"):
        raise RuleViolation("Export format must be bibtex or ris.")
    assigned = assign_citation_keys(conn, actor)
    papers = find_papers(conn, tag=clean(tag), topic=clean(topic), limit=100_000) if (tag or topic) else \
        [dict(r) | {"tags": loads(r["tags"], [])} for r in conn.execute("SELECT * FROM papers WHERE archived = 0 ORDER BY id")]
    text = to_bibtex(papers) if fmt == "bibtex" else to_ris(papers)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    suffix = "bib" if fmt == "bibtex" else "ris"
    name = "library" + (f"_{tag}" if tag else "") + (f"_{topic}" if topic else "")
    path = out / f"{name}_{datetime.now():%Y-%m-%d_%H%M%S}.{suffix}"
    path.write_text(text, encoding="utf-8", newline="\n")
    return {"path": str(path), "papers": len(papers), "keys_assigned": assigned}
