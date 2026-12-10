"""Who is working on it: the OpenAlex field scan, with a fake OpenAlex."""
import pytest

from thesis_studio.gapmetrics.field import scan
from thesis_studio.services import field
from thesis_studio.services.audit import history
from thesis_studio.services.common import RuleViolation
from thesis_studio.services.topics import add_topic, update_topic

A = "https://openalex.org/"


class FakeOpenAlex:
    """Answers like OpenAlex, including foreign co-authors in the Pakistan groups."""

    def __init__(self):
        self.calls = []

    def __call__(self, params, path="works"):
        self.calls.append((path, params))
        f = params.get("filter", "")
        if path == "institutions":
            return {"results": [{"id": A + "I1", "display_name": "University of Veterinary and Animal Sciences",
                                 "country_code": "PK", "type": "education"},
                                {"id": A + "I2", "display_name": "Friedrich-Loeffler-Institut", "country_code": "DE",
                                 "type": "government"}]}
        if path == "authors":
            return {"results": [
                {"id": A + "A1", "display_name": "Researcher One", "works_count": 120, "orcid": None,
                 "last_known_institutions": [{"display_name": "Khazar University", "country_code": "AZ"},
                                             {"display_name": "Example University", "country_code": "PK"}],
                 "summary_stats": {"h_index": 18}},
                {"id": A + "A2", "display_name": "Researcher Germany", "works_count": 300,
                 "last_known_institutions": [{"display_name": "Friedrich-Loeffler-Institut", "country_code": "DE"}],
                 "summary_stats": {"h_index": 40}},
                {"id": A + "A3", "display_name": "No affiliation", "works_count": 3, "last_known_institutions": []}]}
        assert "title_and_abstract.search:brucellosis cattle" in f and "publication_year:2022-2026" in f
        if params.get("group_by") == "authorships.countries":
            return {"meta": {"count": 1051}, "group_by": [{"key": A + "countries/IN", "key_display_name": "India", "count": 89},
                                                         {"key": A + "countries/PK", "key_display_name": "Pakistan", "count": 38}]}
        if params.get("group_by") == "authorships.institutions.lineage":
            return {"meta": {"count": 38}, "group_by": [{"key": A + "I1", "count": 11}, {"key": A + "I2", "count": 5}]}
        if params.get("group_by") == "authorships.author.id":
            if "country_code:PK" in f:
                return {"meta": {"count": 38}, "group_by": [{"key": A + "A1", "count": 3}, {"key": A + "A2", "count": 2}]}
            return {"meta": {"count": 1051}, "group_by": [{"key": A + "A2", "count": 19}, {"key": A + "A1", "count": 3},
                                                         {"key": A + "A3", "count": 2}]}
        if params.get("sort"):
            return {"results": [{"id": A + "W1", "display_name": "Seroprevalence of brucellosis in Okara",
                                 "publication_year": 2026, "publication_date": "2026-03-01", "doi": "https://doi.org/10.1/x"}]}
        raise AssertionError(params)


def test_scan_keeps_pakistan_and_separates_abroad():
    fake = FakeOpenAlex()
    r = scan("brucellosis, cattle", from_year=2022, to_year=2026, fetch=fake, country="PK")
    assert r["total"] == 1051 and r["home_total"] == 38
    assert [i["name"] for i in r["institutions"]] == ["University of Veterinary and Animal Sciences"]
    assert [a["name"] for a in r["home_authors"]] == ["Researcher One"]
    assert r["home_authors"][0]["institution"] == "Example University" and r["home_authors"][0]["other_affiliations"] == ["Khazar University"]
    assert [a["name"] for a in r["abroad_authors"]] == ["Researcher Germany"]       # no-affiliation author left out
    assert r["abroad_authors"][0]["h_index"] == 40 and r["abroad_authors"][0]["works_in_query"] == 19
    assert r["countries"][1] == {"code": "PK", "name": "Pakistan", "works": 38}
    assert r["recent_home"][0]["year"] == 2026
    assert len(fake.calls) == 7


def test_scan_is_stored_and_logged(promising, claude):
    code = add_topic(promising, claude, {"cell": "GI-I", "title": "Brucellosis in dairy cattle"})
    with pytest.raises(RuleViolation, match="no OpenAlex query"):
        field.run_scan(promising, claude, code, fetch=FakeOpenAlex(), current_year=2026)
    update_topic(promising, claude, code, {"openalex_queries": {"core": "brucellosis cattle"}})
    assert field.latest_scan(promising, code) is None
    out = field.run_scan(promising, claude, code, fetch=FakeOpenAlex(), current_year=2026)
    assert out["from_year"] == 2022 and out["fetched_by"] == "claude" and out["institutions"]
    assert field.latest_scan(promising, code)["total"] == 1051
    h = history(promising, entity="field_scan")[0]
    assert h["source"] == "OpenAlex" and h["after"]["home_country_works"] == 38
    with pytest.raises(RuleViolation, match="between 1 and 30"):
        field.run_scan(promising, claude, code, years=0, fetch=FakeOpenAlex())
