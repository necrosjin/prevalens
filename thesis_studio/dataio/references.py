"""Reference import and export, Zotero-compatible.

Reads BibTeX (Zotero, Google Scholar), RIS (Zotero, Scopus, most databases) and MEDLINE / .nbib
(PubMed's "Send to > Citation manager"). Writes BibTeX and RIS with stable citation keys.
Parsing is forgiving: a malformed entry is reported, never fatal for the rest.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Iterable

# ------------------------------------------------------------------ helpers
_LATEX = {r"\&": "&", r"\%": "%", r"\_": "_", r"\$": "$", r"\#": "#", "--": "–", "~": " "}
_ACCENT = re.compile(r"\\[`'^\"~=.uvHcdbk]\{?([A-Za-z])\}?")


def _latex_to_text(s: str) -> str:
    s = _ACCENT.sub(r"\1", s)
    for a, b in _LATEX.items():
        s = s.replace(a, b)
    s = s.replace("{", "").replace("}", "")
    return " ".join(s.split())


def _evidence_type(title: str, venue: str, entry_type: str = "") -> str:
    t, v = (title or "").lower(), (venue or "").lower()
    if re.search(r"systematic review|meta-analys|meta analys", t):
        return "systematic_review"
    if "rxiv" in v or "preprint" in v or "research square" in v or entry_type in ("unpublished",):
        return "preprint"
    if re.search(r"\breview\b", t):
        return "review"
    return "primary"


def _year(s: str | None) -> int | None:
    m = re.search(r"(19|20)\d{2}", s or "")
    return int(m.group(0)) if m else None


def _doi(s: str | None) -> str | None:
    if not s:
        return None
    m = re.search(r"10\.\d{4,9}/\S+", s)
    return m.group(0).rstrip(".,;") if m else None


def _paper(title, authors, year, journal, doi, pmid, abstract, url, keywords, citation_key=None, entry_type="",
           pmcid=None) -> dict:
    title = " ".join((title or "").split())
    return {k: v for k, v in {
        "title": title, "authors": authors or None, "year": year, "journal": journal or None, "doi": doi,
        "pmid": pmid, "pmcid": pmcid, "abstract": abstract or None, "url": url or None,
        "tags": [k for k in keywords if k][:12], "citation_key": citation_key or None,
        "evidence_type": _evidence_type(title, journal or "", entry_type),
    }.items() if v not in (None, "", [])}


# ------------------------------------------------------------------ BibTeX
def _bib_entries(text: str) -> Iterable[tuple[str, str, str]]:
    """Yields (entry type, citation key, body) using brace counting, so nested braces are safe."""
    i = 0
    while True:
        at = text.find("@", i)
        if at < 0:
            return
        m = re.match(r"@\s*(\w+)\s*[{(]", text[at:])
        if not m:
            i = at + 1
            continue
        kind = m.group(1).lower()
        start = at + m.end()
        depth, j = 1, start
        while j < len(text) and depth:
            if text[j] in "{(":
                depth += 1
            elif text[j] in "})":
                depth -= 1
            j += 1
        body = text[start:j - 1]
        i = j
        if kind in ("comment", "preamble", "string"):
            continue
        key, _, fields = body.partition(",")
        yield kind, key.strip(), fields


def _bib_fields(body: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    i, n = 0, len(body)
    while i < n:
        m = re.compile(r"\s*,?\s*([A-Za-z][\w-]*)\s*=\s*").match(body, i)
        if not m:
            break
        name = m.group(1).lower()
        i = m.end()
        if i >= n:
            break
        if body[i] == "{":
            depth, j = 1, i + 1
            while j < n and depth:
                depth += {"{": 1, "}": -1}.get(body[j], 0)
                j += 1
            value = body[i + 1:j - 1]
        elif body[i] == '"':
            j = i + 1
            while j < n and not (body[j] == '"' and body[j - 1] != "\\"):
                j += 1
            value = body[i + 1:j]
            j += 1
        else:
            m2 = re.compile(r"[^,}]+").match(body, i)
            value = m2.group(0) if m2 else ""
            j = i + len(value)
        fields[name] = _latex_to_text(value)
        i = j
    return fields


def _bib_authors(s: str) -> str:
    people = []
    for a in re.split(r"\s+and\s+", s):
        a = a.strip()
        if not a:
            continue
        if "," in a:
            last, first = (x.strip() for x in a.split(",", 1))
        else:
            parts = a.split()
            last, first = parts[-1], " ".join(parts[:-1])
        initials = "".join(p[0] for p in re.split(r"[\s.-]+", first) if p)
        people.append(f"{last} {initials}".strip())
    return ", ".join(people)


def parse_bibtex(text: str) -> tuple[list[dict], list[str]]:
    papers, problems = [], []
    for kind, key, body in _bib_entries(text):
        f = _bib_fields(body)
        if not f.get("title"):
            problems.append(f"Entry {key or '?'} has no title; skipped.")
            continue
        pmid = f.get("pmid", "").strip() if f.get("pmid", "").strip().isdigit() else None
        if pmid is None:
            m = re.search(r"PMID:?\s*(\d{5,9})", f"{f.get('note', '')} {f.get('extra', '')}", re.I)
            pmid = m.group(1) if m else None
        venue = f.get("journal") or f.get("journaltitle") or f.get("booktitle") or f.get("publisher") or f.get("howpublished", "")
        papers.append(_paper(
            f["title"], _bib_authors(f.get("author", "")), _year(f.get("year") or f.get("date")), venue,
            _doi(f.get("doi")) or _doi(f.get("url")), pmid, f.get("abstract"), f.get("url"),
            [k.strip() for k in re.split(r"[;,]", f.get("keywords", ""))], citation_key=key, entry_type=kind))
    return papers, problems


# ------------------------------------------------------------------ RIS and MEDLINE (.nbib)
def _tagged(text: str, pattern: str) -> list[list[tuple[str, str]]]:
    """Splits tagged records into lists of (tag, value); continuation lines join the previous value."""
    records, current = [], []
    tag_re = re.compile(pattern)
    for raw in text.splitlines():
        m = tag_re.match(raw)
        if m:
            tag, value = m.group(1).strip(), m.group(2).strip()
            if tag in ("ER",):
                if current:
                    records.append(current)
                current = []
                continue
            if tag == "PMID" and current:
                records.append(current)
                current = []
            current.append((tag, value))
        elif raw.startswith("      ") and current:
            t, v = current[-1]
            current[-1] = (t, f"{v} {raw.strip()}")
    if current:
        records.append(current)
    return records


def _first(rec: list[tuple[str, str]], *tags: str) -> str | None:
    for t in tags:
        for k, v in rec:
            if k == t and v:
                return v
    return None


def _all(rec: list[tuple[str, str]], *tags: str) -> list[str]:
    return [v for k, v in rec if k in tags and v]


def _ris_author(a: str) -> str:
    if "," in a:
        last, first = (x.strip() for x in a.split(",", 1))
        return f"{last} {''.join(p[0] for p in re.split(r'[\s.-]+', first) if p)}".strip()
    return a.strip()


def parse_ris(text: str) -> tuple[list[dict], list[str]]:
    papers, problems = [], []
    for rec in _tagged(text, r"^([A-Z][A-Z0-9])  -\s?(.*)$"):
        title = _first(rec, "TI", "T1", "CT")
        if not title:
            problems.append("A RIS record has no title; skipped.")
            continue
        ty = _first(rec, "TY") or ""
        venue = _first(rec, "JO", "JF", "T2", "JA", "J2", "PB") or ""
        doi = _doi(_first(rec, "DO")) or _doi(" ".join(_all(rec, "UR", "L1", "L2", "M3")))
        pmid = None
        for v in _all(rec, "AN", "C1", "M2", "N1"):
            m = re.search(r"(?:PMID:?\s*)?\b(\d{6,9})\b", v)
            if m and ("pmid" in v.lower() or v.strip().isdigit()):
                pmid = m.group(1)
                break
        papers.append(_paper(title, ", ".join(_ris_author(a) for a in _all(rec, "AU", "A1", "A2")[:30]),
                             _year(_first(rec, "PY", "Y1", "DA")), venue, doi, pmid, _first(rec, "AB", "N2"),
                             _first(rec, "UR"), _all(rec, "KW"), citation_key=_first(rec, "ID"),
                             entry_type="unpublished" if ty in ("UNPB", "MANSCPT") else ty.lower()))
    return papers, problems


def parse_medline(text: str) -> tuple[list[dict], list[str]]:
    papers, problems = [], []
    for rec in _tagged(text, r"^([A-Z]{2,4})\s*- (.*)$"):
        title = _first(rec, "TI", "BTI")
        if not title:
            continue
        doi = None
        for v in _all(rec, "LID", "AID"):
            if "[doi]" in v:
                doi = _doi(v)
                break
        pt = " ".join(_all(rec, "PT")).lower()
        venue = _first(rec, "JT", "TA") or ""
        p = _paper(title, ", ".join(_all(rec, "AU")[:30]), _year(_first(rec, "DP", "DEP")), venue, doi,
                   _first(rec, "PMID"), _first(rec, "AB"), None, _all(rec, "OT", "MH")[:8],
                   pmcid=_first(rec, "PMC"))
        # PubMed's publication types are better than guessing from the title.
        if "systematic review" in pt or "meta-analysis" in pt:
            p["evidence_type"] = "systematic_review"
        elif "preprint" in pt:
            p["evidence_type"] = "preprint"
        elif re.search(r"\breview\b", pt) and p["evidence_type"] != "systematic_review":
            p["evidence_type"] = "review"
        papers.append(p)
    if not papers:
        problems.append("No MEDLINE records with a title were found.")
    return papers, problems


def detect_format(text: str) -> str | None:
    t = text.lstrip()
    if t.startswith("@") or re.search(r"^\s*@\w+\s*\{", text, re.M):
        return "bibtex"
    if re.search(r"^PMID- ", text, re.M):
        return "medline"
    if re.search(r"^TY  - ", text, re.M):
        return "ris"
    return None


def parse_references(text: str) -> dict:
    fmt = detect_format(text)
    if fmt is None:
        return {"format": None, "papers": [], "problems": ["Not recognised as BibTeX, RIS or PubMed MEDLINE (.nbib)."]}
    papers, problems = {"bibtex": parse_bibtex, "ris": parse_ris, "medline": parse_medline}[fmt](text)
    return {"format": fmt, "papers": papers, "problems": problems}


# ------------------------------------------------------------------ export
def _ascii(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


STOP = {"a", "an", "the", "of", "in", "on", "and", "for", "to", "with", "from", "at", "by", "among", "between"}


def make_citation_key(paper: dict, taken: set[str]) -> str:
    first_author = (paper.get("authors") or "").split(",")[0].split()
    surname = _ascii(first_author[0]).lower() if first_author else "anon"
    surname = re.sub(r"[^a-z]", "", surname) or "anon"
    word = next((w for w in re.findall(r"[A-Za-z]+", _ascii(paper.get("title") or "").lower()) if w not in STOP), "paper")
    base = f"{surname}{paper.get('year') or 'nd'}{word}"
    key, n = base, 0
    while key in taken:
        n += 1
        key = base + "abcdefghijklmnopqrstuvwxyz"[(n - 1) % 26] + ("" if n <= 26 else str(n // 26))
    taken.add(key)
    return key


def _bib_escape(s: str) -> str:
    return s.replace("\\", "").replace("{", "").replace("}", "").replace("&", r"\&").replace("%", r"\%")


_INITIALS = re.compile(r"(?:[A-Z]\.?){1,3}")


def split_authors(authors: str | None) -> list[str]:
    """The library stores authors as 'Surname INITIALS, Surname INITIALS' (what imports produce).
    Also accepts semicolons, and 'Surname, Given names' pairs typed by hand."""
    if not authors:
        return []
    if ";" in authors:
        return [a.strip() for a in authors.split(";") if a.strip()]
    pieces = [p.strip() for p in authors.split(",") if p.strip()]
    names, i = [], 0
    while i < len(pieces):
        p = pieces[i]
        nxt = pieces[i + 1] if i + 1 < len(pieces) else None
        # 'Khan, Muhammad Asif' or 'Khan, M.A.': a lone surname followed by given names or bare initials
        if nxt and len(p.split()) == 1 and (re.search(r"[a-z]", nxt) and len(nxt.split()) <= 3 and
                                            not _INITIALS.fullmatch(nxt.split()[-1]) or _INITIALS.fullmatch(nxt.replace(" ", ""))):
            names.append(f"{p}, {nxt}")
            i += 2
        else:
            names.append(p)
            i += 1
    return names


def _bib_name(n: str) -> str:
    if "," in n:
        return n
    parts = n.split()
    if len(parts) >= 2 and _INITIALS.fullmatch(parts[-1]):
        return f"{' '.join(parts[:-1])}, {' '.join(parts[-1].replace('.', ''))}"
    return n


def _bib_author_list(authors: str | None) -> str:
    return " and ".join(_bib_name(n) for n in split_authors(authors))


def to_bibtex(papers: list[dict]) -> str:
    entries = []
    for p in papers:
        kind = "misc" if p.get("evidence_type") == "preprint" else "article"
        fields = [("title", p.get("title")), ("author", _bib_author_list(p.get("authors"))), ("year", p.get("year")),
                  ("journal" if kind == "article" else "howpublished", p.get("journal")), ("doi", p.get("doi")),
                  ("url", p.get("url")), ("abstract", p.get("abstract")),
                  ("keywords", ", ".join(p.get("tags") or [])),
                  ("note", f"PMID: {p['pmid']}" if p.get("pmid") else None)]
        body = ",\n".join(f"  {k} = {{{_bib_escape(str(v))}}}" for k, v in fields if v not in (None, ""))
        entries.append(f"@{kind}{{{p['citation_key']},\n{body}\n}}")
    return "\n\n".join(entries) + "\n"


def to_ris(papers: list[dict]) -> str:
    out = []
    for p in papers:
        lines = [f"TY  - {'UNPB' if p.get('evidence_type') == 'preprint' else 'JOUR'}", f"TI  - {p.get('title')}"]
        lines += [f"AU  - {_bib_name(a)}" for a in split_authors(p.get("authors"))]
        for tag, key in (("PY", "year"), ("JO", "journal"), ("DO", "doi"), ("UR", "url"), ("AB", "abstract")):
            if p.get(key):
                lines.append(f"{tag}  - {p[key]}")
        if p.get("pmid"):
            lines.append(f"AN  - PMID:{p['pmid']}")
        lines += [f"KW  - {t}" for t in p.get("tags") or []]
        lines += [f"ID  - {p['citation_key']}", "ER  - "]
        out.append("\n".join(lines))
    return "\n\n".join(out) + "\n"
