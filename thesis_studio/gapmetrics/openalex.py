"""Publication counts from OpenAlex (free, no key) for the novelty signal.

Queries match titles and abstracts only (full-text matching was about 7x broader in testing), and
accept OR, AND, NOT, quotes and parentheses. Six requests per refresh:
  core query, grouped by year -> total, last 5 years, the 5 before
  + an author in your country -> pk;  + an author in your world region -> south_asia
    (the field names are from the first version, which was for Pakistan and South Asia)
  + type review in the last 5 years -> reviews_recent
  + type preprint in the last 2 years -> preprints_recent
  method query (core + AI / GIS terms), if given -> method
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict
from typing import Callable

from .. import __version__
from ..ranking.novelty import GapMetrics

BASE = "https://api.openalex.org/"
API = BASE + "works"
SOUTH_ASIA = "PK|IN|BD|NP|LK|AF|BT|MV"

Fetch = Callable[[dict], dict]


class OpenAlexError(RuntimeError):
    pass


def http_fetch(email: str | None) -> Fetch:
    from ..config import contact_email
    email = contact_email(email)

    def fetch(params: dict, path: str = "works") -> dict:
        q = dict(params)
        if email:
            q["mailto"] = email
        url = BASE + path + "?" + urllib.parse.urlencode(q)
        req = urllib.request.Request(url, headers={"User-Agent": f"Prevalens/{__version__}"})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=25) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503) and attempt < 2:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise OpenAlexError(f"OpenAlex answered {e.code}: {e.read()[:200]!r}") from None
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt < 2:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise OpenAlexError(f"Could not reach OpenAlex: {e}") from None
        raise OpenAlexError("OpenAlex did not answer")
    return fetch


def clean_query(q: str) -> str:
    """Commas separate OpenAlex filters, so they cannot appear inside a query."""
    return " ".join(q.replace(",", " ").split())


def _count(fetch: Fetch, filters: list[str]) -> int:
    data = fetch({"filter": ",".join(filters), "per_page": 1, "select": "id"})
    return int(data["meta"]["count"])


def fetch_metrics(core: str, method: str | None, *, current_year: int, fetch: Fetch, country: str,
                  region: str) -> dict:
    core_f = f"title_and_abstract.search:{clean_query(core)}"
    grouped = fetch({"filter": core_f, "group_by": "publication_year"})
    by_year = {int(g["key"]): int(g["count"]) for g in grouped.get("group_by", []) if str(g.get("key", "")).isdigit()}
    total = int(grouped["meta"]["count"])
    recent5 = sum(v for y, v in by_year.items() if current_year - 4 <= y <= current_year)
    prior5 = sum(v for y, v in by_year.items() if current_year - 9 <= y <= current_year - 5)
    m = GapMetrics(
        total=total,
        pk=_count(fetch, [core_f, f"authorships.countries:{country}"]),
        south_asia=_count(fetch, [core_f, f"authorships.countries:{region}"]),
        recent5=recent5,
        prior5=prior5,
        reviews_recent=_count(fetch, [core_f, "type:review", f"publication_year:>{current_year - 5}"]),
        preprints_recent=_count(fetch, [core_f, "type:preprint", f"publication_year:>{current_year - 2}"]),
        method=_count(fetch, [f"title_and_abstract.search:{clean_query(method)}"]) if method else None,
    )
    return {"metrics": asdict(m), "by_year": {str(k): v for k, v in sorted(by_year.items())}}
