"""Topic lenses: starter items, status rules, topic anchors, sources and topic ideas."""
import json

import pytest

from thesis_studio.dataio.restore import build_from_snapshot, snapshot
from thesis_studio.research import lenses as L
from thesis_studio.ranking.model import TopicInput
from thesis_studio.services import framing, lenses, ranking
from thesis_studio.services.audit import history
from thesis_studio.services.cards import get_topic, list_topics
from thesis_studio.services.common import NotFound, RuleViolation
from thesis_studio.services.papers import add_papers
from thesis_studio.services.topics import add_topic, update_topic


def test_starter_items_are_valid_and_seeded_once(db):
    L.validate()
    out = lenses.list_lenses(db)
    assert [x["key"] for x in out["lenses"]] == [x["key"] for x in L.LENSES]
    total = sum(len(v) for v in L.STARTER.values())
    assert sum(len(x["items"]) for x in out["lenses"]) == total and out["status_counts"]["to_verify"] == total
    causes = out["lenses"][0]["items"]
    assert causes[0]["code"] == "CR-01" and causes[0]["origin"] == "starter" and causes[0]["framing_hint"]["role"] == "exposure"
    assert lenses.seed_lenses(db) == 0                                     # never twice


def test_starter_text_has_no_figures():
    """Starter items must not state facts that need a source (numbers, years, percentages)."""
    import re
    for items in L.STARTER.values():
        for it in items:
            text = " ".join([it["name"], it["description"], it["why_it_matters"]])
            assert not re.search(r"\d{2,}|%", text.replace("2030", "")), it["name"]   # 2030 is the name of a global target


def test_status_change_needs_reason_and_is_logged(db, me, claude):
    with pytest.raises(RuleViolation, match="reason"):
        lenses.update_lens_item(db, claude, "CR-01", status="promising")
    it = lenses.update_lens_item(db, claude.with_(reason="Two recent reviews call for farm-level data"), "CR-01",
                                 status="promising", evidence_note="Reviews P-0001, P-0002")
    assert it["status"] == "promising"
    h = history(db, entity="lens_item", entity_id="CR-01")[0]
    assert h["actor"] == "claude" and h["after"]["status"] == "promising"
    with pytest.raises(RuleViolation, match="archive"):
        lenses.update_lens_item(db, claude, "CR-02", archived=True)
    with pytest.raises(RuleViolation, match="Hint"):
        lenses.update_lens_item(db, me, "CR-02", framing_hint={"design": "survey"})
    with pytest.raises(NotFound, match="CR-03"):
        lenses.get_lens_item(db, "XX-99")


def test_add_item_and_duplicates(db, claude):
    code = lenses.add_lens_item(db, claude, "groups", "Brick-kiln workers with donkeys",
                                description="Families working at brick kilns", framing_hint={"role": "population"})
    assert code == "GR-20" and lenses.get_lens_item(db, code)["origin"] == "added"
    with pytest.raises(RuleViolation, match="already"):
        lenses.add_lens_item(db, claude, "groups", "brick-kiln workers with donkeys")
    with pytest.raises(NotFound, match="Lenses"):
        lenses.add_lens_item(db, claude, "germs", "Something new")


def test_topic_anchored_on_a_lens_item_only(db, me, claude):
    with pytest.raises(RuleViolation, match="cell or at least one lens item"):
        add_topic(db, claude, {"title": "A topic with no anchor at all"})
    with pytest.raises(RuleViolation, match="promising anchor"):
        add_topic(db, claude, {"title": "Antibiotic use on broiler farms", "lens_items": ["CR-01"]})
    lenses.update_lens_item(db, me.with_(reason="checked"), "CR-01", status="promising")
    code = add_topic(db, claude, {"title": "Antibiotic use on broiler farms", "lens_items": ["CR-01", "GR-06"]})
    card = get_topic(db, code)
    assert card["cell"] is None and [i["code"] for i in card["lens_items"]] == ["CR-01", "GR-06"]
    assert list_topics(db, lens_item="GR-06")[0]["code"] == code
    assert list_topics(db, lens="causes")[0]["lens_items"] == ["CR-01", "GR-06"]
    # removing the only promising anchor is refused for Claude, allowed for you with a reason
    with pytest.raises(RuleViolation, match="promising anchor"):
        update_topic(db, claude, code, {"lens_items": ["GR-06"]})
    update_topic(db, me.with_(reason="Keeping it while GR-06 is checked"), code, {"lens_items": ["GR-06"]})
    assert [i["code"] for i in get_topic(db, code)["lens_items"]] == ["GR-06"]
    assert history(db, entity="topic_lenses")[0]["before"]["lens_items"] == ["CR-01", "GR-06"]
    with pytest.raises(RuleViolation, match="cell or at least one lens item"):
        update_topic(db, me.with_(reason="x"), code, {"lens_items": []})


def test_cell_topics_still_work_and_can_gain_lenses(promising, claude):
    code = add_topic(promising, claude, {"cell": "GI-I", "title": "Salmonella in live-bird markets", "lens_items": ["CR-05"]})
    card = get_topic(promising, code)
    assert card["cell"]["code"] == "GI-I" and card["lens_items"][0]["code"] == "CR-05"


def test_lens_only_topics_do_not_clash_in_the_portfolio():
    from thesis_studio.ranking.portfolio import Candidate, same_area
    a, b = Candidate("T-001", 1, 0.1, 0.5, None, "E. coli"), Candidate("T-002", 1, 0.1, 0.5, None, "Rabies")
    assert same_area(a, b) is None


def test_papers_and_sources_on_items(db, me, claude):
    add_papers(db, claude, [{"title": "Antibiotic use on farms in Punjab", "doi": "10.5555/len.1"}])
    it = lenses.link_item_papers(db, claude, "CR-01", ["P-0001"], "supports_need", note="Names the gap")
    assert it["papers"][0]["code"] == "P-0001"
    assert lenses.link_item_papers(db, claude, "CR-01", ["P-0001"], "supports_need")["papers"].__len__() == 1
    with pytest.raises(RuleViolation, match="Role"):
        lenses.link_item_papers(db, claude, "CR-01", ["P-0001"], "likes")
    src = lenses.add_source(db, claude, "policy", "National action plan on antimicrobial resistance",
                            issuer="Government of Pakistan", url="https://example.org/plan")
    assert src == "SRC-001"
    with pytest.raises(RuleViolation, match="http"):
        lenses.add_source(db, claude, "dataset", "District records", url="ftp://x")
    s = lenses.link_source(db, claude, src, "priority", item="PR-01")
    assert s["links"][0]["item"] == "PR-01" and lenses.get_lens_item(db, "PR-01")["sources"][0]["code"] == src
    with pytest.raises(RuleViolation, match="exactly one"):
        lenses.link_source(db, claude, src, "priority")
    with pytest.raises(RuleViolation, match="Only the student"):
        lenses.update_source(db, claude, src, verified=True)
    assert lenses.update_source(db, me, src, verified=True, year=2017)["verified"] == 1
    assert lenses.list_lenses(db)["lenses"][0]["items"][0]["paper_count"] == 1


def test_idea_from_lens_items(db, me, claude):
    idea = lenses.suggest_idea(db, ["CR-01", "GR-02", "ME-01"], outcome="ESBL E. coli carriage", place="Punjab")
    f = idea["framing"]
    assert f["exposure"].startswith("Antibiotic use") and f["population"] == "Smallholder livestock families"
    assert (f["question_type"], f["design"], f["measure"]) == ("spatial", "spatial_analysis", "spatial_cluster")
    assert f["unit"] == "household" and f["setting"] == "Punjab" and f["outcome"] == "ESBL E. coli carriage"
    assert idea["title"].startswith("Antibiotic use and misuse in livestock and poultry: ESBL E. coli carriage among")
    assert idea["title"].endswith("in Punjab (GIS mapping and hotspot detection)")
    assert not idea["can_create"] and "None of these is promising" in idea["notes"][0]
    plain = lenses.suggest_idea(db, ["CR-03"])
    assert plain["framing"]["question_type"] == "risk_factors" and any("outcome" in n for n in plain["notes"])

    lenses.update_lens_item(db, me.with_(reason="checked"), "ME-01", status="promising")
    out = lenses.create_topic_from_idea(db, claude, ["CR-01", "GR-02", "ME-01"], "Mapping antibiotic misuse and ESBL "
                                        "E. coli in smallholder herds of Punjab", outcome="ESBL E. coli carriage", place="Punjab")
    fr = framing.get_framing(db, out["code"])
    assert fr["fields"]["design"] == "spatial_analysis" and fr["fields"]["exposure"].startswith("Antibiotic use")
    assert lenses.suggest_idea(db, ["CR-01", "GR-02", "ME-01"])["existing_topics"][0]["code"] == out["code"]


def test_ranking_treats_lens_topics_like_others(db, me, claude):
    lenses.update_lens_item(db, me.with_(reason="checked"), "HS-01", status="promising")
    code = add_topic(db, claude, {"title": "Completeness of disease reporting in a district", "lens_items": ["HS-01"]})
    row = next(x for x in ranking.compute(db)["provisional"] if x["code"] == code)     # open items only
    assert row["cell"] is None and "research question not framed yet" in row["blocking"]


def test_snapshot_restore_replaces_starter_rows(db, me, tmp_path):
    lenses.update_lens_item(db, me.with_(reason="checked"), "CR-02", status="dropped")
    data = json.loads(json.dumps(snapshot(db)))
    counts = build_from_snapshot(data, tmp_path / "restored.db")
    assert counts["lens_items"] == sum(len(v) for v in L.STARTER.values())
    from thesis_studio.db import connect
    c = connect(tmp_path / "restored.db")
    assert c.execute("SELECT status FROM lens_items WHERE code = 'CR-02'").fetchone()[0] == "dropped"
    c.close()


# ------------------------------------------------------------------ human public health items (2026-12-04)
def test_human_health_items_reach_older_databases_once(db, me):
    from thesis_studio.research.packs.health_human import HUMAN
    from thesis_studio.services.upgrades import add_human_health_lens_items
    names = [i["name"] for v in HUMAN.values() for i in v]
    # an older database: starter items without the human ones, one item already checked
    db.execute(f"DELETE FROM lens_items WHERE name IN ({', '.join('?' * len(names))})", names)
    lenses.update_lens_item(db, me.with_(reason="checked"), "CR-01", status="verified")
    before = {r["code"]: dict(r) for r in db.execute("SELECT * FROM lens_items")}
    assert add_human_health_lens_items(db) == len(names) == 54
    after = {r["code"]: dict(r) for r in db.execute("SELECT * FROM lens_items")}
    assert all(after[c] == row for c, row in before.items())            # nothing existing changed
    new = [r for c, r in after.items() if c not in before]
    assert all(r["status"] == "to_verify" and r["origin"] == "starter" for r in new)
    assert after["CR-01"]["status"] == "verified"
    assert any(r["code"] == "CR-12" and r["name"] == "Unsafe drinking water and sanitation" for r in new)
    assert add_human_health_lens_items(db) == 0                          # a second run adds nothing
    assert history(db, entity="lenses")[0]["after"]["status"] == "to_verify"


def test_human_health_items_only_for_the_epidemiology_field(tmp_path, me):
    from thesis_studio.db import open_database
    from thesis_studio.services import setup
    from thesis_studio.services.upgrades import add_human_health_lens_items
    c = open_database(tmp_path / "micro.db")
    setup.set_up(c, me, profile={"student": "X", "degree": "MSc", "country": "KE", "field_pack": "microbiology"})
    n = c.execute("SELECT count(*) FROM lens_items").fetchone()[0]
    assert add_human_health_lens_items(c) == 0 and c.execute("SELECT count(*) FROM lens_items").fetchone()[0] == n
    c.close()
