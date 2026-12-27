"""Ranking three topics or fewer. Each of them is always in the top 3, so that must never be shown as a result."""
import json
from pathlib import Path

import pytest

from test_general import KEYS, general
from test_mcp import Session
from test_ranking_engine import by_code, params, topic
from thesis_studio.db import open_database
from thesis_studio.mcp_server import instructions
from thesis_studio.ranking.ahp import judge
from thesis_studio.ranking.engine import rank
from thesis_studio.services import ranking
from thesis_studio.services.scoring import set_score
from thesis_studio.services.settings import get_gate_checks
from thesis_studio.services.topics import add_topic, set_gate_result

PAGES = Path(__file__).parent.parent / "desktop" / "src" / "pages"
CHOICE = {"safe", "ambitious", "balanced"}


def few(n, **kw):
    """n topics, T-001 the strongest, close enough for the order to be uncertain."""
    return [topic(f"T-{i:03d}", 4.1 - 0.1 * i, **kw) for i in range(1, n + 1)]


def ranked_topics(conn, me, n, start=0):
    """Topics that differ only on one criterion, so one change of a score can turn the order round."""
    codes = []
    for i in range(start, n):
        code = add_topic(conn, me, {"title": f"Topic number {i + 1} on reading in schools", "research_question": "What helps?"})
        for c in get_gate_checks(conn):
            if c["mode"] == "judged":
                set_gate_result(conn, me, code, c["key"], "pass", "I checked this")
        for k in KEYS:
            set_score(conn, me, code, {"criterion": k, "value": 4 - 0.5 * i * (k == "edge"), "justification": "My own reading so far"})
        codes.append(code)
    return codes


# ------------------------------------------------------------------ the engine
@pytest.mark.parametrize("n", [2, 3])
def test_few_topics_are_ranked_by_their_chance_of_coming_first(n):
    r = rank(few(n), params())
    assert r["params"]["top_k"] == 1
    chances = [x["p_top"] for x in r["ranked"]]
    assert sum(chances) == pytest.approx(1.0) and chances == sorted(chances, reverse=True)      # exactly one is first
    assert chances == [x["p_first"] for x in r["ranked"]] and chances[-1] < 0.5
    assert {t["effect"] for t in r["tipping"]["T-001"]} == {"leaves the top"}
    assert {t["effect"] for t in r["tipping"]["T-002"]} == {"enters the top"}


def test_one_topic_has_no_chance_to_show():
    r = rank(few(1), params())
    row = r["ranked"][0]
    assert row["position"] == 1 and row["p_top"] is None and row["p_first"] is None and r["tipping"] == {"T-001": []}


@pytest.mark.parametrize("n", [4, 6])
def test_more_than_three_topics_keep_the_chance_of_the_top_three(n):
    r = rank(few(n), params())
    assert r["params"]["top_k"] == 3 and sum(x["p_top"] for x in r["ranked"]) == pytest.approx(3.0)


def test_three_finalists_are_shown_in_order_and_not_called_a_choice():
    ts = few(3)
    ts[2] = topic("T-003", 3, route="data", sample_availability="easy", duration_months=1)       # weakest, lowest risk
    r = rank(ts, params())
    f = r["final_three"]
    assert f["ready"] and [(p["slot"], p["code"]) for p in f["picks"]] == [
        ("first", "T-001"), ("second", "T-002"), ("third", "T-003")]
    assert f["notes"][0] == ("You have three ranked topics, so all three are shown, highest combined score first. "
                             "Add more topics to compare.")
    prefs = {("T-001", "T-002"): -2, ("T-001", "T-003"): 0, ("T-002", "T-003"): 2}
    assert rank(ts, params(), prefs)["final_three"]["picks"][0]["code"] == "T-002"              # the combined score decides


def test_three_finalists_among_more_ranked_topics():
    ts = few(3) + [topic("T-004", 2.5, reviewed=False), topic("T-005", 2, reviewed=False)]
    r = rank(ts, params())
    assert r["params"]["top_k"] == 3 and [p["slot"] for p in r["final_three"]["picks"]] == ["first", "second", "third"]
    assert r["final_three"]["notes"][0] == ("Only three topics are finalists, so all three are shown, highest combined score "
                                            "first. Review the scores of T-004, T-005 to compare more.")


@pytest.mark.parametrize("n", [4, 6])
def test_four_finalists_are_a_choice_shown_strongest_first(n):
    ts = few(n - 2) + [topic(f"T-{i:03d}", 3, route="data", sample_availability="easy", duration_months=1)
                       for i in (n - 1, n)]                                     # the safe pick is one of the weakest
    f = rank(ts, params())["final_three"]
    combined = [p["combined"] for p in f["picks"]]
    assert {p["slot"] for p in f["picks"]} == CHOICE and combined == sorted(combined, reverse=True)
    assert not any("all three are shown" in x for x in f["notes"])


def test_one_pair_has_no_consistency():
    two = judge(["A", "B"], {("A", "B"): 2})
    assert two["complete"] and two["priorities"]["A"] > two["priorities"]["B"]
    assert two["cr"] is None and two["consistent"] is None
    three = judge(["A", "B", "C"], {("A", "B"): 1, ("B", "C"): 1, ("A", "C"): 2})
    assert three["cr"] is not None and three["consistent"] is True


# ------------------------------------------------------------------ the report and saved rankings
def test_the_report_of_three_topics_never_speaks_of_the_top_three(empty_db, me):
    codes = ranked_topics(general(empty_db, me), me, 3)
    r = ranking.compute(empty_db)
    report = r["final_three"]["report"]
    assert [(p["slot_label"], p["code"]) for p in report] == list(zip(("First", "Second", "Third"), codes))
    assert "top 3" not in str(r["final_three"])
    assert all("In first place in " in p["standing"] for p in report)
    assert report[0]["what_would_change_it"][0].startswith("Drops out of first place if ")
    assert report[1]["what_would_change_it"][0].startswith("Moves into first place if ")
    assert not any("simulated" in w or "head-to-head" in w for p in report for w in p["why"])       # only strong points there


def test_the_report_of_six_topics_still_speaks_of_the_top_three(empty_db, me):
    ranked_topics(general(empty_db, me), me, 6)
    report = ranking.compute(empty_db)["final_three"]["report"]
    assert {p["slot"] for p in report} == CHOICE and all("In the top 3 in " in p["standing"] for p in report)
    assert "first place" not in str(report)


def test_a_saved_ranking_says_what_its_order_was(empty_db, me):
    """Rankings saved before this rule were ordered by the chance of the top 3, whatever the number of topics."""
    conn = general(empty_db, me)
    codes = ranked_topics(conn, me, 3)
    new = ranking.save_snapshot(conn, me, "New")
    row = dict(conn.execute("SELECT * FROM ranking_runs WHERE id = ?", (new["id"],)).fetchone())
    results = json.loads(row["results"])
    for p, slot in zip(results["final_three"]["picks"], ("balanced", "ambitious", "safe")):
        p["slot"] = slot
    for label, old in (("Old", {**json.loads(row["params"]), "top_k": 3}), ("Older", {"runs": 10_000})):
        conn.execute("""INSERT INTO ranking_runs (run_at, weight_set_id, label, params, inputs_hash, results, created_by)
                        VALUES (?, ?, ?, ?, ?, ?, ?)""", (row["run_at"], row["weight_set_id"], label, json.dumps(old), "x",
                                                          json.dumps(results), "me"))
    saved = {s["label"]: s for s in ranking.list_snapshots(conn)}
    assert {k: s["top_k"] for k, s in saved.items()} == {"New": 1, "Old": 3, "Older": 3}
    assert all(s["top"] == codes and s["final_three"] == codes for s in saved.values())


def test_the_same_key_never_stands_for_the_old_and_the_new_numbers(empty_db, me, monkeypatch):
    """A saved ranking is identified by its inputs. Three topics give other numbers than before, six give the same."""
    conn = general(empty_db, me)
    ranked_topics(conn, me, 3)
    seen = []
    real = ranking.dumps
    monkeypatch.setattr(ranking, "dumps", lambda x: seen.append(x) or real(x))
    ranking._compute(conn, report=False)
    assert "top_k=1" in seen[0]["params"]
    ranked_topics(conn, me, 6, start=3)
    ranking._compute(conn, report=False)
    assert seen[-1]["params"] == repr(ranking.params_from_settings(conn))


# ------------------------------------------------------------------ what Claude is told
@pytest.mark.parametrize("n, place", [(1, None), (2, "first place"), (3, "first place"), (4, "the top 3"), (6, "the top 3")])
def test_claude_is_told_what_the_chance_is_of(tmp_path, me, n, place):
    path = tmp_path / "studio.db"
    conn = general(open_database(path), me)
    ranked_topics(conn, me, n)
    conn.close()
    mcp = Session(path)
    ranks, sens, final = mcp.ok("get_rankings"), mcp.ok("run_sensitivity"), mcp.ok("get_final_three")
    for answer, rows in ((ranks, ranks["ranked"]), (sens, sens["topics"])):
        assert answer["chance_of"] == place
        chances = [x["chance"] for x in rows]
        assert chances == [None] if n == 1 else sum(chances) == pytest.approx(1 if n < 4 else 3, abs=0.01)
    if n < 4:
        assert "top 3" not in str((ranks, sens, final)) and "top_3" not in str((ranks, sens, final))
    slots = [p["slot"] for p in final["report"]]
    assert slots == ([] if n < 3 else ["first", "second", "third"]) if n < 4 else set(slots) == CHOICE


def test_claude_is_told_the_rule(tmp_path, me):
    path = tmp_path / "studio.db"
    general(open_database(path), me).close()
    about = {t.name: " ".join(t.description.split()) for t in Session(path).tools()}
    for text in (about["get_rankings"], about["run_sensitivity"], " ".join(instructions(path).split())):
        assert "first place when two or three topics are ranked" in text
    for text in (about["get_final_three"], " ".join(instructions(path).split())):
        assert "nothing was chosen" in text


# ------------------------------------------------------------------ the pages
@pytest.mark.parametrize("page", ["Ranking.tsx", "Dashboard.tsx"])
def test_the_pages_read_the_number_and_do_not_type_it(page):
    text = (PAGES / page).read_text(encoding="utf-8").lower()
    assert "chance of top 3" not in text and "staying in the top 3" not in text and "why it won" not in text
