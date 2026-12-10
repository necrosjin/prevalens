"""A fresh install: a new database has the app's vocabulary and no one's personal records, and new data
goes to the user-data folder, never into the app's own folder."""
from __future__ import annotations

import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from thesis_studio import config
from thesis_studio.services import setup as S
from thesis_studio.services.settings import get_setting

STUDIO = Path(__file__).resolve().parent.parent

# Tables that hold a student's own work. A new database, before and after setup, has none of it.
PERSONAL_TABLES = (
    "topics", "papers", "searches", "search_results", "novelty_checks", "open_questions", "decisions", "scores",
    "score_evidence", "gate_results", "cost_items", "topic_outputs", "topic_framing", "topic_lens_items",
    "evidence_links", "lens_item_papers", "sources", "source_links", "gap_metrics", "field_scans",
    "research_gaps", "paper_appraisals", "paper_extractions", "opportunities", "opportunity_topics",
    "ranking_runs", "comparisons", "meetings", "notes",
)
# The vocabulary every student starts with.
VOCABULARY_TABLES = ("tiers", "body_systems", "framework_cells", "lenses", "lens_items", "criteria",
                     "criterion_weights", "weight_sets", "gate_checks", "phases", "settings")

EXAMPLE = {"student": "Test Student", "degree": "MSc", "programme": "MSc Microbiology", "university": "Test University",
           "supervisor": "Dr. Test", "country": "DE", "field_pack": "microbiology"}

# Words from the example hub and the tests' other databases; none may reach a new database.
OTHER_DATABASES = ("Example Student", "Example Supervisor", "Example University", "Pakistan", "PKR", "Punjab")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def _count(conn, table: str) -> int:
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def _dump(conn) -> str:
    return "\n".join(conn.iterdump())


def test_new_database_has_no_personal_records(empty_db):
    for table in PERSONAL_TABLES:
        assert _count(empty_db, table) == 0, table


def test_set_up_gives_vocabulary_and_no_personal_records(empty_db, me):
    S.set_up(empty_db, me, profile=EXAMPLE)
    for table in VOCABULARY_TABLES:
        assert _count(empty_db, table) > 0, table
    for table in PERSONAL_TABLES:
        assert _count(empty_db, table) == 0, table
    dump = _dump(empty_db)
    for word in OTHER_DATABASES:
        assert word not in dump, word
    assert not EMAIL.search(dump), EMAIL.search(dump)            # no contact email is ever shipped


def test_supervisor_fit_follows_the_profile(empty_db, me):
    S.set_up(empty_db, me, profile=EXAMPLE)
    labels = {r["key"]: r["label"] for r in empty_db.execute("SELECT key, label FROM criteria")}
    assert labels["supervisor_fit"] == "Supervisor fit (Dr. Test)"


def test_supervisor_fit_is_neutral_without_a_supervisor(empty_db, me):
    S.set_up(empty_db, me, profile={**EXAMPLE, "supervisor": ""})
    labels = {r["key"]: r["label"] for r in empty_db.execute("SELECT key, label FROM criteria")}
    assert labels["supervisor_fit"] == "Supervisor fit"


def test_contact_email_is_never_shipped(empty_db, me, monkeypatch):
    from thesis_studio.services import seed
    assert seed.DEFAULT_SETTINGS["openalex"]["email"] is None
    assert seed.DEFAULT_SETTINGS["budget"]["amount_pkr"] is None
    S.set_up(empty_db, me, profile=EXAMPLE)                  # left blank at setup
    assert get_setting(empty_db, "openalex")["email"] is None
    monkeypatch.delenv("PREVALENS_CONTACT_EMAIL", raising=False)
    assert config.contact_email(None) is None
    monkeypatch.setenv("PREVALENS_CONTACT_EMAIL", "me@example.org")
    assert config.contact_email(None) == "me@example.org"
    assert config.contact_email("saved@example.org") == "saved@example.org"


@pytest.mark.parametrize("platform, env, expected", [
    ("win32", {"APPDATA": "C:/Users/x/AppData/Roaming"}, Path("C:/Users/x/AppData/Roaming/Prevalens")),
    ("linux", {"XDG_DATA_HOME": "/home/x/.data"}, Path("/home/x/.data/Prevalens")),
])
def test_user_data_folder(monkeypatch, platform, env, expected):
    monkeypatch.setattr(sys, "platform", platform)
    for k in ("APPDATA", "XDG_DATA_HOME"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    assert config.user_data_dir() == expected


def test_user_data_folder_on_macos(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    assert config.user_data_dir() == Path.home() / "Library" / "Application Support" / "Prevalens"


def test_init_makes_an_empty_database_where_the_override_points(tmp_path):
    data = tmp_path / "prevalens-data"
    env = {**os.environ, "THESIS_STUDIO_DATA": str(data), "PYTHONPATH": str(STUDIO)}
    for k in ("THESIS_STUDIO_DB", "THESIS_STUDIO_BACKUPS", "THESIS_STUDIO_HUB", "THESIS_STUDIO_EXPORTS",
              "THESIS_STUDIO_PAPERS", "THESIS_STUDIO_ALLOWED_ROOT", "PREVALENS_DATA_PAGE"):
        env.pop(k, None)
    where = subprocess.run([sys.executable, "-c", "from thesis_studio import config; "
                            "print(config.LEGACY, config.DB_PATH, config.HUB_JSON.exists(), config.PRIVATE_EDITION, sep='|')"],
                           env=env, capture_output=True, text=True, cwd=str(STUDIO), check=True).stdout.strip()
    legacy, db_path, hub, private = where.split("|")
    assert legacy == "False" and Path(db_path) == data / "thesis_studio.db" and hub == "False"
    assert private == "False"                         # the published app has no Data and backups page
    out = subprocess.run([sys.executable, "-m", "thesis_studio", "init"], env=env, capture_output=True, text=True,
                         cwd=str(STUDIO))
    assert out.returncode == 0, out.stderr
    assert "New database" in out.stdout
    conn = sqlite3.connect(data / "thesis_studio.db")
    try:
        for table in PERSONAL_TABLES:
            assert _count(conn, table) == 0, table
        assert _count(conn, "settings") == 0          # set up in the app, on first run
    finally:
        conn.close()
