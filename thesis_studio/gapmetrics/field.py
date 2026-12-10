"""Who is working on a topic: countries, institutions and researchers in your country, researchers abroad,
and the latest papers from your country, from OpenAlex (titles and abstracts matching the topic's query, in a
window of years). "Home" below is the country in your profile.

Why each part matters for choosing a topic:
  home groups        possible collaborators, labs and samples, or competition (someone may be doing it now);
  researchers abroad people to read, and possible PhD supervisors later;
  recent home papers the scoop check: has your exact study just been published?

Two OpenAlex details are handled here:
  grouping works with an author in your country by institution or author also lists their foreign
  co-authors, so institutions are kept only if they are in your country, and authors only if their last
  known institution is;
  an author's count is the number of matching works in the window, not their whole output.
"""
from __future__ import annotations

from typing import Callable

from .openalex import clean_query

Fetch = Callable[..., dict]
TOP = 15
POOL = 50          # groups fetched before filtering by country


def _short(openalex_id: str | None) -> str:
    return (openalex_id or "").rstrip("/").rsplit("/", 1)[-1]


def _groups(fetch: Fetch, filters: str, by: str) -> tuple[int, list[dict]]:
    data = fetch({"filter": filters, "group_by": by})
    return int(data["meta"]["count"]), [g for g in data.get("group_by", []) if g.get("key") not in (None, "", "unknown")]


def _details(fetch: Fetch, path: str, ids: list[str], select: str) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        if not chunk:
            continue
        data = fetch({"filter": "openalex:" + "|".join(chunk), "select": select, "per_page": 50}, path)
        for r in data.get("results", []):
            out[_short(r["id"])] = r
    return out


def _author(a: dict, count: int, prefer: str | None = None) -> dict:
    """``prefer``: show the affiliation in this country when the author has several."""
    insts = [i for i in (a.get("last_known_institutions") or []) if i] or [{}]
    inst = next((i for i in insts if prefer and i.get("country_code") == prefer), insts[0])
    return {"id": _short(a["id"]), "name": a.get("display_name"), "orcid": a.get("orcid"),
            "institution": inst.get("display_name"), "country": inst.get("country_code"),
            "works_in_query": count, "works_total": a.get("works_count"),
            "h_index": (a.get("summary_stats") or {}).get("h_index"),
            "other_affiliations": [i.get("display_name") for i in insts if i is not inst and i.get("display_name")],
            "url": f"https://openalex.org/{_short(a['id'])}"}


def _home_country(a: dict) -> set[str]:
    return {i.get("country_code") for i in (a.get("last_known_institutions") or []) if i}


AUTHOR_SELECT = "id,display_name,orcid,works_count,last_known_institutions,summary_stats"


def scan(query: str, *, from_year: int, to_year: int, fetch: Fetch, country: str) -> dict:
    core = f"title_and_abstract.search:{clean_query(query)},publication_year:{from_year}-{to_year}"
    home = f"{core},authorships.institutions.country_code:{country}"

    total, countries = _groups(fetch, core, "authorships.countries")
    home_total, inst_groups = _groups(fetch, home, "authorships.institutions.lineage")
    _, home_author_groups = _groups(fetch, home, "authorships.author.id")
    _, world_author_groups = _groups(fetch, core, "authorships.author.id")

    inst_ids = [_short(g["key"]) for g in inst_groups[:POOL]]
    insts = _details(fetch, "institutions", inst_ids, "id,display_name,country_code,type")
    institutions = [{"id": i, "name": insts[i]["display_name"], "type": insts[i].get("type"),
                     "works": int(g["count"]), "url": f"https://openalex.org/{i}"}
                    for g in inst_groups[:POOL] for i in [_short(g["key"])]
                    if i in insts and insts[i].get("country_code") == country][:TOP]

    pool = [_short(g["key"]) for g in home_author_groups[:POOL] + world_author_groups[:POOL]]
    authors = _details(fetch, "authors", list(dict.fromkeys(pool)), AUTHOR_SELECT)
    home_authors = [_author(authors[i], int(g["count"]), country) for g in home_author_groups[:POOL]
                    for i in [_short(g["key"])] if i in authors and country in _home_country(authors[i])][:TOP]
    abroad = [_author(authors[i], int(g["count"])) for g in world_author_groups[:POOL]
              for i in [_short(g["key"])] if i in authors and _home_country(authors[i])
              and country not in _home_country(authors[i])][:TOP]

    recent = fetch({"filter": home, "sort": "publication_date:desc", "per_page": 8,
                    "select": "id,doi,display_name,publication_year,publication_date"})
    return {
        "query": query, "from_year": from_year, "to_year": to_year, "country": country,
        "total": total, "home_total": home_total,
        "countries": [{"code": _short(g["key"]), "name": g.get("key_display_name"), "works": int(g["count"])}
                      for g in countries[:TOP]],
        "institutions": institutions, "home_authors": home_authors, "abroad_authors": abroad,
        "recent_home": [{"title": w.get("display_name"), "year": w.get("publication_year"),
                         "date": w.get("publication_date"), "doi": w.get("doi"), "url": w.get("id")}
                        for w in recent.get("results", [])],
        "notes": [
            "Counts are works whose title or abstract matches the query in these years, not everything a person "
            "or institution has published.",
            "Researchers are ranked by matching works. OpenAlex affiliations are sometimes wrong or out of date: "
            "open the profile before you rely on a name.",
            "Researchers abroad are people to read and, later, possible PhD supervisors; this list is not an endorsement.",
        ],
    }
