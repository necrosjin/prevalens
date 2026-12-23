"""The five questions at first run: what they set, the starting weights, the finish date, and reading well with no name."""
from datetime import date

import pytest

from test_general import rank_topics
from test_mcp import Session
from thesis_studio.dataio.decision_page import render
from thesis_studio.db import open_database
from thesis_studio.mcp_server import instructions
from thesis_studio.ranking.gate import months_left, timeline_check
from thesis_studio.services import profile as prof
from thesis_studio.services import ranking
from thesis_studio.services import setup as S
from thesis_studio.services.cards import get_topic, list_topics
from thesis_studio.services.common import RuleViolation
from thesis_studio.services.decision import decision
from thesis_studio.services.scoring import set_score
from thesis_studio.services.settings import active_weight_set, get_criteria, get_gate_checks, get_setting, update_criterion
from thesis_studio.services.topics import add_topic, get_topic_row, set_gate_result, update_topic

HISTORY = {"field_pack": "general", "programme": "History", "degree": "Bachelor's", "country": "GB"}
FAR = f"{date.today().year + 3}-06"             # years away, so no test depends on today's date
TOPICS = [("Dockworkers' letters and the strike of 1889", "How did dockworkers explain the strike?"),
          ("Allotments and rationing in wartime Leeds", "Who was given an allotment, and why?"),
          ("Local newspapers and the first women councillors", "How did local papers describe them?")]


def timeline(conn, code):
    from thesis_studio.services.topics import gate_status
    return next(c for c in gate_status(conn, get_topic_row(conn, code))["checks"] if c["key"] == "timeline")


# ------------------------------------------------------------------ what setup needs
def test_subject_degree_and_country_are_enough(empty_db, me):
    for gone, what in (("field_pack", "subject"), ("degree", "degree"), ("country", "country"), ("programme", "subject")):
        with pytest.raises(RuleViolation, match=what):
            S.set_up(empty_db, me, profile={**HISTORY, gone: ""})
    S.set_up(empty_db, me, profile=HISTORY)
    p = prof.get_profile(empty_db)
    assert (p["student"], p["currency"], p["finish_by"], p["studies"]) == ("", "GBP", "", "Bachelor's, History")
    assert get_setting(empty_db, "budget")["amount_pkr"] is None


def test_other_fields_do_not_need_the_subject_typed(empty_db, me):
    S.set_up(empty_db, me, profile={**HISTORY, "field_pack": "health", "programme": "", "degree": "Master's"})
    assert prof.get_profile(empty_db)["studies"] == "Master's"


@pytest.mark.parametrize("degree, programme, shown", [
    ("M.Phil", "M.Phil Epidemiology", "M.Phil Epidemiology"), ("Other", "BA History", "BA History"), ("", "", ""),
    ("PhD", "Education", "PhD, Education"), ("Other", "", "")])
def test_degree_and_subject_read_as_one(db, me, degree, programme, shown):
    assert prof.save_profile(db, me, {"degree": degree, "programme": programme})["studies"] == shown
    assert "studies" not in get_setting(db, "profile")


# ------------------------------------------------------------------ starting weights
@pytest.mark.parametrize("degree, expected", [
    ("Bachelor's", [15, 0, 20, 0, 20, 25, 20]), ("PhD", [30, 20, 15, 10, 10, 10, 5]),
    ("Master's", [20, 15, 15, 10, 15, 15, 10]), ("M.Phil", [20, 15, 15, 10, 15, 15, 10]), ("BS", [20, 15, 15, 10, 15, 15, 10])])
def test_the_degree_sets_the_starting_weights_once(empty_db, me, degree, expected):
    S.set_up(empty_db, me, profile={**HISTORY, "degree": degree})
    ws = active_weight_set(empty_db)
    keys = ["novelty", "publishability", "supervisor_fit", "phd_fit", "edge", "interest", "impact"]
    assert [ws["weights"][k] for k in keys] == expected and sum(expected) == 100 and ws["status"] == "proposed"
    prof.save_profile(empty_db, me, {"degree": "PhD" if degree != "PhD" else "Master's"})
    assert active_weight_set(empty_db) == ws


def test_a_criterion_with_no_weight_never_holds_a_topic_back(empty_db, me):
    S.set_up(empty_db, me, profile=HISTORY)
    update_criterion(empty_db, me, "publishability", floor=2)
    codes = rank_topics(empty_db, me, TOPICS)
    empty_db.execute("DELETE FROM scores WHERE criterion_key IN ('publishability', 'phd_fit')")
    set_score(empty_db, me, codes[0], {"criterion": "publishability", "value": 0, "justification": "It will not be published"})
    r = ranking.compute(empty_db)
    assert [x["code"] for x in r["ranked"]] == codes and not r["provisional"] and not r["not_ranked"]
    assert r["final_three"]["ready"]
    assert not any("Publishab" in risk for p in r["final_three"]["report"] for risk in p["risks"])
    for row in list_topics(empty_db):
        assert (row["scored"], row["criteria"]) == (5, 5) and row["point_score"] is not None
    assert get_topic(empty_db, codes[1])["scores"]["missing"] == []
    d = decision(empty_db)
    assert all(t["missing"] == [] and (t["scored"], t["criteria"]) == (5, 5) for t in d["topics"])
    assert not any("below the minimum" in c["why"] for t in d["topics"] for c in t["checks"])
    page = render(d)
    assert "Not scored yet" not in page and "No score needed" in page


# ------------------------------------------------------------------ the finish date
@pytest.mark.parametrize("today, left", [
    (date(2026, 12, 24), 10), (date(2026, 12, 1), 11), (date(2027, 10, 1), 1), (date(2027, 10, 2), 0), (date(2028, 1, 5), 0)])
def test_months_left_counts_whole_months_to_the_end_of_the_finish_month(today, left):
    assert months_left("2027-10", today) == left


def test_the_time_check_compares_the_topic_with_the_months_left():
    today = date(2026, 12, 24)
    assert timeline_check(10, "2027-10", today) == ("pass", "Needs 10 months; 10 left until the end of October 2027.")
    assert timeline_check(12, "2027-10", today) == ("fail", "Needs 12 months; 10 left until the end of October 2027.")
    result, why = timeline_check(None, "2027-10", today)
    assert result == "unknown" and "Add how many months" in why
    assert timeline_check(1, "2026-10", today) == ("fail", "Needs 1 month; the finish date, October 2026, has passed.")


def test_with_a_finish_date_nobody_sets_the_time_check_by_hand(empty_db, me, claude):
    S.set_up(empty_db, me, profile={**HISTORY, "finish_by": FAR})
    code = add_topic(empty_db, me, {"title": TOPICS[0][0]})
    assert (timeline(empty_db, code)["result"], timeline(empty_db, code)["mode"]) == ("unknown", "computed")
    for who in (me, claude):
        with pytest.raises(RuleViolation, match="finish date"):
            set_gate_result(empty_db, who, code, "timeline", "pass", "It will fit")
    update_topic(empty_db, claude, code, {"duration_months": 6})
    assert timeline(empty_db, code)["result"] == "pass"
    update_topic(empty_db, me, code, {"duration_months": 600})
    assert timeline(empty_db, code)["result"] == "fail"
    assert any("Needs 600 months" in c["why"] for t in decision(empty_db)["topics"] for c in t["checks"])
    assert ranking.compute(empty_db)["not_ranked"][0]["code"] == code
    with pytest.raises(RuleViolation, match="cost"):
        set_gate_result(empty_db, me, code, "budget", "pass", "x")


def test_without_a_finish_date_the_time_check_is_judged_as_before(promising, me, claude):
    """promising is a database from before the finish date existed: its profile has no such value."""
    assert "finish_by" not in get_setting(promising, "profile") or not get_setting(promising, "profile")["finish_by"]
    code = add_topic(promising, claude, {"title": "Typhoid in market towns", "cell": "GI-I", "duration_months": 600})
    empty = {"label": "One student can finish it within the period", "mode": "judged", "result": None, "justification": None,
             "evidence": None, "set_by": None, "set_at": None}
    before = timeline(promising, code)
    assert {k: v for k, v in before.items() if k not in ("key", "label")} == {k: v for k, v in empty.items() if k != "label"}
    set_gate_result(promising, claude, code, "timeline", "pass", "Six months of sampling is enough.")
    judged = timeline(promising, code)
    assert (judged["result"], judged["mode"], judged["set_by"]) == ("pass", "judged", "claude")
    # A date takes over, and taking it away brings the judged answer back.
    prof.save_profile(promising, me, {"finish_by": FAR})
    assert timeline(promising, code)["result"] == "fail"
    assert next(g for g in get_gate_checks(promising) if g["key"] == "timeline")["mode"] == "computed"
    prof.save_profile(promising, me, {"finish_by": ""})
    assert timeline(promising, code) == judged


def test_the_finish_date_is_checked_and_kept(empty_db, me):
    for bad in ("soon", "2027-13", "2027", "2027-06-01", "2020-01"):
        with pytest.raises(RuleViolation, match="finish date"):
            S.set_up(empty_db, me, profile={**HISTORY, "finish_by": bad})
    S.set_up(empty_db, me, profile={**HISTORY, "field_pack": "health", "finish_by": FAR})
    S.change_field(empty_db, me, "general")
    assert prof.get_profile(empty_db)["finish_by"] == FAR
    # A date that passes while the app is in use does not stop the student saving something else.
    empty_db.execute("UPDATE settings SET value = replace(value, ?, '2020-01') WHERE key = 'profile'", (FAR,))
    assert prof.save_profile(empty_db, me, {"supervisor": "Dr. Lee"})["finish_by"] == "2020-01"


# ------------------------------------------------------------------ what the student can already use
def test_a_long_answer_stays_out_of_the_criterion_label(empty_db, me):
    S.set_up(empty_db, me, profile={**HISTORY, "skills": "I read Latin.\nThe county archive,\n  a school I work in  "})
    assert prof.get_profile(empty_db)["skills"] == "I read Latin. The county archive; a school I work in"
    edge = next(c for c in get_criteria(empty_db) if c["key"] == "edge")
    assert edge["label"] == "Uses your skills" and "county archive" in edge["description"]


# ------------------------------------------------------------------ Claude, and no name
def test_claude_cannot_set_up_or_change_the_profile(tmp_path, me, claude):
    conn = open_database(tmp_path / "new.db")
    with pytest.raises(RuleViolation):
        S.set_up(conn, claude, profile=HISTORY)
    S.set_up(conn, me, profile={**HISTORY, "finish_by": FAR})
    with pytest.raises(RuleViolation):
        prof.save_profile(conn, claude, {"finish_by": ""})
    code = add_topic(conn, me, {"title": TOPICS[0][0]})
    conn.close()
    mcp = Session(tmp_path / "new.db")
    assert not [t.name for t in mcp.tools() if "profile" in t.name or "setup" in t.name or t.name == "set_settings"]
    said = mcp.error("set_gate_result", {"topic": code, "check": "timeline", "result": "pass", "justification": "It will fit"})
    assert "finish date" in said and "duration_months" in said


def test_claude_is_told_the_subject_and_reads_well_without_a_name(tmp_path, me):
    for key, extra in (("general", {}), ("health", {"programme": "", "degree": "Master's"})):
        path = tmp_path / f"{key}.db"
        conn = open_database(path)
        S.set_up(conn, me, profile={**HISTORY, "field_pack": key, "finish_by": FAR, **extra})
        conn.close()
        text = instructions(path)
        assert "holds the student's thesis topic" in text and "Another subject" not in text
        assert ". the student" not in text and "for not named yet" not in text
        assert "duration_months" in text and "weight 0" in text
        assert ("(Bachelor's, History; supervisor not named yet). Field: History." in text) == (key == "general")
        assert ("(Master's; supervisor not named yet). Field: Epidemiology and health." in text) == (key == "health")


def test_the_supervisor_page_reads_well_without_a_name(empty_db, me):
    S.set_up(empty_db, me, profile=HISTORY)
    rank_topics(empty_db, me, TOPICS)
    assert '<p class="muted">Bachelor&#39;s, History\n' in render(decision(empty_db))
