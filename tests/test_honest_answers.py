"""The app never claims more than it knows: nonsense is not a framed question, an empty search is not a gap,
a blank budget is not a barrier, and the README promises only what the code enforces."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from thesis_studio.literature.sources import SourceResult
from thesis_studio.ranking.novelty import GapMetrics, novelty_signal
from thesis_studio.research import design as D
from thesis_studio.services import framing, gaps, ranking
from thesis_studio.services.cards import get_topic
from thesis_studio.services.literature import check_novelty
from thesis_studio.services.scoring import current_scores, set_score
from thesis_studio.services.searches import list_searches, log_search
from thesis_studio.services.setup import set_up
from thesis_studio.services.settings import get_criteria, set_setting
from thesis_studio.services.topics import add_topic, gate_status, get_topic_row, set_gate_result

ROOT = Path(__file__).resolve().parent.parent
GOOD = dict(question_type="distribution", population="Dairy buffaloes on smallholder farms", setting="Exampletown",
            time_frame="Jan to Jun 2027", outcome="Brucella seropositivity", outcome_measurement="RBPT and iELISA",
            measure="counts_description", design="records_analysis", unit="record")


# ------------------------------------------------------------------ the method check
@pytest.mark.parametrize("text", ["asdf", "asdf asdf", "ASDF", "qwerty", "xxx", "aaaaa", "sdfghj", "jfkdsl", "fjdksla",
                                  "...", "?", "123", "test", "n/a", "tbd", "asdf in asdf", "x", "asdasd", "asdf123",
                                  "asdf in the asdf"])
@pytest.mark.parametrize("field", ["population", "outcome", "outcome_measurement", "setting"])
def test_nonsense_is_rejected_and_named(field, text):
    c = D.check(D.Framing(**{**GOOD, field: text}))
    assert c["verdict"] == "incomplete"
    assert any(text in m for m in c["missing"])
    assert c["sentence"] is None                    # never written out as if it were a question


@pytest.mark.parametrize("text", ["TB", "MRSA", "HPV", "CTX-M", "gyms", "cattle", "5-year-olds", "catchphrases",
                                  "élèves de l'école primaire", "QWERTY keyboard users", "skin test", "IgG > 1.2",
                                  "R&D spending", "T. S. Eliot's poems", "5G", "KDHS"])
def test_short_acronym_and_accented_answers_are_not_nonsense(text):
    assert D.check(D.Framing(**{**GOOD, "outcome": text}))["verdict"] == "fits"


def test_a_year_range_is_a_real_time_frame():
    assert D.check(D.Framing(**{**GOOD, "time_frame": "1915-1918"}))["verdict"] == "fits"


@pytest.mark.parametrize("text", ["asdf", "..."])
def test_a_nonsense_time_frame_is_rejected(text):
    assert D.check(D.Framing(**{**GOOD, "time_frame": text}))["verdict"] == "incomplete"


def test_an_answer_the_check_cannot_read_is_not_checked_never_fits():
    c = D.check(D.Framing(**{**GOOD, "population": "دودھ دینے والی بھینسیں"}))
    assert c["verdict"] == "not_checked" and any("population" in i["message"] for i in c["issues"])
    assert "not checked" in D.VERDICT_TEXT["not_checked"]


@pytest.mark.parametrize("verdict", ["fits", "caution"])
def test_a_pass_says_the_wording_was_not_checked(verdict):
    assert "wording is not checked" in D.VERDICT_TEXT[verdict]
    assert "fits" not in D.VERDICT_TEXT[verdict]


def test_a_worse_verdict_wins_over_not_checked():
    urdu = {**GOOD, "population": "دودھ دینے والی بھینسیں"}
    assert D.check(D.Framing(**{**urdu, "outcome": "asdf"}))["verdict"] == "incomplete"
    assert D.check(D.Framing(**{**urdu, "measure": "odds_ratio"}))["verdict"] == "does_not_fit"


def test_a_nonsense_question_cannot_be_ranked(promising, me, claude):
    code = add_topic(promising, claude, {"cell": "GI-I", "title": "A topic with nonsense in it"})
    framing.set_framing(promising, me, code, {**GOOD, "population": "asdf", "outcome": "asdf"})
    r = ranking.compute(promising)
    row = next(x for x in r["provisional"] if x["code"] == code)
    assert any("asdf" in b for b in row["blocking"])


# ------------------------------------------------------------------ empty and failed searches
ZERO = dict(pk=0, south_asia=0, recent5=0, prior5=0, reviews_recent=0, preprints_recent=0, method=0)


@pytest.mark.parametrize("total", [0, None])
def test_an_empty_or_failed_search_has_no_novelty_score(total):
    assert novelty_signal(GapMetrics(total=total, **ZERO)) is None


def test_a_search_that_found_a_few_works_still_has_a_score():
    assert novelty_signal(GapMetrics(total=3, **ZERO)) is not None


def test_refreshing_with_an_empty_search_says_no_score_yet(promising, claude):
    code = add_topic(promising, claude, {"cell": "GI-I", "title": "Misspelled brucelosis query"})
    empty = lambda params, path="works": {"meta": {"count": 0}, "group_by": [], "results": []}
    m = gaps.refresh(promising, claude, topic=code, core="brucelosisss AND cattel", fetch=empty, current_year=2026)
    assert m["novelty_signal"] is None and m["saturation"] is None
    assert m["no_score"].startswith("No score yet")


def _searchers(**totals):
    def make(key, total):
        return lambda *a, **k: SourceResult(key, total=total, records=[])
    return {k: make(k, v) for k, v in totals.items()}


def test_a_novelty_check_that_finds_nothing_says_so_and_disconfirms_nothing(promising, claude):
    code = add_topic(promising, claude, {"cell": "GI-I", "title": "Misspelled brucelosis query"})
    out = check_novelty(promising, claude, "brucelosisss", topic=code,
                        searchers=_searchers(europepmc=0, pubmed=0, crossref=0, openalex=0))
    assert out["headline"].startswith("No score yet")
    row = get_topic_row(promising, code)
    assert ranking.topic_input(promising, row, set()).disconfirmation_searches == 0
    log_search(promising, claude, {"tool": "PubMed", "query": "brucelosisss", "hits": 0, "topic": code,
                                   "is_disconfirmation": True})
    assert ranking.topic_input(promising, row, set()).disconfirmation_searches == 0
    log_search(promising, claude, {"tool": "PubMed", "query": "brucellosis", "hits": 12, "topic": code,
                                   "is_disconfirmation": True})
    assert ranking.topic_input(promising, row, set()).disconfirmation_searches == 1


def test_empty_searches_and_checks_saved_by_older_versions_are_read_the_same_way(promising, claude):
    code = add_topic(promising, claude, {"cell": "GI-I", "title": "Misspelled brucelosis query"})
    check_novelty(promising, claude, "brucelosisss", topic=code,
                  searchers=_searchers(europepmc=0, pubmed=0, crossref=0, openalex=0))
    promising.execute("UPDATE searches SET is_disconfirmation = 1")
    promising.execute("UPDATE novelty_checks SET result = json_set(result, '$.headline', 'The sources broadly agree')")
    card = get_topic(promising, code)
    assert card["disconfirmation_searches"] == 0 and card["novelty_check"]["headline"].startswith("No score yet")
    assert ranking.topic_input(promising, get_topic_row(promising, code), set()).disconfirmation_searches == 0
    assert not any(s["is_disconfirmation"] for s in list_searches(promising, topic=code))


def test_one_countable_source_is_not_called_agreement(promising, claude):
    out = check_novelty(promising, claude, "munitions", searchers=_searchers(openalex=100))
    assert "agree" not in out["headline"]


# ------------------------------------------------------------------ a blank budget
def _ready_to_rank(conn, me, budget):
    set_up(conn, me, profile={"student": "Sam", "degree": "MSc", "country": "GB", "field_pack": "health"}, budget=budget)
    cell = conn.execute("SELECT code FROM framework_cells LIMIT 1").fetchone()[0]
    code = add_topic(conn, me.with_(reason="for the test"), {"cell": cell, "title": "Women munitions workers"})
    framing.set_framing(conn, me, code, GOOD)
    for check in ("samples", "tests", "ethics", "timeline"):
        set_gate_result(conn, me, code, check, "pass", "Checked")
    for c in get_criteria(conn):
        set_score(conn, me, code, {"criterion": c["key"], "value": 3, "justification": "My reason"})
    return code


def test_a_blank_budget_does_not_stop_ranking(empty_db, me):
    code = _ready_to_rank(empty_db, me, None)
    assert [r["code"] for r in ranking.compute(empty_db)["ranked"]] == [code]
    gate = gate_status(empty_db, get_topic_row(empty_db, code))
    assert "budget" not in [c["key"] for c in gate["checks"]]               # left out, never called a pass
    assert gate["not_checked"] == [{"key": "budget", "label": "Total cost fits the budget",
                                    "why": "No budget is set, so cost is not checked."}]
    report = ranking.pick_report(empty_db, ranking.compute(empty_db), {"slot": "safe", "code": code})
    assert "No budget is set, so cost is not checked." in report["risks"]
    assert any("No cost is recorded yet" in q for q in report["questions_for_supervisor"])


def test_a_budget_that_is_set_is_still_checked(empty_db, me):
    code = _ready_to_rank(empty_db, me, 1000)
    gate = gate_status(empty_db, get_topic_row(empty_db, code))
    assert gate["overall"] == "pending" and gate["not_checked"] == []       # no cost estimate yet: unknown
    set_setting(empty_db, me, "budget", {"applies": True, "amount_pkr": "", "provisional": True})
    assert gate_status(empty_db, get_topic_row(empty_db, code))["overall"] == "pass"


def test_an_answer_that_was_not_checked_does_not_stop_ranking(empty_db, me):
    code = _ready_to_rank(empty_db, me, None)
    framing.set_framing(empty_db, me, code, {"population": "دودھ دینے والی بھینسیں"})
    assert framing.get_framing(empty_db, code)["verdict"] == "not_checked"
    r = ranking.compute(empty_db)
    assert [x["code"] for x in r["ranked"]] == [code]
    assert "Method not checked: the app cannot read some of the answers." in ranking.pick_report(
        empty_db, r, {"slot": "safe", "code": code})["risks"]


# ------------------------------------------------------------------ the README
def test_the_readme_promises_only_what_every_score_has(empty_db, me):
    """Your own score needs a reason but no paper, so the README must not promise papers behind every score."""
    code = _ready_to_rank(empty_db, me, None)
    s = current_scores(empty_db, get_topic_row(empty_db, code)["id"])["novelty"]
    assert s["evidence"] == [] and s["justification"] and s["rubric_anchor"] is None
    text = " ".join((ROOT / "README.md").read_text(encoding="utf-8").split())
    for sentence in re.split(r"(?<=[.!?:;])\s", text):
        if re.search(r"\b(every|each|all) scores?\b", sentence, re.I):
            assert not re.search(r"\bpapers?\b|rubric step", sentence, re.I), sentence
