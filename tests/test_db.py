"""Database plumbing: migrations, transactions, backups, the folder guard, records."""
import json
import sqlite3

import pytest

from thesis_studio import config
from thesis_studio.dataio.backup import auto_backup, backup_database
from thesis_studio.db import connect, open_database, write_tx
from thesis_studio.db import migrate as migrate_module
from thesis_studio.db.migrate import current_version, latest_version, migrate
from thesis_studio.research import packs
from thesis_studio.services.audit import describe, history, last_change_id
from thesis_studio.services.records import (add_decision, add_open_question, list_open_questions,
                                            resolve_open_question, update_open_question)
from thesis_studio.services.searches import list_searches, log_search
from thesis_studio.services.papers import add_papers
from thesis_studio.services.common import RuleViolation
from thesis_studio.services.setup import set_up


def test_fresh_database_is_fully_migrated(empty_db):
    assert current_version(empty_db) == latest_version() == 9
    assert empty_db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert empty_db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert migrate(empty_db) == []


def test_backup_taken_before_migrating_existing_data(tmp_path):
    conn = connect(tmp_path / "old.db")
    conn.execute("CREATE TABLE legacy (x)")
    calls = []
    migrate(conn, backup=calls.append)
    assert calls == ["before-migration-0001"]


def test_failed_migration_rolls_back(tmp_path, monkeypatch):
    mig = tmp_path / "migrations"
    mig.mkdir()
    (mig / "0001_ok.sql").write_text("CREATE TABLE a (x);", encoding="utf-8")
    (mig / "0002_broken.sql").write_text("CREATE TABLE b (x); THIS IS NOT SQL;", encoding="utf-8")
    monkeypatch.setattr(migrate_module, "MIGRATIONS_DIR", mig)
    conn = connect(tmp_path / "m.db")
    with pytest.raises(sqlite3.Error):
        migrate(conn)
    assert current_version(conn) == 1
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "a" in tables and "b" not in tables
    assert not conn.in_transaction


def test_write_tx_rolls_back_and_nests(empty_db):
    empty_db.execute("CREATE TABLE t (x)")
    with pytest.raises(ZeroDivisionError):
        with write_tx(empty_db):
            empty_db.execute("INSERT INTO t VALUES (1)")
            with write_tx(empty_db):           # joins the outer transaction
                empty_db.execute("INSERT INTO t VALUES (2)")
            1 / 0
    assert empty_db.execute("SELECT count(*) FROM t").fetchone()[0] == 0


def test_two_connections_share_the_file(tmp_path, me):
    """The app and the MCP server are separate processes on one file."""
    path = tmp_path / "shared.db"
    a = open_database(path)
    from thesis_studio.dataio.hub_import import import_hub
    from conftest import HUB_ORIGINAL
    import_hub(a, HUB_ORIGINAL)
    b = connect(path)
    before = last_change_id(b)
    add_decision(a, me, "Decided something in the app")
    assert last_change_id(b) == before + 1


def test_backups(db, tmp_path):
    path = backup_database(db, tmp_path / "bk", label="manual test")
    check = sqlite3.connect(path)
    assert check.execute("SELECT count(*) FROM framework_cells").fetchone()[0] == 21
    check.close()
    folder = tmp_path / "auto"
    folder.mkdir()
    for day in range(1, 20):
        f = folder / f"auto-2000-01-{day:02d}.db"     # always older than today's backup
        f.write_bytes(b"")
    made = auto_backup(db, folder, keep=14)
    assert made is not None and made.exists()
    assert auto_backup(db, folder, keep=14) is None           # once a day
    autos = sorted(p.name for p in folder.glob("auto-*.db"))
    assert len(autos) == 14 and made.name in autos


def test_folder_guard():
    with pytest.raises(config.OutsideAllowedFolder):
        config.assert_writable(config.ALLOWED_ROOT.parent / "some-other-folder" / "x.txt")
    assert config.assert_writable(config.DB_PATH)


def test_records(db, me, claude):
    code = add_decision(db, claude, "Use OpenAlex counts for the disease map", rationale="Free API")
    assert code.startswith("D-")
    qid = add_open_question(db, claude, "Does the university lab run qPCR for Coxiella?", owner="You")
    assert qid == 17                                          # continues after the hub's 6–16
    update_open_question(db, me, qid, status="later")
    resolve_open_question(db, me, qid, "Yes, at the molecular lab")
    q = next(q for q in list_open_questions(db) if q["id"] == qid)
    assert q["status"] == "done" and q["answer"]
    with pytest.raises(RuleViolation):
        add_open_question(db, me, "   ")


def test_search_log(db, claude):
    add_papers(db, claude, [{"title": "CCHF seroprevalence in Balochistan livestock"}])
    code = log_search(db, claude, {"tool": "PubMed", "query": "CCHF Pakistan livestock", "hits": 40, "relevant": 6,
                                   "purpose": "Cell VECT-S volume", "cell": "VECT-S", "result_papers": ["P-0001"]})
    s = list_searches(db)[0]
    assert s["code"] == code == "S-001" and s["papers_linked"] == 1 and s["cell"] == "VECT-S"
    assert history(db, entity="search", entity_id=code)[0]["source"] == "PubMed"
    with pytest.raises(RuleViolation):
        log_search(db, claude, {"tool": "PubMed", "query": "x", "hits": 3, "relevant": 9})


@pytest.mark.parametrize("key", packs.PACK_KEYS)
def test_recent_activity_after_setup_reads_like_a_person(empty_db, me, key):
    set_up(empty_db, me, profile={"student": "Sam Price", "degree": "MSc", "country": "GB", "field_pack": key,
                                    "programme": "History"})
    said = {h["text"] for h in history(empty_db)}
    assert "set up the app" in said and said <= {"set up the app", "added the starter items to Topic lenses"}


@pytest.mark.parametrize("entity, entity_id, action, said", [
    ("topic", "T-001", "create", "added topic T-001"),
    ("opportunity", "O-001", "archive", "archived opportunity O-001"),
    ("sample_plan", "T-001", "delete", "removed sample plan T-001"),
    ("setting", "research_rules", "update", "updated setting research rules"),
    ("score", "T-001:supervisor_fit", "create", "scored T-001 on supervisor fit"),
    ("gate_result", "T-001:ethics", "update", "set the ethics check of T-001"),
    ("evidence_link", "P-0001->T-001", "link", "linked P-0001 to T-001"),
    ("evidence_link", "P-0001->T-001", "unlink", "unlinked P-0001 from T-001"),
    ("lens_evidence", "P-0001,P-0002->CR-01", "link", "linked P-0001, P-0002 to CR-01"),
    ("opportunity_topic", "O-001:T-001", "link", "linked O-001 to T-001"),
    ("comparison", "T-001~T-002", "create", "compared T-001 and T-002"),
])
def test_a_change_in_plain_words(entity, entity_id, action, said):
    assert describe({"entity": entity, "entity_id": entity_id, "action": action, "after": None}) == said


def test_changing_the_field_names_the_new_one():
    assert describe({"entity": "score", "entity_id": "T-001:edge", "action": "update", "after": None},
                    {"edge": "Uses your skills"}) == 'scored T-001 on "Uses your skills"'
    assert describe({"entity": "setup", "entity_id": "general", "action": "update",
                     "after": {"field_pack": "general", "field": "Another subject"}}) == 'changed the field to "Another subject"'


def test_edit_decisions_and_meetings(db, me, claude):
    from thesis_studio.services.records import add_meeting, update_decision, update_meeting
    code = add_decision(db, me, "Use OpenAlx", rationale="free")
    d = update_decision(db, me, code, decision="Use OpenAlex for publication counts")
    assert d["decision"] == "Use OpenAlex for publication counts"
    assert history(db, entity="decision", entity_id=code)[0]["before"] == {"decision": "Use OpenAlx"}
    with pytest.raises(RuleViolation):
        update_decision(db, claude, code, decision="Something else")
    mid = add_meeting(db, me, "2026-12-01", "First meeting")
    m = update_meeting(db, me, mid, notes="Talked about brucellosis", action_items="Send topic list")
    assert m["notes"] == "Talked about brucellosis"
    with pytest.raises(RuleViolation):
        update_meeting(db, me, mid, title="  ")


def test_archived_topics_and_papers_leave_the_lists(promising, me, claude):
    from thesis_studio.services.cards import list_topics
    from thesis_studio.services.papers import find_papers, update_paper
    from thesis_studio.services.topics import add_topic, update_topic
    code = add_topic(promising, claude, {"cell": "GI-I", "title": "Topic to archive later"})
    add_papers(promising, claude, [{"title": "Paper to archive later"}])
    with pytest.raises(RuleViolation):
        update_topic(promising, claude, code, {"archived": True})
    update_topic(promising, me, code, {"archived": True})
    update_paper(promising, me, "P-0001", archived=True)
    assert list_topics(promising) == [] and len(list_topics(promising, include_archived=True)) == 1
    assert find_papers(promising) == [] and len(find_papers(promising, include_archived=True)) == 1
    update_topic(promising, me, code, {"archived": False})
    assert len(list_topics(promising)) == 1


# ------------------------------------------------------------------ migration 0005: human disease map
def _as_before_0005(db):
    """The hub database as it was before migration 0005 ran on it (the fixture has the old map)."""
    db.execute("PRAGMA user_version = 4")
    return db


def _apply_0005(db) -> list[int]:
    """Apply migration 0005 alone, the way the runner applies each file (later migrations are already in)."""
    from pathlib import Path
    sql = (Path(__file__).resolve().parent.parent / "thesis_studio/db/migrations/0005_human_disease_map.sql").read_text(encoding="utf-8")
    db.executescript("BEGIN IMMEDIATE;\n" + sql + "\nPRAGMA user_version = 5;\nCOMMIT;")
    return [5]


def test_migration_0005_rewords_the_disease_map_and_destroys_nothing(promising, me):
    db = promising                                         # GI-I and VECT-I promising, so a topic can exist
    from thesis_studio.db import run_migrations
    from thesis_studio.services.framework import get_framework, update_cell
    from thesis_studio.services.topics import add_topic
    update_cell(db, me.with_(reason="checked before the migration"), "GI-S", status="verified",
                burden_note="kept note", summary="kept summary")
    T = add_topic(db, me, {"title": "Kept topic", "cell": "VECT-I"})
    before = {r["code"]: dict(r) for r in db.execute("SELECT * FROM framework_cells")}
    topics_before = [dict(r) for r in db.execute("SELECT * FROM topics")]
    log_before = db.execute("SELECT count(*) FROM change_log").fetchone()[0]

    assert _apply_0005(_as_before_0005(db)) == [5]
    systems = [(r["code"], r["name"]) for r in db.execute("SELECT code, name FROM body_systems ORDER BY sort_order")]
    assert systems == [("RESP", "Respiratory"), ("GI", "Gastrointestinal and foodborne"),
                       ("BBV", "Blood-borne and systemic"), ("VECT", "Vector-borne"), ("NEURO", "Neurological"),
                       ("REPRO", "Reproductive"), ("SKIN", "Skin"), ("AMR", "AMR (cross-cutting)")]
    after = {r["code"]: dict(r) for r in db.execute("SELECT * FROM framework_cells")}
    assert len(after) == 24 and {"BBV-S", "BBV-I", "BBV-L"} <= set(after)
    assert all(after[c]["status"] == "to_verify" for c in ("BBV-S", "BBV-I", "BBV-L"))
    for code, old in before.items():                     # only the examples change
        assert {k: v for k, v in after[code].items() if k != "examples"} == {k: v for k, v in old.items() if k != "examples"}
    assert after["GI-S"]["status"] == "verified" and after["GI-S"]["burden_note"] == "kept note"
    assert after["RESP-S"]["examples"].startswith("Pulmonary TB including MDR and XDR-TB")
    assert not any(c["status"] == "promising" for c in after.values() if before.get(c["code"], {}).get("status") != "promising")
    assert [dict(r) for r in db.execute("SELECT * FROM topics")] == topics_before
    log = db.execute("SELECT * FROM change_log ORDER BY id DESC LIMIT 1").fetchone()
    assert db.execute("SELECT count(*) FROM change_log").fetchone()[0] == log_before + 1
    old = json.loads(log["before"])
    assert old["examples"]["GI-S"] == before["GI-S"]["examples"] and len(old["examples"]) == 21
    assert get_framework(db)["map"]["name"] == "Disease map" and T


def test_migration_0005_is_idempotent_and_leaves_other_maps_alone(db, tmp_path, me):
    from pathlib import Path
    from thesis_studio.db import open_database, run_migrations
    from thesis_studio.services import setup
    _apply_0005(_as_before_0005(db))
    snap = lambda c: ([tuple(r) for r in c.execute("SELECT * FROM body_systems ORDER BY id")],
                      [tuple(r) for r in c.execute("SELECT * FROM framework_cells ORDER BY id")],
                      c.execute("SELECT count(*) FROM change_log").fetchone()[0])
    first = snap(db)
    sql = (Path(__file__).resolve().parent.parent / "thesis_studio/db/migrations/0005_human_disease_map.sql").read_text(encoding="utf-8")
    db.executescript("BEGIN IMMEDIATE;\n" + sql + "\nCOMMIT;")
    assert snap(db) == first                              # a second run changes nothing, logs nothing
    other_db = open_database(tmp_path / "microbiology.db")
    setup.set_up(other_db, me, profile={"student": "X", "degree": "MSc", "country": "KE", "field_pack": "microbiology"})
    other = snap(other_db)
    _apply_0005(_as_before_0005(other_db))
    assert snap(other_db) == other                        # another field's map is untouched
    other_db.close()
