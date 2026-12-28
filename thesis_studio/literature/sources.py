"""The literature sources the app can query itself: Europe PMC, PubMed, Crossref and OpenAlex.

Each source answers one query in its own way, and says how (``scope``), so counts are never compared
blindly:

  Europe PMC  title and abstract (TITLE_ABS), boolean syntax as written; preprints included; affiliation
              filter (AFF) for country counts, where an affiliation is recorded.
  PubMed      PubMed's own search (all fields, with MeSH term mapping), boolean syntax as written;
              [Affiliation] filter for country counts.
  Crossref    free-text relevance match on bibliographic fields (operators are ignored). Its total counts
              everything that matches any word, so it is NOT comparable and is never used for novelty;
              it is there to find and complete records (DOI, year, journal).
  OpenAlex    title and abstract search, boolean syntax as written; preprints included; author-country
              filter for country counts. Also the source of the gap metrics.

Not queried, on purpose:
  medRxiv / bioRxiv  their API has no keyword search (only server, category and date range), so an empty
                     result would mean nothing; Europe PMC and OpenAlex carry the preprint signal instead.
  Consensus, Elicit, Wiley Scholar Gateway  reached only through the student's chat account; no public API.
                     They stay manual: searched in the chat and added with add_papers.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

from ..config import APP_TOKEN
from .http import Http, SourceError

LABELS = {"europepmc": "Europe PMC", "pubmed": "PubMed", "crossref": "Crossref", "openalex": "OpenAlex"}
ORDER = ("europepmc", "pubmed", "crossref", "openalex")
COMPARABLE = {"europepmc": True, "pubmed": True, "crossref": False, "openalex": True}
SCOPE = {
    "europepmc": "title and abstract; preprints included",
    "pubmed": "PubMed search with MeSH mapping (all fields)",
    "crossref": "free-text relevance match; total not comparable",
    "openalex": "title and abstract; preprints included",
}
NOT_QUERIED = {
    "medRxiv / bioRxiv": "no keyword search in their API (category and date browsing only); Europe PMC and "
                         "OpenAlex index their preprints",
    "Consensus": "chat connector only, no public API",
    "Elicit": "chat connector only, no public API",
    "Wiley Scholar Gateway": "chat connector only, no public API",
}
MANUAL_SOURCES = ("Consensus", "Elicit", "Wiley")


@dataclass
class SourceResult:
    source: str
    total: int | None = None
    records: list[dict] = field(default_factory=list)
    home_total: int | None = None
    region_total: int | None = None
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None

    def summary(self) -> dict:
        return {"source": LABELS[self.source], "key": self.source, "status": "ok" if self.ok else "failed",
                "total": self.total, "home_total": self.home_total, "region_total": self.region_total,
                "records_returned": len(self.records), "scope": SCOPE[self.source],
                "comparable": COMPARABLE[self.source], "error": self.error}


# ------------------------------------------------------------------ helpers
def _doi(value: str | None) -> str | None:
    if not value:
        return None
    v = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", str(value).strip(), flags=re.I).lower()
    return v if re.match(r"^10\.\d{4,9}/\S+$", v) else None


def _plain(value: str | None) -> str:
    """No HTML tags (Europe PMC and OpenAlex keep <i> for species names), single spaces."""
    import html
    t = re.sub(r"</?[a-zA-Z][^<>]*>", " ", html.unescape(value or ""))
    return " ".join(t.split())


def plain_abstract(value: str | None) -> str | None:
    """An abstract without tags; a section heading (<h4>Methods</h4>) stays readable as "Methods: "."""
    text = " ".join((value or "").split())        # single spaces first: long runs of them made the pattern below hang
    return _plain(re.sub(r" ?:? ?</(?:h\d|jats:title)>", ": ", text)) or None


def _title(value: str | None) -> str:
    return _plain(value).rstrip(".")


def _abstract(index: dict | None) -> str | None:
    """OpenAlex gives an abstract as {word: [positions]}."""
    return " ".join(w for _, w in sorted((i, w) for w, at in (index or {}).items() for i in at)) or None


def _authors(names: list[str], limit: int = 6) -> str | None:
    names = [n for n in names if n]
    if not names:
        return None
    return ", ".join(names[:limit]) + (" et al." if len(names) > limit else "")


def _free_text(query: str) -> str:
    """Crossref ignores operators; give it the words."""
    q = re.sub(r"\b(AND|OR|NOT)\b", " ", query)
    return " ".join(re.sub(r"[()\"]", " ", q).split())


def _or_names(names: list[str]) -> str:
    return " OR ".join(f'"{n}"' for n in names)


# ------------------------------------------------------------------ Europe PMC
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"


def _epmc_query(query: str, years) -> str:
    q = f"TITLE_ABS:({query})"
    if years[0] or years[1]:
        q += f" AND PUB_YEAR:[{years[0] or 1900} TO {years[1] or 2100}]"
    return q


def europepmc(http: Http, query: str, *, limit: int, years, home: list[str] | None = None,
              region: list[str] | None = None) -> SourceResult:
    base = _epmc_query(query, years)
    data = http.get_json("Europe PMC", EPMC, {"query": base, "format": "json", "resultType": "core",
                                              "pageSize": max(1, min(limit, 100))} if limit else
                         {"query": base, "format": "json", "resultType": "lite", "pageSize": 1})
    res = SourceResult("europepmc", total=int(data.get("hitCount") or 0))
    for r in (data.get("resultList") or {}).get("result", []) if limit else []:
        pubtypes = " ".join(((r.get("pubTypeList") or {}).get("pubType") or [])).lower()
        res.records.append({
            "title": _title(r.get("title")), "doi": _doi(r.get("doi")), "pmid": r.get("pmid"),
            "pmcid": r.get("pmcid"), "authors": r.get("authorString"), "year": int(r["pubYear"]) if str(r.get("pubYear", "")).isdigit() else None,
            "journal": ((r.get("journalInfo") or {}).get("journal") or {}).get("title"),
            "abstract": plain_abstract(r.get("abstractText")),
            "evidence_type": "preprint" if r.get("source") == "PPR" else ("review" if "review" in pubtypes else "primary"),
            "url": f"https://europepmc.org/article/{r.get('source')}/{r.get('id')}" if r.get("id") else None,
        })
    for attr, names in (("home_total", home), ("region_total", region)):
        if names:
            d = http.get_json("Europe PMC", EPMC, {"query": f"{base} AND AFF:({_or_names(names)})", "format": "json",
                                                   "resultType": "lite", "pageSize": 1})
            setattr(res, attr, int(d.get("hitCount") or 0))
    return res


# ------------------------------------------------------------------ PubMed
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"


def _ncbi_params(**p) -> dict:
    p["tool"] = APP_TOKEN
    if os.environ.get("THESIS_STUDIO_NCBI_EMAIL"):
        p["email"] = os.environ["THESIS_STUDIO_NCBI_EMAIL"]
    if os.environ.get("NCBI_API_KEY"):
        p["api_key"] = os.environ["NCBI_API_KEY"]
    return p


def _pubmed_term(query: str, years) -> str:
    term = f"({query})"
    if years[0] or years[1]:
        term += f' AND ("{years[0] or 1900}"[dp] : "{years[1] or 3000}"[dp])'
    return term


def pubmed(http: Http, query: str, *, limit: int, years, home: list[str] | None = None,
           region: list[str] | None = None) -> SourceResult:
    term = _pubmed_term(query, years)
    s = http.get_json("PubMed", EUTILS + "esearch.fcgi",
                      _ncbi_params(db="pubmed", term=term, retmode="json", sort="relevance",
                                   retmax=max(0, min(limit, 100))))
    er = s.get("esearchresult") or {}
    if "ERROR" in er:
        raise SourceError("PubMed", str(er["ERROR"]))
    res = SourceResult("pubmed", total=int(er.get("count") or 0))
    ids = er.get("idlist") or []
    if limit and ids:
        summ = http.get_json("PubMed", EUTILS + "esummary.fcgi",
                             _ncbi_params(db="pubmed", id=",".join(ids), retmode="json"))
        result = summ.get("result") or {}
        for uid in result.get("uids", []):
            r = result.get(uid) or {}
            arts = {a.get("idtype"): a.get("value") for a in r.get("articleids", [])}
            year = re.match(r"(\d{4})", r.get("pubdate") or r.get("sortpubdate") or "")
            pubtypes = " ".join(r.get("pubtype") or []).lower()
            res.records.append({
                "title": _title(r.get("title")), "doi": _doi(arts.get("doi")), "pmid": uid,
                "pmcid": arts.get("pmc"), "authors": _authors([a.get("name") for a in r.get("authors", [])]),
                "year": int(year.group(1)) if year else None, "journal": r.get("fulljournalname") or r.get("source"),
                "evidence_type": "systematic_review" if "systematic review" in pubtypes else
                ("review" if "review" in pubtypes else "primary"),
                "url": f"https://pubmed.ncbi.nlm.nih.gov/{uid}/",
            })
    for attr, names in (("home_total", home), ("region_total", region)):
        if names:
            aff = " OR ".join(f"{n}[Affiliation]" for n in names)
            d = http.get_json("PubMed", EUTILS + "esearch.fcgi",
                              _ncbi_params(db="pubmed", term=f"{term} AND ({aff})", retmode="json", retmax=0))
            setattr(res, attr, int((d.get("esearchresult") or {}).get("count") or 0))
    return res


# ------------------------------------------------------------------ Crossref
CROSSREF = "https://api.crossref.org/works"


def crossref(http: Http, query: str, *, limit: int, years, home=None, region=None, email: str | None = None,
             **_) -> SourceResult:
    params = {"query.bibliographic": _free_text(query), "rows": max(0, min(limit, 100)),
              "select": "DOI,title,issued,container-title,author,type,URL"}
    filters = []
    if years[0]:
        filters.append(f"from-pub-date:{years[0]}")
    if years[1]:
        filters.append(f"until-pub-date:{years[1]}")
    if filters:
        params["filter"] = ",".join(filters)
    mailto = os.environ.get("THESIS_STUDIO_CROSSREF_EMAIL") or email
    if mailto:
        params["mailto"] = mailto
    msg = http.get_json("Crossref", CROSSREF, params).get("message") or {}
    res = SourceResult("crossref", total=int(msg.get("total-results") or 0))
    for r in msg.get("items", []) if limit else []:
        parts = ((r.get("issued") or {}).get("date-parts") or [[None]])[0]
        res.records.append({
            "title": _title((r.get("title") or [""])[0]), "doi": _doi(r.get("DOI")),
            "authors": _authors([" ".join(x for x in (a.get("given"), a.get("family")) if x) for a in r.get("author", [])]),
            "year": parts[0] if parts and isinstance(parts[0], int) else None,
            "journal": _title((r.get("container-title") or [""])[0]) or None,
            "evidence_type": "preprint" if r.get("type") == "posted-content" else "primary", "url": r.get("URL"),
        })
    return res


# ------------------------------------------------------------------ OpenAlex
OPENALEX = "https://api.openalex.org/works"


def _openalex_record(r: dict) -> dict:
    ids = r.get("ids") or {}
    pmid = (ids.get("pmid") or "").rsplit("/", 1)[-1] or None
    src = ((r.get("primary_location") or {}).get("source") or {})
    return {
        "title": _title(r.get("title")), "doi": _doi(r.get("doi")), "pmid": pmid if pmid and pmid.isdigit() else None,
        "openalex_id": (r.get("id") or "").rsplit("/", 1)[-1] or None,
        "authors": _authors([(a.get("author") or {}).get("display_name") for a in r.get("authorships", [])]),
        "year": r.get("publication_year"), "journal": src.get("display_name"),
        "abstract": _abstract(r.get("abstract_inverted_index")),
        "evidence_type": "preprint" if r.get("type") == "preprint" else ("review" if r.get("type") == "review" else "primary"),
        "url": r.get("doi") or r.get("id"),
    }


def by_doi(http: Http, doi: str, email: str | None = None) -> dict | None:
    """One paper from OpenAlex by its DOI: its details, its abstract, and a link to a free copy when one exists."""
    params = {"filter": f"doi:{doi}", "per_page": 1,
              "select": "id,doi,title,publication_year,authorships,primary_location,type,ids,abstract_inverted_index,open_access"}
    if email:
        params["mailto"] = email
    results = http.get_json("OpenAlex", OPENALEX, params).get("results") or []
    if not results:
        return None
    free = (results[0].get("open_access") or {}).get("oa_url")
    return {**_openalex_record(results[0]), **({"url": free} if free else {}), "free": bool(free)}


def openalex(http: Http, query: str, *, limit: int, years, home_code: str | None = None,
             region_codes: list[str] | None = None, email: str | None = None, **_) -> SourceResult:
    from ..gapmetrics.openalex import clean_query
    base = [f"title_and_abstract.search:{clean_query(query)}"]
    if years[0] or years[1]:
        base.append(f"publication_year:{years[0] or 1900}-{years[1] or 2100}")
    params = {"filter": ",".join(base), "per_page": max(1, min(limit, 100)) if limit else 1,
              "select": "id,doi,title,publication_year,authorships,primary_location,type,ids,abstract_inverted_index"}
    if email:
        params["mailto"] = email
    data = http.get_json("OpenAlex", OPENALEX, params)
    res = SourceResult("openalex", total=int((data.get("meta") or {}).get("count") or 0))
    for r in data.get("results", []) if limit else []:
        res.records.append(_openalex_record(r))
    for attr, codes in (("home_total", [home_code] if home_code else None), ("region_total", region_codes)):
        if codes:
            p = {"filter": ",".join(base + [f"authorships.countries:{'|'.join(codes)}"]), "per_page": 1, "select": "id"}
            if email:
                p["mailto"] = email
            setattr(res, attr, int((http.get_json("OpenAlex", OPENALEX, p).get("meta") or {}).get("count") or 0))
    return res


SEARCHERS = {"europepmc": europepmc, "pubmed": pubmed, "crossref": crossref, "openalex": openalex}


# ------------------------------------------------------------------ abstracts of papers already in the library
def _quoted(title: str) -> str:
    return '"' + " ".join(re.sub(r"[^\w\s'-]", " ", title).split()) + '"'


def epmc_abstracts(http: Http, papers: list[dict], email: str | None = None) -> list[dict]:
    """Europe PMC, up to 20 papers per request, by DOI, PMID or title."""
    out = []
    for i in range(0, len(papers), 20):
        terms = [f'DOI:"{p["doi"]}"' if p["doi"] else f'(EXT_ID:{p["pmid"]} AND SRC:MED)' if p["pmid"]
                 else f'TITLE:{_quoted(p["title"])}' for p in papers[i:i + 20]]
        data = http.get_json("Europe PMC", EPMC, {"query": " OR ".join(terms), "format": "json", "resultType": "core",
                                                  "pageSize": 100})
        out += [{"title": _title(r.get("title")), "doi": _doi(r.get("doi")), "pmid": r.get("pmid"),
                 "year": int(r["pubYear"]) if str(r.get("pubYear", "")).isdigit() else None,
                 "abstract": plain_abstract(r.get("abstractText"))}
                for r in (data.get("resultList") or {}).get("result", [])]
    return out


def openalex_abstracts(http: Http, papers: list[dict], email: str | None = None) -> list[dict]:
    """OpenAlex: papers with a DOI or a PMID together, the others one by one by title."""
    dois, pmids = [p["doi"] for p in papers if p["doi"]], [p["pmid"] for p in papers if p["pmid"] and not p["doi"]]
    filters = [f"doi:{'|'.join(dois[i:i + 40])}" for i in range(0, len(dois), 40)]
    filters += [f"pmid:{'|'.join(pmids[i:i + 40])}" for i in range(0, len(pmids), 40)]
    filters += [f"title.search:{_quoted(p['title'])}" for p in papers if not p["doi"] and not p["pmid"]]
    out = []
    for f in filters:
        params = {"filter": f, "per_page": 50, "select": "doi,title,publication_year,ids,abstract_inverted_index"}
        if email:
            params["mailto"] = email
        out += [{"title": _title(r.get("title")), "doi": _doi(r.get("doi")), "year": r.get("publication_year"),
                 "pmid": ((r.get("ids") or {}).get("pmid") or "").rsplit("/", 1)[-1] or None,
                 "abstract": _abstract(r.get("abstract_inverted_index"))}
                for r in http.get_json("OpenAlex", OPENALEX, params).get("results", [])]
    return out


ABSTRACT_FINDERS = {"europepmc": epmc_abstracts, "openalex": openalex_abstracts}
