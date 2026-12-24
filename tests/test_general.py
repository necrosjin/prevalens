"""The "Another subject" choice: no map, lenses, method check or sample size, and no disease or laboratory words."""
import re
from pathlib import Path

import pytest

from test_gaps import FakeOpenAlex
from test_literature import searchers
from test_mcp import Session
from thesis_studio.api import create_app
from thesis_studio.dataio.decision_page import render
from thesis_studio.db import open_database
from thesis_studio.mcp_server import instructions
from thesis_studio.research import packs
from thesis_studio.services import gaps, literature, ranking
from thesis_studio.services import profile as prof
from thesis_studio.services import setup as S
from thesis_studio.services.audit import history
from thesis_studio.services.cards import get_status, get_topic
from thesis_studio.services.common import RuleViolation
from thesis_studio.services.decision import decision
from thesis_studio.services.framework import update_cell
from thesis_studio.services.papers import add_papers
from thesis_studio.services.plan import get_plan, set_plan, update_phase
from thesis_studio.services.scoring import set_score
from thesis_studio.services.settings import get_criteria, get_gate_checks, get_setting, update_criterion
from thesis_studio.services.topics import add_topic, set_cost_breakdown, set_gate_result, update_topic

SENTENCE = "Your method is not checked. Ask your supervisor."
KEYS = ("novelty", "publishability", "supervisor_fit", "phd_fit", "edge", "interest", "impact")

# Words a student of another subject should never meet, and names of parts this mode does not have.
FIELD_WORDS = re.compile(
    r"disease|epidemi|\bhealth|clinic|patient|pathogen|organism|microb|bacteri|virus|infect|\bhosts?\b|\bspecies\b|\blabs?\b"
    r"|laborator|specimen|biosafety|biolog|pubmed|europe pmc|medrxiv|biorxiv|livestock|farm|cattle|buffalo|salmonell|typhoid"
    r"|brucell|veterin|zoono|\bGIS\b|prevalence|case definition|cohort|cross-sectional|STROBE|MIQE|sewage|wastewater", re.I)
HIDDEN_PARTS = re.compile(r"topic map|map cell|\bcells?\b|\blens|\bsampl|\bfram(e|ed|ing)\b|evidence map|novelty signal", re.I)

STUDENTS = {
    "computer science, India": (
        {"student": "Asha Rao", "degree": "MSc", "programme": "MSc Computer Science", "university": "Example Institute",
         "supervisor": "Dr. Iyer", "country": "IN", "skills": "Python", "goal": "a job in software"},
        [("Finding duplicate bug reports in open source projects", "Can short text matching find duplicate bug reports?"),
         ("Code search with small language models", "How small can a model be and still find the right function?"),
         ("Why student programs fail in automatic marking", "Which mistakes do automatic markers miss?")]),
    "education, Nigeria": (
        {"student": "Bola Adeyemi", "degree": "PhD", "programme": "PhD Education", "university": "Example University",
         "supervisor": "Prof. Eze", "country": "NG"},
        [("Homework load and reading in lower secondary schools", "Does more homework go with better reading?"),
         ("How new teachers learn to manage large classes", "What helps in the first year of teaching?"),
         ("Mother tongue teaching in the first three years", "How do schools choose the language of teaching?")]),
    "history, United Kingdom": (
        {"student": "Sam Price", "degree": "Other", "programme": "BA History", "university": "Example College",
         "country": "GB"},
        [("Dockworkers' letters and the strike of 1889", "How did dockworkers explain the strike to their families?"),
         ("Allotments and rationing in wartime Leeds", "Who was given an allotment, and why?"),
         ("Local newspapers and the first women councillors", "How did local papers describe them?")]),
}


def texts(value, key=""):
    """Every sentence or label in a payload, without field names and codes."""
    if isinstance(value, dict):
        for k, v in value.items():
            yield from texts(v, k)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from texts(v, key)
    elif isinstance(value, str) and key not in ("key", "criteria", "check_key", "criterion"):
        yield value


def assert_neutral(what, value, *patterns):
    found = {(m.group(0), t[:120]) for t in ([value] if isinstance(value, str) else texts(value))
             for p in patterns or (FIELD_WORDS, HIDDEN_PARTS) for m in [p.search(t)] if m}
    assert not found, f"{what}: {sorted(found)}"


def general(conn, me, who="education, Nigeria", **kw):
    S.set_up(conn, me, profile={**STUDENTS[who][0], "field_pack": "general"}, **kw)
    return conn


def rank_topics(conn, me, topics):
    """The student's own steps: write topics, settle the checks, score."""
    codes = []
    for n, (title, question) in enumerate(topics):
        code = add_topic(conn, me, {"title": title, "research_question": question})
        for c in get_gate_checks(conn):
            if c["mode"] == "judged":
                set_gate_result(conn, me, code, c["key"], "pass", "I checked this")
        for k in KEYS:
            set_score(conn, me, code, {"criterion": k, "value": 4 - n, "justification": "My own reading so far"})
        codes.append(code)
    return codes


# ------------------------------------------------------------------ setup to decision
@pytest.mark.parametrize("who", STUDENTS)
def test_a_student_gets_from_setup_to_a_ranked_list_and_the_export(empty_db, me, who):
    out = S.set_up(empty_db, me, profile={**STUDENTS[who][0], "field_pack": "general"})
    assert (out["cells"], out["lens_items"]) == (0, 0)
    codes = rank_topics(empty_db, me, STUDENTS[who][1])
    r = ranking.compute(empty_db)
    assert [x["code"] for x in r["ranked"]] == codes and not r["provisional"] and not r["not_ranked"]
    assert r["final_three"]["ready"]
    assert SENTENCE not in str(r["final_three"])               # the page says it once, at the top, on screen and in print
    assert get_setting(empty_db, "research_rules") == {"require_framing": True}      # worked out from the pack, not stored
    d = decision(empty_db)
    assert d["leader"] == codes[0]
    for t in d["topics"]:
        assert {c["why"] for c in t["checks"] if c["result"] == "not_checked"} >= {SENTENCE}
    page = render(d)
    assert SENTENCE not in page and page.count("The app did not check the method. Please judge it yourself.") == 3
    assert_neutral("export", re.sub(r"<style>.*?</style>", "", page, flags=re.S))
    assert_neutral("ranking", r)


def test_the_ranking_names_criteria_as_the_screen_does_and_says_what_to_do(empty_db, me):
    conn = general(empty_db, me)
    code, low, _ = rank_topics(conn, me, STUDENTS["education, Nigeria"][1])
    set_score(conn, me, low, {"criterion": "interest", "value": 1, "justification": "I would not enjoy it"})
    bare = add_topic(conn, me, {"title": "What pupils read at home"})
    r = ranking.compute(conn)
    assert r["not_ranked"][0]["reasons"] == ["Your interest 1 is below the minimum 2"]
    assert r["provisional"][0]["code"] == bare
    assert r["provisional"][0]["blocking"][1].startswith("not scored: Novelty, Publishability, Supervisor fit")
    assert r["final_three"]["reasons"][0] == ("Only 2 of your topics can be ranked, and at least 3 are needed. Finish the checks "
                                              "and scores of your topics, or add another topic.")
    assert 'scored T-002 on "Your interest"' in [c["text"] for c in history(conn)]
    # Nothing in this mode records an appraisal, so the confidence note does not ask for one.
    paper = add_papers(conn, me, [{"title": "Homework and reading", "year": 2024, "source_tool": "By hand"}])[0]["code"]
    set_score(conn, me, code, {"criterion": "novelty", "value": 3, "justification": "Little is known", "evidence": [paper]})
    assert get_topic(conn, code)["confidence"]["by_criterion"]["novelty"]["reasons"][:2] == ["1.0 evidence points", "reviewed by you"]
    assert "appraised" not in str(get_topic(conn, code)["confidence"])


def test_the_next_step_moves_on_with_the_topics_until_the_student_writes_one(empty_db, me):
    conn = general(empty_db, me)
    first = packs.load("general")["next_step"]
    assert get_plan(conn)["next_step"] == get_status(conn)["next_step"] == first
    add_topic(conn, me, {"title": "What pupils read at home"})
    second = get_plan(conn)["next_step"]
    assert second != first and "checks and scores" in second
    set_plan(conn, me, next_step=second)                       # the edit window saved with nothing changed
    update_topic(conn, me, "T-001", {"archived": True})
    assert get_plan(conn)["next_step"] == first
    rank_topics(conn, me, STUDENTS["education, Nigeria"][1])
    assert "Compare your topics" in get_status(conn)["next_step"]
    set_plan(conn, me, next_step="Ring the library")
    assert get_plan(conn)["next_step"] == get_status(conn)["next_step"] == "Ring the library"


def test_a_cost_has_no_band_until_a_budget_makes_more_than_one(empty_db, me):
    conn = general(empty_db, me)
    code = add_topic(conn, me, {"title": "What pupils read at home", "cost_low_pkr": 0, "cost_high_pkr": 200})
    assert get_topic(conn, code)["cost"]["band"] is None


def test_the_country_and_an_old_degree_name_read_well_in_the_checks():
    who = {**STUDENTS["history, United Kingdom"][0], "country_name": "United Kingdom"}
    labels = {g["key"]: g["label"] for g in S.gates_for({**who, "field_pack": "general"})}
    assert labels["sources"].endswith("can be reached from the United Kingdom")
    assert "in the United Kingdom" in str(S.criteria_for({**who, "field_pack": "general"})[0]["rubric"])
    assert {g["key"]: g["label"] for g in S.gates_for({**who, "field_pack": "health"})}["timeline"] == \
        "One student can finish it in the degree period"
    assert prof.country_name({"country_name": "Nigeria"}) == "Nigeria"


def test_nothing_the_app_sends_uses_disease_or_laboratory_words(tmp_path, me):
    path = tmp_path / "general.db"
    conn = general(open_database(path), me, budget=500)
    rank_topics(conn, me, STUDENTS["education, Nigeria"][1])
    conn.close()
    client = create_app(path, token="t", thesis_dir=tmp_path, backup_dir=tmp_path / "bk", export_dir=tmp_path / "out").test_client()
    for url in ("/api/profile", "/api/settings", "/api/plan", "/api/status", "/api/topics", "/api/topics/T-001", "/api/rankings",
                "/api/decision", "/api/history", "/api/evidence-roles", "/api/literature/manual-sources", "/api/reviews"):
        r = client.get(url, headers={"X-Studio-Token": "t"})
        assert r.status_code == 200, (url, r.get_json())
        assert_neutral(url, r.get_json())
    pack = next(p for p in packs.available() if p["key"] == "general")
    assert pack["label"] == "Another subject" and pack["map_title"] is None
    assert_neutral("the choice at setup", pack)


# ------------------------------------------------------------------ the one flag
def test_only_the_general_pack_has_the_flag(empty_db, me):
    assert [k for k in packs.PACK_KEYS if packs.load(k).get("plain")] == ["general"]
    assert prof.get_profile(empty_db)["plain"] is False                                # not set up yet
    general(empty_db, me)
    p = prof.get_profile(empty_db)
    assert p["plain"] is True
    prof.save_profile(empty_db, me, {**p, "plain": False, "supervisor": "Dr. New"})     # derived, so it cannot be edited
    assert prof.get_profile(empty_db)["plain"] is True
    assert "plain" not in get_setting(empty_db, "profile")


def test_checks_and_criteria_are_worded_for_any_kind_of_source(empty_db, me):
    general(empty_db, me)
    gates = {g["key"]: g["label"] for g in get_gate_checks(empty_db)}
    assert set(gates) == {"budget", "sources", "ethics", "timeline"}
    assert "archives" in gates["sources"] and "Nigeria" in gates["sources"]
    crit = {c["key"]: c for c in get_criteria(empty_db)}
    assert tuple(crit) == KEYS and all(set(c["rubric"]) == {"0", "1", "3", "5"} for c in crit.values())
    assert crit["supervisor_fit"]["label"] == "Supervisor fit (Prof. Eze)"
    assert "Prof. Eze" in crit["supervisor_fit"]["description"]


def test_reopening_the_database_adds_no_lenses(tmp_path, me):
    general(open_database(tmp_path / "g.db"), me).close()
    conn = open_database(tmp_path / "g.db")
    assert conn.execute("SELECT count(*) FROM lenses").fetchone()[0] == 0
    conn.close()


# ------------------------------------------------------------------ changing the field
def rules(conn):
    return ([{k: c[k] for k in ("key", "label", "description", "rubric", "floor")} for c in get_criteria(conn)],
            [(g["key"], g["label"], g["mode"]) for g in get_gate_checks(conn)],
            [(p["name"], p["work"], p["output"]) for p in get_plan(conn)["phases"]], get_plan(conn)["next_step"])


def test_changing_to_another_subject_and_back_rewords_everything(empty_db, me):
    S.set_up(empty_db, me, profile={**STUDENTS["education, Nigeria"][0], "field_pack": "health"})
    before = rules(empty_db)
    out = S.change_field(empty_db, me, "general")
    assert (out["cells"], out["lens_items"]) == (0, 0)
    assert_neutral("rules after the change", [list(x) if isinstance(x, list) else x for x in rules(empty_db)[0]])
    assert_neutral("checks and plan after the change", [[list(g)[1] for g in rules(empty_db)[1]], *rules(empty_db)[2:]])
    assert S.change_field(empty_db, me, "health")["cells"] == 24
    assert rules(empty_db) == before


def test_changing_between_the_other_fields_keeps_the_rules_as_they_are(empty_db, me):
    S.set_up(empty_db, me, profile={**STUDENTS["education, Nigeria"][0], "field_pack": "health"})
    update_criterion(empty_db, me, "novelty", description="My own words")
    before = rules(empty_db)
    S.change_field(empty_db, me, "ecology")
    assert rules(empty_db) == before


def test_a_plan_step_the_student_wrote_is_kept(empty_db, me):
    S.set_up(empty_db, me, profile={**STUDENTS["education, Nigeria"][0], "field_pack": "health"})
    phase = get_plan(empty_db)["phases"][0]
    update_phase(empty_db, me, phase["id"], work="Read three books first")
    set_plan(empty_db, me, next_step="Ring the library")
    S.change_field(empty_db, me, "general")
    plan = get_plan(empty_db)
    assert plan["phases"][0]["work"] == "Read three books first" and plan["next_step"] == "Ring the library"
    assert plan["phases"][1]["name"] == packs.load("general")["phases"][1][0]


# ------------------------------------------------------------------ topics and searches
def test_a_topic_needs_only_a_title_and_a_question(empty_db, me, claude):
    general(empty_db, me)
    code = add_topic(empty_db, claude, {"title": "Reading clubs in small towns", "research_question": "Who joins them?"})
    update_topic(empty_db, claude, code, {"title": "Reading clubs in small market towns"})
    with pytest.raises(RuleViolation) as e:
        add_topic(empty_db, me, {"title": "Another topic", "cell": "GI-I"})
    assert_neutral("error", str(e.value))


def test_health_topics_still_need_an_anchor(db, me):
    with pytest.raises(RuleViolation, match="disease-map cell"):
        add_topic(db, me, {"title": "A topic with no anchor"})


def test_counts_are_kept_and_the_novelty_signal_is_not_used(empty_db, me):
    general(empty_db, me)
    code = rank_topics(empty_db, me, STUDENTS["education, Nigeria"][1][:1])[0]
    with pytest.raises(Exception) as e:
        gaps.refresh(empty_db, me, topic=code, fetch=FakeOpenAlex())
    assert_neutral("no query yet", str(e.value))
    out = gaps.refresh(empty_db, me, topic=code, core="homework OR reading AND school", fetch=FakeOpenAlex(), current_year=2026)
    assert out["counts"]["total"] and out["by_year"]
    assert [out[k] for k in ("novelty_signal", "saturation", "parts", "no_score")] == [None] * 4
    assert out["query_warnings"]
    assert_neutral("counts", out)
    row = next(x for x in ranking.compute(empty_db)["ranked"] if x["code"] == code)
    assert row["novelty_signal"] is None and not row["novelty_flag"]
    assert not any("signal" in r for r in row["confidence"]["by_criterion"]["novelty"]["reasons"])
    assert "novelty_signal" not in history(empty_db, entity="gap_metrics")[0]["after"]
    with pytest.raises(RuleViolation):
        gaps.dispute(empty_db, me, topic=code, reason="Another source disagrees")
    assert_neutral("topic card", get_topic(empty_db, code))


def test_searches_use_openalex_and_crossref_only(empty_db, me):
    general(empty_db, me)
    out = literature.search_literature(empty_db, me, "homework AND reading", searchers=searchers())
    assert [s["source"] for s in out["sources"]] == ["Crossref", "OpenAlex"]
    check = literature.check_novelty(empty_db, me, "homework AND reading", searchers=searchers())
    assert [s["source"] for s in check["sources"]] == ["Crossref", "OpenAlex"]
    with pytest.raises(RuleViolation, match="OpenAlex and Crossref"):
        literature.search_literature(empty_db, me, "homework", sources=["pubmed"], searchers=searchers())


def test_health_searches_still_use_all_four_sources(db, me):
    out = literature.search_literature(db, me, "typhoid", searchers=searchers())
    assert [s["source"] for s in out["sources"]] == ["Europe PMC", "PubMed", "Crossref", "OpenAlex"]


# ------------------------------------------------------------------ the connector
REFUSED = {
    "get_framework": {}, "get_cell": {"cell": "GI-I"}, "update_framework_cell": {"cell": "GI-I", "reason": "x"},
    "get_lenses": {}, "get_lens_item": {"item": "CR-01"}, "add_lens_item": {"lens": "causes", "name": "x"},
    "update_lens_item": {"item": "CR-01"}, "link_lens_evidence": {"item": "CR-01", "papers": ["P-0001"]},
    "suggest_topic_idea": {"items": ["CR-01"]}, "get_research_guide": {},
    "frame_research_question": {"topic": "T-001", "framing": {}}, "get_research_question": {"topic": "T-001"},
    "calculate_sample_size": {"method": "proportion"}, "get_evidence_map": {}, "extract_paper": {"paper": "P-0001"},
    "dispute_novelty_signal": {"reason": "x", "topic": "T-001"},
}


def test_the_connector_fits_the_subject_and_says_the_method_is_not_checked(tmp_path, me):
    path = tmp_path / "g.db"
    general(open_database(path), me, budget=500).close()
    text = instructions(path)
    assert SENTENCE in text and "Prof. Eze" in text and "NGN 500" in text
    assert_neutral("instructions", text)
    mcp = Session(path)
    assert mcp.ok("add_topic", {"topic": {"title": "Reading clubs in small towns"}})["code"] == "T-001"
    said = {name: mcp.error(name, args).split(f"{name}: ")[-1] for name, args in REFUSED.items()}
    assert len(set(said.values())) == 1, said
    refusal = next(iter(said.values()))
    assert "supervisor" in refusal and refusal.rstrip(".").count(".") == 0
    assert_neutral("refusal", refusal)
    for name in ("get_status", "get_settings", "list_topics", "get_rankings"):
        assert_neutral(name, mcp.ok(name))
    assert_neutral("get_topic", mcp.ok("get_topic", {"topic": "T-001"}))
    assert_neutral("wrong source", mcp.error("search_literature", {"query": "x", "sources": ["pubmed"]}))


def described(schema):
    """(name, description and choices) of every field in a tool's schema, nested ones too."""
    if isinstance(schema, dict):
        for name, field in (schema.get("properties") or {}).items():
            choices = [c for part in [field, *field.get("anyOf", [])] for c in part.get("enum", [])]
            yield name, " ".join([name.replace("_", " "), field.get("description", ""), *map(str, choices)])
        for v in schema.values():
            yield from described(v)
    elif isinstance(schema, list):
        for v in schema:
            yield from described(v)


def test_tool_descriptions_mark_what_is_only_for_health_and_biology(tmp_path, me):
    """The schemas are the same for every student, so a word of those fields needs the hint where it stands."""
    path = tmp_path / "g.db"
    general(open_database(path), me).close()
    unmarked = []
    for tool in Session(path).tools():
        if tool.name in REFUSED:
            if "health and biology fields only" not in tool.description.lower():
                unmarked.append((tool.name, "the whole tool"))
            continue
        for name, text in [("", tool.description), *described(tool.input_schema)]:
            if any(p.search(text) for p in (FIELD_WORDS, HIDDEN_PARTS)) and "health and biology" not in text.lower():
                unmarked.append((tool.name, name, text[:80]))
    assert not unmarked, "\n".join(map(str, unmarked))


def test_the_connector_is_unchanged_for_other_fields(tmp_path, me):
    path = tmp_path / "h.db"
    conn = open_database(path)
    S.set_up(conn, me, profile={**STUDENTS["education, Nigeria"][0], "field_pack": "health"})
    update_cell(conn, me.with_(reason="test"), "GI-I", status="promising")
    conn.close()
    text = instructions(path)
    assert "calculate_sample_size" in text and "Europe PMC, PubMed, Crossref and OpenAlex" in text and SENTENCE not in text
    assert Session(path).ok("get_framework")["cells"]


def test_a_refusal_never_names_another_countrys_currency(empty_db, me):
    """Amount columns end in _pkr, an old internal name: a student elsewhere must not read it in a message."""
    code = add_topic(general(empty_db, me), me, {"title": "How new teachers learn to manage large classes", "cost_low_pkr": 5})
    item = {"category": "other", "description": "Printing", "unit_cost_low_pkr": 5, "unit_cost_high_pkr": 1}
    for refused in (lambda: update_topic(empty_db, me, code, {"cost_low_pkr": 5, "cost_high_pkr": 1}),
                    lambda: update_topic(empty_db, me, code, {"cost_high_pkr": 1}),
                    lambda: update_topic(empty_db, me, code, {"cost_low_pkr": -1}),
                    lambda: set_cost_breakdown(empty_db, me, code, [item]),
                    lambda: prof.save_profile(empty_db, me, {"currency": "naira notes"})):
        with pytest.raises(RuleViolation) as e:
            refused()
        assert "pkr" not in str(e.value).lower(), str(e.value)


def test_the_history_tab_never_names_another_countrys_currency(tmp_path, me):
    """The tab prints the changed fields by name."""
    path = tmp_path / "studio.db"
    conn = general(open_database(path), me)
    code = add_topic(conn, me, {"title": "How new teachers learn to manage large classes"})
    set_cost_breakdown(conn, me, code, [{"category": "other", "description": "Printing", "unit_cost_low_pkr": 5}])
    client = create_app(path, token="t", thesis_dir=tmp_path, backup_dir=tmp_path / "bk", export_dir=tmp_path / "out").test_client()
    shown = client.get(f"/api/history?related_to={code}", headers={"X-Studio-Token": "t"}).get_data(as_text=True)
    assert "unit_cost_low" in shown and "pkr" not in shown.lower()


def test_the_ranking_page_explains_the_ambitious_slot_for_every_subject():
    page = Path(__file__).parent.parent / "desktop" / "src" / "pages" / "Ranking.tsx"
    assert "PhD-lab" not in page.read_text(encoding="utf-8")            # that criterion is "Further study and career fit" now
