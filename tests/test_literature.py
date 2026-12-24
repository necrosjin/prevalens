"""Multi-source literature search: merging, failures, comparison, logging, staged papers, disputes. No network:
sources are replaced by fakes, and the HTTP layer is tested with a fake urlopen."""
from __future__ import annotations

import json
import urllib.error

import pytest

from thesis_studio import literature as lit
from thesis_studio.literature.http import Http, SourceError
from thesis_studio.literature.sources import LABELS, SEARCHERS, SourceResult
from thesis_studio.services import gaps, literature, ranking
from thesis_studio.services.audit import history
from thesis_studio.services.common import RuleViolation
from thesis_studio.services.papers import add_papers, find_papers, update_paper
from thesis_studio.services.searches import list_searches

A = {"title": "Vitamin D in night-shift workers of Exampletown", "doi": "10.1234/shift.1", "pmid": "111", "year": 2025,
     "journal": "PLoS NTD", "evidence_type": "primary"}
B = {"title": "Shift work and vitamin D status", "doi": "10.1234/shift.2", "year": 2024, "evidence_type": "preprint"}
C = {"title": "Sunlight exposure in night workers", "pmid": "333", "year": 2023, "journal": "J Appl Microbiol"}


def fake(source, total, records=(), home=None, region=None, error=None):
    def search(http, query, *, limit, years, **kw):
        if error:
            raise SourceError(LABELS[source], error)
        res = SourceResult(source, total=total, records=[dict(r) for r in records][:limit] if limit else [])
        if kw.get("home") or kw.get("home_code"):
            res.home_total = home
        if kw.get("region") or kw.get("region_codes"):
            res.region_total = region
        return res
    return search


def searchers(**over):
    base = {
        "europepmc": fake("europepmc", 51, [A, B], home=1, region=14),
        "pubmed": fake("pubmed", 43, [{**A, "doi": None, "title": "Vitamin D in night-shift workers of Exampletown."}, C],
                       home=1, region=20),
        "crossref": fake("crossref", 2_600_000, [{**B, "title": "SHIFT WORK AND VITAMIN D STATUS"}]),
        "openalex": fake("openalex", 63, [A], home=3, region=23),
    }
    return base | over


# ------------------------------------------------------------------ pure parts
def test_merge_dedups_on_doi_then_pmid_then_title():
    res = [s(None, "q", limit=10, years=(None, None)) for s in searchers().values()]
    merged = lit.merge(res)
    by_title = {r["title"]: r for r in merged}
    assert len(merged) == 3
    assert by_title[A["title"]]["found_in"] == ["Europe PMC", "PubMed", "OpenAlex"]    # DOI, then PMID
    assert by_title[B["title"]]["found_in"] == ["Europe PMC", "Crossref"]               # title only
    assert by_title[C["title"]]["found_in"] == ["PubMed"]
    assert by_title[A["title"]]["journal"] == "PLoS NTD"


def test_a_source_timing_out_does_not_fail_the_search():
    out = lit.run(None, "q", searchers=searchers(pubmed=fake("pubmed", 0, error="timed out")))
    by = {r.source: r for r in out}
    assert not by["pubmed"].ok and "PubMed: timed out" in by["pubmed"].error
    assert by["europepmc"].ok and by["openalex"].total == 63
    assert lit.compare(out)["disagreement"][0].startswith("Not every source answered")


def test_a_source_returning_zero_is_reported_not_hidden():
    out = lit.run(None, "q", searchers=searchers(openalex=fake("openalex", 0, [])))
    cmp = lit.compare(out)
    assert any("OpenAlex returned 0, under half of Europe PMC (51)" in f for f in cmp["disagreement"])
    assert next(s for s in cmp["sources"] if s["key"] == "openalex")["status"] == "ok"


def test_disagreement_flags_and_crossref_is_not_compared():
    out = lit.run(None, "q", searchers=searchers(), home={"name": "Pakistan", "code": "PK",
                                                         "region_names": ["Pakistan"], "region_codes": ["PK"]})
    cmp = lit.compare(out)
    assert not any("Crossref" in f for f in cmp["disagreement"])
    assert any("from the home country: Europe PMC 1 against OpenAlex 3" in f for f in cmp["disagreement"])
    assert "Crossref" not in cmp["overlap"]["records_compared"]
    assert cmp["headline"] == cmp["disagreement"][0]


class FakeHttp:
    def __init__(self, data):
        self.data = data

    def get_json(self, source, url, params):
        self.params = params
        return self.data


def test_openalex_gives_the_abstract_so_that_a_paper_can_be_judged_on_more_than_its_title():
    http = FakeHttp({"meta": {"count": 2}, "results": [
        {"id": "https://openalex.org/W1", "title": "Homework and reading",
         "abstract_inverted_index": {"Pupils": [0], "read": [1, 4], "more": [2], "and": [3], "better": [5]}},
        {"id": "https://openalex.org/W2", "title": "No abstract here", "abstract_inverted_index": None}]})
    a, b = SEARCHERS["openalex"](http, "homework", limit=5, years=(None, None)).records
    assert "abstract_inverted_index" in http.params["select"]
    assert a["abstract"] == "Pupils read more and read better" and b["abstract"] is None


def test_crossref_journal_names_are_plain_text():
    http = FakeHttp({"message": {"total-results": 1, "items": [
        {"DOI": "10.1234/x", "title": ["A &amp; B"], "container-title": ["Information Processing &amp; Management"]}]}})
    rec = SEARCHERS["crossref"](http, "x", limit=5, years=(None, None)).records[0]
    assert (rec["title"], rec["journal"]) == ("A & B", "Information Processing & Management")


def test_query_warnings():
    assert lit.query_warnings("calcifediol OR sunlight")
    assert lit.query_warnings('("vitamin D" OR calcifediol) AND (sunlight OR daylight)') == []
    assert any("capitals" in w for w in lit.query_warnings("calcifediol and sunlight"))
    assert any("Brackets" in w for w in lit.query_warnings("(calcifediol AND daylight"))


# ------------------------------------------------------------------ the HTTP layer
class FakeResponse:
    def __init__(self, data):
        self.data = json.dumps(data).encode()

    def read(self):
        return self.data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_http_retries_with_backoff_then_names_the_source(monkeypatch, tmp_path):
    calls, sleeps = [], []

    def urlopen(req, timeout, context):
        calls.append(req.full_url)
        raise urllib.error.URLError(TimeoutError("timed out"))
    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    h = Http(tmp_path, retries=2, backoff=0.5, sleep=sleeps.append)
    with pytest.raises(SourceError, match="Europe PMC: timed out"):
        h.get_json("Europe PMC", "https://www.ebi.ac.uk/x", {"q": 1})
    assert len(calls) == 3 and [s for s in sleeps if s >= 0.5] == [0.5, 1.0]


def test_http_caches_by_query(monkeypatch, tmp_path):
    calls = []

    def urlopen(req, timeout, context):
        calls.append(1)
        return FakeResponse({"hitCount": 5})
    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    h = Http(tmp_path, sleep=lambda s: None)
    assert h.get_json("X", "https://a.example/s", {"q": "calcifediol"}) == {"hitCount": 5}
    assert h.get_json("X", "https://a.example/s", {"q": "calcifediol"}) == {"hitCount": 5}
    assert len(calls) == 1
    h.get_json("X", "https://a.example/s", {"q": "cholera"})
    assert len(calls) == 2


def test_http_does_not_retry_a_bad_request(monkeypatch, tmp_path):
    calls = []

    def urlopen(req, timeout, context):
        calls.append(1)
        raise urllib.error.HTTPError(req.full_url, 400, "bad", {}, None)
    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    with pytest.raises(SourceError, match="HTTP 400"):
        Http(tmp_path, sleep=lambda s: None).get_json("PubMed", "https://eutils.ncbi.nlm.nih.gov/x", {})
    assert len(calls) == 1


# ------------------------------------------------------------------ the services
def test_search_literature_logs_every_source_and_stages_new_papers(db, claude, promising):
    add_papers(db, claude, [{"title": "Sunlight exposure in night workers", "pmid": "333", "year": 2023}])
    before = {r["code"] for r in list_searches(db)}
    out = literature.search_literature(db, claude, "calcifediol AND sunlight", add=True, searchers=searchers(),
                                       purpose="test")
    logged = [s for s in list_searches(db) if s["code"] not in before]
    assert len(logged) == 4 and {s["tool"] for s in logged} == {
        "Europe PMC (search_literature)", "PubMed (search_literature)", "Crossref (search_literature)",
        "OpenAlex (search_literature)"}
    assert next(s for s in logged if s["tool"].startswith("Europe PMC"))["hits"] == 51
    assert out["unique_records"] == 3 and out["only_one_source"] == 1
    statuses = sorted(a["status"] for a in out["added"])
    assert statuses == ["created", "created", "merged"] or statuses == ["created", "created", "unchanged"]
    staged = find_papers(db, staged=True)
    assert {p["title"] for p in staged} == {A["title"], B["title"]}
    assert all(p["staged"] == 1 and not p["key_findings"] for p in staged)
    assert all(p["staged"] == 0 for p in find_papers(db))                     # the library proper
    assert next(p for p in staged if p["title"] == A["title"])["source_tool"] == \
        "search_literature: Europe PMC, PubMed, OpenAlex"
    code = next(p["code"] for p in staged if p["title"] == A["title"])
    update_paper(db, claude, code, staged=False)                              # promoted once read
    assert code in {p["code"] for p in find_papers(db)}
    assert all(not r.get("abstract") for r in out["records"])
    assert {m["source"] for m in out["not_machine_queryable"]} == {"Consensus", "Elicit", "Wiley Scholar Gateway"}


def test_records_only_crossref_returned_are_shown_but_never_added(db, claude):
    only_cr = {"title": "Loosely related relevance match", "doi": "10.1234/loose.1"}
    out = literature.search_literature(db, claude, "calcifediol AND sunlight", add=True,
                                       searchers=searchers(crossref=fake("crossref", 10, [only_cr])))
    assert any(r["title"] == only_cr["title"] and r["found_in"] == ["Crossref"] for r in out["records"])
    assert out["not_added_crossref_only"] == 1
    assert not find_papers(db, doi="10.1234/loose.1", staged=None)


def test_search_literature_with_a_failed_source_still_logs_the_others(db, claude):
    out = literature.search_literature(db, claude, "calcifediol AND sunlight",
                                       searchers=searchers(crossref=fake("crossref", 0, error="answered HTTP 503")))
    assert out["missing"] == ["Crossref: answered HTTP 503"]
    failed = [s for s in list_searches(db) if s["tool"] == "Crossref (search_literature)"][0]
    assert failed["hits"] is None and "Source failed" in failed["notes"]
    assert not find_papers(db, staged=None)                                   # add=False: nothing added


def test_check_novelty_logs_disconfirmation_searches_and_keeps_the_check(db, claude, promising):
    from thesis_studio.services.topics import add_topic
    t = add_topic(db, claude, {"cell": "GI-I", "title": "Sunlight and vitamin D"})
    add_papers(db, claude, [{"title": "Earlier manual find", "doi": "10.5555/m.1", "source_tool": "Consensus"}])
    out = literature.check_novelty(db, claude, "calcifediol AND sunlight", topic=t, searchers=searchers())
    assert out["code"] == "N-001"
    rows = [s for s in list_searches(db, topic=t) if s["tool"].endswith("(check_novelty)")]
    assert len(rows) == 4 and all(r["is_disconfirmation"] for r in rows)
    assert out["home"]["country"] == "Pakistan"
    sweep = {m["source"]: m["last_manual_sweep"] for m in out["not_machine_queryable"]}
    assert sweep["Consensus"] and sweep["Elicit"] is None
    assert literature.latest_novelty_check(db, topic_id=db.execute(
        "SELECT id FROM topics WHERE code = ?", (t,)).fetchone()["id"])["code"] == "N-001"
    assert history(db, entity="novelty_check")[0]["entity_id"] == "N-001"



BLOCKED = "could not be reached (Tunnel connection failed: 403 host is not on the allow list)"


def test_check_novelty_saves_nothing_when_no_source_answers(db, claude, promising):
    from thesis_studio.services.common import StudioError
    from thesis_studio.services.topics import add_topic
    t = add_topic(db, claude, {"cell": "GI-I", "title": "Sunlight and vitamin D"})
    down = {k: fake(k, 0, error=f"{LABELS[k]}: {BLOCKED}") for k in ("europepmc", "pubmed", "crossref", "openalex")}
    with pytest.raises(StudioError, match="No source answered.*network filter.*Nothing was saved"):
        literature.check_novelty(db, claude, "calcifediol AND sunlight", topic=t, searchers=searchers(**down))
    assert db.execute("SELECT count(*) FROM novelty_checks").fetchone()[0] == 0
    assert not [s for s in list_searches(db, topic=t) if s["tool"].endswith("(check_novelty)")]


def test_a_failed_source_is_never_a_disconfirmation_search(db, claude, promising):
    from thesis_studio.services.topics import add_topic
    t = add_topic(db, claude, {"cell": "GI-I", "title": "Sunlight and vitamin D"})
    literature.check_novelty(db, claude, "calcifediol AND sunlight", topic=t,
                             searchers=searchers(pubmed=fake("pubmed", 0, error=f"PubMed: {BLOCKED}")))
    rows = {s["tool"]: s for s in list_searches(db, topic=t)}
    assert not rows["PubMed (check_novelty)"]["is_disconfirmation"]
    assert rows["Europe PMC (check_novelty)"]["is_disconfirmation"]
    tid = db.execute("SELECT id FROM topics WHERE code = ?", (t,)).fetchone()["id"]
    # Older databases stored failed sources as disconfirmation searches: the ranking ignores those too.
    db.execute("UPDATE searches SET is_disconfirmation = 0 WHERE topic_id = ?", (tid,))
    db.execute("UPDATE searches SET is_disconfirmation = 1 WHERE topic_id = ? AND tool = 'PubMed (check_novelty)'", (tid,))
    topic_row = dict(db.execute("SELECT * FROM topics WHERE id = ?", (tid,)).fetchone())
    assert ranking.topic_input(db, topic_row, set()).disconfirmation_searches == 0

def test_disputed_signal_is_shown_and_not_used_by_the_ranking(db, me, claude, promising):
    from thesis_studio.services.topics import add_topic
    t = add_topic(db, claude, {"cell": "GI-I", "title": "Sunlight and vitamin D"})

    def fetch(params, path="works"):
        if "group_by" in params:
            return {"meta": {"count": 960}, "group_by": [{"key": "2024", "count": 100}]}
        return {"meta": {"count": 30}}
    gaps.refresh(db, claude, topic=t, core="calcifediol OR sunlight", fetch=fetch, current_year=2026)
    m = gaps.latest(db, topic_id=db.execute("SELECT id FROM topics WHERE code = ?", (t,)).fetchone()["id"])
    assert m["query_core"] == "calcifediol OR sunlight" and m["query_warnings"] and not m["disputed"]
    with pytest.raises(RuleViolation):
        gaps.dispute(db, claude, topic=t, reason="")
    d = gaps.dispute(db, claude, topic=t, reason="Europe PMC finds 3 Pakistani studies the query missed")
    assert d["disputed"] and d["dispute_reason"].startswith("Europe PMC") and d["novelty_signal"] == m["novelty_signal"]
    ti = ranking.topic_input(db, dict(db.execute("SELECT * FROM topics WHERE code = ?", (t,)).fetchone()), set())
    assert ti.novelty_signal is None
    cleared = gaps.dispute(db, me, topic=t, disputed=False)
    assert not cleared["disputed"] and cleared["dispute_reason"] is None
