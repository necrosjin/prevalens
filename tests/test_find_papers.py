"""The "Find papers" button of a topic: the query it makes, the order of the results, and adding the ticked ones."""
import pytest

from test_api import client  # noqa: F401  (fixture)
from test_literature import A, B, C, fake, searchers

from thesis_studio import literature as lit


@pytest.fixture
def topic(client, monkeypatch):  # noqa: F811
    monkeypatch.setattr(lit, "SEARCHERS", searchers())
    client.patch("/api/cells/GI-I", json={"status": "promising", "reason": "setup"})
    r = client.post("/api/topics", json={"title": "Does shift work lower vitamin D? A study of the night workers",
                                         "cell": "GI-I"})
    assert r.status_code == 200, r.get_json()
    return r.get_json()["code"]


def test_the_query_is_made_from_the_title_and_the_best_match_comes_first(client, topic):  # noqa: F811
    out = client.post(f"/api/topics/{topic}/find-papers", json={}).get_json()
    assert out["query"] == "shift OR work OR lower OR vitamin OR night OR workers"
    assert [r["title"] for r in out["records"]] == [A["title"], B["title"], C["title"]]
    assert client.get(f"/api/topics/{topic}").get_json()["searches"], "the search is in the log"


def test_only_the_chosen_sources_are_searched(client, topic):  # noqa: F811
    out = client.post(f"/api/topics/{topic}/find-papers", json={"query": "sunlight", "sources": ["pubmed"]}).get_json()
    assert out["query"] == "sunlight" and [s["key"] for s in out["sources"]] == ["pubmed"]
    assert client.post(f"/api/topics/{topic}/find-papers", json={"sources": ["nowhere"]}).status_code == 422


def test_a_source_that_fails_is_named_and_the_rest_still_show(client, topic, monkeypatch):  # noqa: F811
    monkeypatch.setattr(lit, "SEARCHERS", searchers(pubmed=fake("pubmed", 0, error="timed out")))
    out = client.post(f"/api/topics/{topic}/find-papers", json={}).get_json()
    assert out["missing"] == ["PubMed: timed out"] and out["records"]


def test_ticked_papers_are_added_once_and_linked(client, topic):  # noqa: F811
    found = client.post(f"/api/topics/{topic}/find-papers", json={}).get_json()["records"][:2]
    for _ in range(2):
        out = client.post(f"/api/topics/{topic}/found-papers", json={"records": found}).get_json()
        assert len(out["linked"]) == 2 and out["problems"] == []
    linked = client.get(f"/api/topics/{topic}").get_json()["evidence"]
    assert sorted(p["title"] for p in linked) == sorted([A["title"], B["title"]])
    assert {p["role"] for p in linked} == {"context"}
    again = client.post(f"/api/topics/{topic}/find-papers", json={}).get_json()["records"]
    assert [bool(r["in_library"]) for r in again] == [True, True, False]


def test_a_doi_fills_the_add_form_with_details_abstract_and_free_copy(client, monkeypatch):  # noqa: F811
    from thesis_studio.services import literature as service

    class OpenAlex:
        found = [{"id": "https://openalex.org/W1", "doi": "https://doi.org/10.1000/abc", "title": "Night work and vitamin D",
                  "publication_year": 2021, "authorships": [{"author": {"display_name": "Amna Khan"}}], "type": "article", "ids": {},
                  "primary_location": {"source": {"display_name": "Journal of Tests"}}, "abstract_inverted_index": {"Short": [0], "text.": [1]},
                  "open_access": {"oa_url": "https://example.org/free.pdf"}}]

        def get_json(self, source, url, params, **kw):
            assert params["filter"] == "doi:10.1000/abc", "the DOI is cleaned before it is sent"
            return {"results": self.found}

    monkeypatch.setattr(service, "_http", lambda http=None: OpenAlex())
    r = client.post("/api/papers/lookup", json={"doi": " https://doi.org/10.1000/ABC "}).get_json()
    assert (r["title"], r["year"], r["journal"], r["abstract"], r["url"], r["free"]) == (
        "Night work and vitamin D", 2021, "Journal of Tests", "Short text.", "https://example.org/free.pdf", True)
    assert client.post("/api/papers/lookup", json={"doi": "not a doi"}).status_code == 422
    OpenAlex.found = []
    assert client.post("/api/papers/lookup", json={"doi": "10.1000/abc"}).status_code == 404


def test_nothing_is_added_for_a_wrong_topic_or_an_empty_choice(client, topic):  # noqa: F811
    before = len(client.get("/api/papers").get_json())
    assert client.post("/api/topics/T-999/found-papers", json={"records": [A]}).status_code == 404
    assert client.post(f"/api/topics/{topic}/found-papers", json={"records": []}).status_code == 422
    assert client.post(f"/api/topics/{topic}/found-papers", json={"records": "x"}).status_code == 422
    assert len(client.get("/api/papers").get_json()) == before
