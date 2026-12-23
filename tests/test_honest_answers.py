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
from thesis_studio.services.literature import check_novelty
from thesis_studio.services.scoring import current_scores, set_score
from thesis_studio.services.searches import log_search
from thesis_studio.services.setup import set_up
from thesis_studio.services.settings import get_criteria, set_setting
from thesis_studio.services.topics import add_topic, gate_status, get_topic_row, set_gate_result

ROOT = Path(__file__).resolve().parent.parent
GOOD = dict(question_type="distribution", population="Dairy buffaloes on smallholder farms", setting="Okara",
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
