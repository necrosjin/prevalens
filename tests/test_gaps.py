"""OpenAlex gap metrics with a fake OpenAlex (tests never touch the internet)."""
import pytest

from thesis_studio.gapmetrics.openalex import clean_query, fetch_metrics
from thesis_studio.services import gaps
from thesis_studio.services.audit import history
from thesis_studio.services.common import RuleViolation
from thesis_studio.services.topics import add_topic, get_topic_row


class FakeOpenAlex:
    """Answers like OpenAlex: counts depend on which filters are present."""

    def __init__(self):
        self.calls = []

    def __call__(self, params):
        self.calls.append(params)
        f = params["filter"]
        if "group_by" in params:
            years = {2015: 10, 2018: 20, 2020: 30, 2022: 40, 2024: 50, 2026: 60}
            return {"meta": {"count": 210}, "group_by": [{"key": str(y), "count": c} for y, c in years.items()]
                    + [{"key": "unknown", "count": 3}]}
        if "authorships.countries:PK|" in f:
            return {"meta": {"count": 25}}
        if "authorships.countries:PK" in f:
            return {"meta": {"count": 4}}
        if "type:review" in f:
            return {"meta": {"count": 2}}
        if "type:preprint" in f:
            return {"meta": {"count": 1}}
        return {"meta": {"count": 12}}          # method query


def test_fetch_metrics_counts_and_windows():
    fake = FakeOpenAlex()
    got = fetch_metrics("salmonella, poultry markets", "salmonella AND (GIS OR spatial)", current_year=2026, fetch=fake,
                        country="PK", region="PK|IN|BD|NP|LK|AF|BT|MV")
    m = got["metrics"]
    # last 5 years 2022-2026: 40 + 50 + 60; the 5 before 2017-2021: 20 + 30
    assert m == {"total": 210, "pk": 4, "south_asia": 25, "recent5": 150, "prior5": 50, "reviews_recent": 2,
                 "preprints_recent": 1, "method": 12}
    assert len(fake.calls) == 6
    assert all("," not in c["filter"].split("title_and_abstract.search:")[1].split(",authorships")[0].split(",type")[0]
               for c in fake.calls)
    reviews, preprints = fake.calls[3]["filter"], fake.calls[4]["filter"]
    assert "type:review" in reviews and "publication_year:>2021" in reviews
    assert "type:preprint" in preprints and "publication_year:>2024" in preprints


def test_clean_query():
    assert clean_query("salmonella,  poultry , markets") == "salmonella poultry markets"


def test_refresh_for_a_topic_stores_queries_and_logs(promising, claude):
    code = add_topic(promising, claude, {"cell": "GI-I", "title": "Salmonella spatial risk in poultry markets"})
    with pytest.raises(RuleViolation, match="no OpenAlex query"):
        gaps.refresh(promising, claude, topic=code, fetch=FakeOpenAlex())
    r = gaps.refresh(promising, claude, topic=code, core="salmonella poultry market", method="salmonella GIS",
                     fetch=FakeOpenAlex(), current_year=2026)
    assert r["counts"]["pk"] == 4 and r["novelty_signal"] is not None and 0 <= r["saturation"] <= 1
    t = get_topic_row(promising, code)
    assert '"core": "salmonella poultry market"' in t["openalex_queries"]
    assert gaps.latest(promising, topic_id=t["id"])["query_core"] == "salmonella poultry market"
    h = history(promising, entity="gap_metrics", entity_id=code)[0]
    assert h["actor"] == "claude" and h["source"] == "OpenAlex"
    # a second refresh reuses the stored queries
    again = gaps.refresh(promising, claude, topic=code, fetch=FakeOpenAlex(), current_year=2026)
    assert again["query_method"] == "salmonella GIS"


def test_refresh_for_a_cell_remembers_its_query(db, me):
    with pytest.raises(RuleViolation):
        gaps.refresh(db, me, cell="REPRO-I", fetch=FakeOpenAlex())
    gaps.refresh(db, me, cell="REPRO-I", core="brucellosis livestock", fetch=FakeOpenAlex(), current_year=2026)
    r = gaps.refresh(db, me, cell="REPRO-I", fetch=FakeOpenAlex(), current_year=2026)
    assert r["query_core"] == "brucellosis livestock"


def test_switched_off_in_settings(db, me):
    from thesis_studio.services.settings import set_setting
    set_setting(db, me, "openalex", {"enabled": False, "email": None})
    with pytest.raises(RuleViolation, match="switched off"):
        gaps.refresh(db, me, cell="REPRO-I", core="brucellosis")
