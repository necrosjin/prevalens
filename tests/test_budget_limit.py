"""The budget limit choice (migration 0007): "No budget limit applies" leaves the budget check out of the gate."""
from __future__ import annotations

import json

import pytest

from thesis_studio.db.migrate import migrate
from thesis_studio.services.common import RuleViolation
from thesis_studio.services.settings import budget, set_setting, validate_setting
from thesis_studio.services.topics import add_topic, gate_status, get_topic_row, set_cost_breakdown, set_gate_result

MIGRATION = __import__("pathlib").Path(__file__).resolve().parent.parent / "thesis_studio" / "db" / "migrations" / "0007_budget_limit_choice.sql"


def _as_before_0007(conn, value: dict) -> None:
    """Put a budget back the way it was stored before migration 0007, and the schema version with it."""
    conn.execute("UPDATE settings SET value = ? WHERE key = 'budget'", (json.dumps(value),))
    for column in ("aim", "method"):                      # migration 0008 adds them again
        conn.execute(f"ALTER TABLE papers DROP COLUMN {column}")
    conn.execute("PRAGMA user_version = 6")
    conn.commit()


def test_a_zero_budget_becomes_no_limit(db):
    _as_before_0007(db, {"amount_pkr": 0.0, "provisional": False, "note": "Old note"})
    assert migrate(db) == [7, 8, 9]
    b = budget(db)
    assert b["applies"] is False and b["amount_pkr"] is None and b["note"] == "Old note"
    log = db.execute("SELECT * FROM change_log WHERE tool = 'migration 0007'").fetchall()
    assert len(log) == 1 and log[0]["actor"] == "system"
    assert json.loads(log[0]["before"])["value"]["amount_pkr"] == 0
    assert json.loads(log[0]["after"])["value"]["applies"] is False


def test_other_budgets_keep_their_limit(db):
    _as_before_0007(db, {"amount_pkr": 150000, "provisional": True, "note": None})
    migrate(db)
    b = budget(db)
    assert b["applies"] is True and b["amount_pkr"] == 150000
    assert not db.execute("SELECT 1 FROM change_log WHERE tool = 'migration 0007'").fetchone()


def test_running_the_migration_twice_changes_nothing(db):
    _as_before_0007(db, {"amount_pkr": 0.0, "provisional": False})
    migrate(db)
    first = db.execute("SELECT value FROM settings WHERE key = 'budget'").fetchone()[0]
    db.executescript(MIGRATION.read_text(encoding="utf-8"))
    assert db.execute("SELECT value FROM settings WHERE key = 'budget'").fetchone()[0] == first
    assert db.execute("SELECT count(*) FROM change_log WHERE tool = 'migration 0007'").fetchone()[0] == 1


def test_a_blank_amount_is_not_zero():
    assert validate_setting("budget", {"amount_pkr": "", "provisional": True})["amount_pkr"] is None
    assert validate_setting("budget", {"amount_pkr": None})["applies"] is True


def _topic_with_judged_checks_passed(db, me, claude):
    code = add_topic(db, claude, {"cell": "GI-I", "title": "Salmonella in poultry meat"})
    for check in ("samples", "tests", "ethics", "timeline"):
        set_gate_result(db, me, code, check, "pass", "Checked")
    set_cost_breakdown(db, me, code, [{"category": "tests", "description": "PCR", "quantity": 100,
                                       "unit_cost_low_pkr": 5000, "unit_cost_high_pkr": 6000}])
    return code


def test_no_limit_leaves_the_budget_check_out_of_the_gate(promising, me, claude):
    code = _topic_with_judged_checks_passed(promising, me, claude)
    with_limit = gate_status(promising, get_topic_row(promising, code))
    assert "budget" in [c["key"] for c in with_limit["checks"]]
    assert with_limit["overall"] == "pending"              # 500k-600k over a provisional 150k ceiling: unknown
    set_setting(promising, me, "budget", {"applies": False, "amount_pkr": None, "provisional": False})
    no_limit = gate_status(promising, get_topic_row(promising, code))
    assert "budget" not in [c["key"] for c in no_limit["checks"]]    # not pass, not unknown: not there at all
    assert no_limit["overall"] == "pass"
    assert get_topic_row(promising, code) is not None                 # the cost lines are still recorded
    assert promising.execute("SELECT count(*) FROM cost_items").fetchone()[0] == 1


def test_claude_cannot_change_the_budget(db, claude):
    with pytest.raises(RuleViolation):
        set_setting(db, claude, "budget", {"applies": False})
