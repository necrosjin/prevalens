"""The decision behind the Compare page: three topics, who gave each score, and why not the others."""
import re

import pytest

from thesis_studio.api import create_app
from thesis_studio.dataio.decision_page import render
from thesis_studio.services import setup as S
from thesis_studio.services.audit import last_change_id
from thesis_studio.services.common import NotFound, RuleViolation
from thesis_studio.services.decision import decision
from thesis_studio.services.framing import set_framing
from thesis_studio.services.papers import add_papers
from thesis_studio.services.scoring import propose_scores, review_score, set_score
from thesis_studio.services.settings import set_setting
from thesis_studio.services.topics import add_topic, set_gate_result, update_topic

PROFILE = {"student": "Sam Okoro", "degree": "MSc", "programme": "MSc Education", "university": "Example University",
           "supervisor": "Dr. Lee", "country": "NG", "field_pack": "ecology"}
# Weights at setup: novelty 20, publishability 15, supervisor_fit 15, phd_fit 10, edge 15, interest 15, impact 10.
KEYS = ("novelty", "publishability", "supervisor_fit", "phd_fit", "edge", "interest", "impact")
GATES = ("samples", "tests", "ethics", "timeline")


@pytest.fixture
def world(empty_db, me, claude):
    S.set_up(empty_db, me, profile=PROFILE, budget=5000)
    set_setting(empty_db, me, "topic_rules", {"require_promising_cell": False})
    add_papers(empty_db, claude, [
        {"title": "Homework load and reading in lower secondary schools", "doi": "10.5555/edu.1", "year": 2023,
         "authors": "Bello A, Tran K", "journal": "Test Journal of Education"},
        {"title": "A paper with an unsafe link", "url": "javascript:alert(1)", "year": 2020},
    ])
    return empty_db


def topic(db, me, title, values, *, ready=False, **fields):
    """A topic with your own scores for the criteria given; ready=True also settles everything else."""
    cell = db.execute("SELECT code FROM framework_cells ORDER BY id").fetchone()["code"]
    code = add_topic(db, me, {"cell": cell, "title": title, "cost_low_pkr": 100, "cost_high_pkr": 200, **fields})
    for k, v in values.items():
        set_score(db, me, code, {"criterion": k, "value": v, "justification": f"{title}: reason for {k}"})
    if ready:
        for check in GATES:
            set_gate_result(db, me, code, check, "pass", "Checked")
        set_framing(db, me, code, {
            "question_type": "spatial", "population": "Schools", "outcome": "Reading level",
            "outcome_measurement": "School records", "measure": "spatial_cluster", "design": "records_analysis",
            "unit": "record"})
    return code


def flat(value, **changes):
    return {**dict.fromkeys(KEYS, value), **changes}


def col(d, code):
    return next(t for t in d["topics"] if t["code"] == code)


def cell(d, code, key):
    return next(s for s in col(d, code)["scores"] if s["key"] == key)


def why(d, code):
    return next(w for w in d["why_not"] if w["code"] == code)


# ------------------------------------------------------------------ who gave it, and the papers
def test_who_gave_each_score(world, me, claude):
    code = topic(world, me, "Homework and reading", {"interest": 4})
    ev = {"rubric_anchor": 3, "justification": "Close work exists", "evidence": ["P-0001"]}
    propose_scores(world, claude, code, [{"criterion": k, "value": 3, **ev} for k in ("novelty", "impact", "edge")])
    review_score(world, me, code, "novelty", accept=True)
    set_score(world, me, code, {"criterion": "edge", "value": 2, "justification": "I know my own skills"})
    d = decision(world)
    assert cell(d, code, "interest")["given_by"] == "me"
    assert cell(d, code, "novelty")["given_by"] == "claude_accepted"
    assert cell(d, code, "impact")["given_by"] == "claude_unreviewed"
    assert cell(d, code, "edge")["given_by"] == "me"             # the student replaced Claude's score
    assert cell(d, code, "edge")["reason"] == "I know my own skills"


def test_papers_none_attached_and_unscored(world, me, claude):
    code = topic(world, me, "Homework and reading", {"interest": 4})
    propose_scores(world, claude, code, [{"criterion": "novelty", "value": 3, "rubric_anchor": 3,
                                          "justification": "x", "evidence": ["P-0001", "P-0002"]}])
    d = decision(world)
    assert cell(d, code, "novelty")["papers"] == ["P-0001", "P-0002"]
    assert cell(d, code, "interest")["papers"] == []
    un = cell(d, code, "impact")
    assert (un["value"], un["given_by"], un["reason"], un["papers"]) == (None, None, None, [])
    p = {x["code"]: x for x in d["papers"]}
    assert p["P-0001"]["link"] == "https://doi.org/10.5555/edu.1"
    assert p["P-0001"]["reference"] == ("Bello A, Tran K (2023). Homework load and reading in lower secondary schools. "
                                        "Test Journal of Education.")
    assert p["P-0002"]["link"] is None                           # never a javascript: link
    assert p["P-0002"]["reference"].startswith("Authors not recorded (2020).")


# ------------------------------------------------------------------ which topics, and which one leads
def test_starts_with_the_top_three_ranked_first(world, me):
    provisional = topic(world, me, "High score, checks still open", flat(5))
    ranked = topic(world, me, "Everything settled", flat(3), ready=True)
    low = topic(world, me, "Low score", flat(1, publishability=3, interest=3))
    topic(world, me, "Lowest score", flat(0, publishability=2, interest=2))
    d = decision(world)
    assert [t["code"] for t in d["topics"]] == [ranked, provisional, low]
    assert d["leader"] == ranked
    assert [t["standing"] for t in d["topics"]] == ["ranked", "provisional", "provisional"]
    w = why(d, provisional)
    assert "higher weighted score: 100.0 out of 100, against 60.0" in w["verdict"] and "still open" in w["verdict"]


def test_the_student_can_choose_the_topics(world, me):
    a, b = topic(world, me, "Topic one", flat(4)), topic(world, me, "Topic two", flat(3))
    c, e = topic(world, me, "Topic three", flat(2)), topic(world, me, "Topic four", flat(2.5))
    d = decision(world, [e, a.lower(), a])
    assert [t["code"] for t in d["topics"]] == [e, a] and d["leader"] == a
    with pytest.raises(RuleViolation, match="up to three"):
        decision(world, [a, b, c, e])
    with pytest.raises(NotFound):
        decision(world, ["T-999"])


def test_a_failed_check_never_leads(world, me):
    good = topic(world, me, "Can be done", flat(3))
    bad = topic(world, me, "Cannot be done", flat(5))
    set_gate_result(world, me, bad, "samples", "fail", "The archive is closed")
    d = decision(world, [bad, good])
    assert d["leader"] == good and col(d, bad)["standing"] == "not_ranked"
    w = why(d, bad)
    assert "failed a check" in w["verdict"]
    failed = [c for c in w["checks"] if c["result"] == "fail"]
    assert len(failed) == 1 and failed[0]["why"] == "The archive is closed"
    assert decision(world, [bad])["leader"] is None


def test_a_score_below_its_minimum_is_a_failed_check(world, me):
    topic(world, me, "Good enough", flat(3))
    low = topic(world, me, "No interest in it", flat(4, interest=1))
    assert any(c["result"] == "fail" and "below the minimum of 2" in c["why"] for c in why(decision(world), low)["checks"])


# ------------------------------------------------------------------ why not the others
def test_where_the_other_topic_lost_most(world, me):
    a = topic(world, me, "Leader", flat(4))
    b = topic(world, me, "Other", flat(4, novelty=2, impact=1, edge=3.5, phd_fit=3.5))
    w = why(decision(world), b)
    # novelty 20 x 2/5 = 8 points; impact 10 x 3/5 = 6; edge 15 x 0.5/5 = 1.5; phd_fit is the smallest, 1.
    assert [(x["label"].split()[0], x["points"]) for x in w["behind"]] == [("Novelty", 8.0), ("Impact", 6.0), ("Uses", 1.5)]
    first = w["behind"][0]
    assert first["text"] == f"2 out of 5, against 4 for {a}. That costs it 8.0 of 100 points."
    assert first["reason"] == "Other: reason for novelty" and first["given_by"] == "me"
    assert w["ahead"] == [] and "16.5 points behind" in w["verdict"]


def test_says_where_the_leader_is_behind(world, me):
    a = topic(world, me, "Leader", flat(4, interest=3))
    b = topic(world, me, "Other", flat(2, interest=5))
    w = why(decision(world), b)
    assert [x["label"] for x in w["ahead"]] == ["Your interest"]
    assert w["ahead"][0]["text"] == f"5 out of 5, against 3 for {a}. That gives it 6.0 of 100 points."


def test_close_and_level_topics_are_called_close(world, me):
    a = topic(world, me, "Leader", flat(4))
    close = topic(world, me, "Close", flat(4, impact=3))
    level = topic(world, me, "Level", flat(4))
    d = decision(world)
    assert d["leader"] == a
    assert "level" in why(d, level)["verdict"] and why(d, level)["close"]
    v = why(d, close)
    assert v["close"] and "It is close" in v["verdict"] and "one point" in v["verdict"]
    assert "close" in d["summary"].lower() and close in d["summary"] and level in d["summary"]


def test_missing_scores_are_too_early_to_call(world, me):
    a = topic(world, me, "Leader", flat(3))
    part = topic(world, me, "Half scored", {"novelty": 1, "edge": 1})
    none = topic(world, me, "Not scored", {})
    far = topic(world, me, "Cannot catch up", {k: 0.5 for k in KEYS if k != "impact"} | {"interest": 2, "publishability": 2})
    d = decision(world, [a, part, none])
    assert "too early to say" in why(d, part)["verdict"] and "7.0 to 72.0" in why(d, part)["verdict"]
    assert why(d, part)["missing"][:2] == ["Publishability (indexed journal)", "Supervisor fit (Dr. Lee)"]
    assert "Nothing is scored yet" in why(d, none)["verdict"]
    assert "whatever the missing scores turn out to be" in why(decision(world, [a, far]), far)["verdict"]
    assert not why(d, part)["close"]


def test_dropped_topics_keep_their_reason(world, me):
    a = topic(world, me, "Kept topic", flat(3))
    gone = topic(world, me, "Given up", flat(5))
    update_topic(world, me.with_(reason="The school board refused access"), gone, {"status": "dropped"})
    d = decision(world, [a, gone])
    assert [t["code"] for t in d["topics"]] == [a]               # listed apart, never as a column
    assert d["dropped"] == [{"code": gone, "title": "Given up", "reason": "The school board refused access"}]


def test_fewer_than_two_topics(world, me):
    d = decision(world)
    assert (d["topics"], d["leader"], d["why_not"]) == ([], None, []) and "No topics" in d["summary"]
    a = topic(world, me, "The only one", flat(3))
    d = decision(world)
    assert d["leader"] == a and d["why_not"] == [] and "nothing to compare" in d["summary"]
    render(d)


def test_the_summary_says_what_is_still_open(world, me, claude):
    a = topic(world, me, "Leader", {k: 4 for k in KEYS if k != "novelty"})
    propose_scores(world, claude, a, [{"criterion": "novelty", "value": 4, "rubric_anchor": 3, "justification": "x",
                                       "evidence": ["P-0001"]}])
    s = decision(world)["summary"]
    assert "1 of its scores came from Claude and has not been reviewed" in s and "checks are still open" in s


def test_reading_the_decision_writes_nothing(world, me):
    topic(world, me, "Leader", flat(3))
    before = (last_change_id(world), world.total_changes)
    render(decision(world))
    assert (last_change_id(world), world.total_changes) == before


# ------------------------------------------------------------------ checks nobody made
def test_a_blank_budget_is_shown_as_not_checked(empty_db, me):
    S.set_up(empty_db, me, profile=PROFILE)                      # no budget entered
    set_setting(empty_db, me, "topic_rules", {"require_promising_cell": False})
    a = topic(empty_db, me, "Everything settled", flat(4), ready=True)
    b = topic(empty_db, me, "Second topic", flat(3), ready=True)
    d = decision(empty_db)
    line = {"label": "Total cost fits the budget", "result": "not_checked",
            "why": "No budget is set, so cost is not checked."}
    assert col(d, a)["checks"] == [line] and col(d, b)["checks"] == [line]
    assert "still open" not in d["summary"]
    assert why(d, b)["checks"] == []                             # nobody checked it, so it is no reason against a topic
    html = render(d)
    assert "Every check is passed" not in html and "No budget is set, so cost is not checked." in html
    assert "Not checked:</span>" in html and "Not settled" not in html


def test_a_method_the_app_cannot_read_is_not_checked_rather_than_open(world, me):
    a = topic(world, me, "Everything settled", flat(4), ready=True)
    assert col(decision(world), a)["checks"] == [] and "Every check is passed" in render(decision(world))
    set_framing(world, me, a, {"population": "\u0633\u06a9\u0648\u0644"})
    d = decision(world)
    assert [(c["label"], c["result"]) for c in col(d, a)["checks"]] == [("The method can answer the question", "not_checked")]
    assert "still open" not in d["summary"] and col(d, a)["standing"] == "ranked"


# ------------------------------------------------------------------ the page for the supervisor
def test_page_holds_everything_and_escapes_text(world, me, claude):
    a = topic(world, me, "<script>alert('x')</script> & homework", flat(4), research_question="Does <b>homework</b> help?")
    b = topic(world, me, "Other topic", flat(2))
    propose_scores(world, claude, a, [{"criterion": "impact", "value": 3, "rubric_anchor": 3, "justification": "y",
                                       "evidence": ["P-0001", "P-0002"]}])
    review_score(world, me, a, "impact", accept=True)
    gone = topic(world, me, "Given up", {})
    update_topic(world, me.with_(reason="No <i>access</i>"), gone, {"status": "dropped"})
    html = render(decision(world))
    assert "<script" not in html and "&lt;script&gt;alert" in html
    assert "Does &lt;b&gt;homework&lt;/b&gt; help?" in html and "No &lt;i&gt;access&lt;/i&gt;" in html
    assert "javascript:" not in html
    for text in ("Sam Okoro", "Dr. Lee", "Why not the others", "Claude, accepted by the student", "The student",
                 "No paper attached", "Other topic: reason for novelty", b, "Not settled",
                 'href="https://doi.org/10.5555/edu.1"', "Bello A, Tran K (2023)."):
        assert text in html, text
    assert "The student&#39;s interest" in html and "Your interest" not in html      # the reader is the supervisor
    # Self-contained: nothing is fetched when the page opens.
    assert not re.search(r"<(link|img|iframe|script)\b|@import|url\(|\bsrc=", html)


def test_api_decision_and_export(world, me, tmp_path):
    a, b = topic(world, me, "Topic one", flat(4)), topic(world, me, "Topic two", flat(3))
    path = world.execute("PRAGMA database_list").fetchone()[2]
    app = create_app(path, token="t", thesis_dir=tmp_path, backup_dir=tmp_path / "bk", export_dir=tmp_path / "out")
    c = app.test_client()
    assert c.get("/api/decision/export").status_code == 401
    head = {"X-Studio-Token": "t"}
    d = c.get(f"/api/decision?codes={b},{a}", headers=head).get_json()
    assert [t["code"] for t in d["topics"]] == [b, a] and d["leader"] == a
    r = c.get(f"/api/decision/export?codes={b},{a}", headers=head)
    assert r.status_code == 200 and r.mimetype == "text/html"
    page = r.get_data(as_text=True)
    assert "Topic one" in page and "Topic two" in page and why(d, b)["verdict"] in page
    assert c.get("/api/decision?codes=T-001,T-002,T-003,T-004", headers=head).status_code == 422
    assert not (tmp_path / "out").exists()                       # the page is sent, not written to disk
