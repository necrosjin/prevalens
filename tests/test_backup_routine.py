"""The backup routine: retention, verification, snapshots, restore, and the off-site push (to a local
stand-in for GitHub, so tests never touch the real repository)."""
import json
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest

from conftest import HUB_ORIGINAL
from thesis_studio.dataio import routine
from thesis_studio.dataio.backup import backup_database, prune_auto, verify_backup
from thesis_studio.dataio.hub_import import import_hub
from thesis_studio.dataio.restore import build_from_snapshot, restore, snapshot
from thesis_studio.db import connect, open_database
from thesis_studio.services.papers import add_papers, find_papers
from thesis_studio.services.records import add_decision


def git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def live(tmp_path, claude):
    path = tmp_path / "live.db"
    conn = open_database(path)
    import_hub(conn, HUB_ORIGINAL)
    add_papers(conn, claude, [{"title": "Brucella in buffaloes of Punjab", "doi": "10.5555/bk.1", "abstract": "Spatial risk"}])
    conn.close()
    return path


@pytest.fixture
def offsite(tmp_path):
    """A bare repository standing in for GitHub, and a clone of it where the routine works."""
    remote = tmp_path / "remote.git"
    git("init", "-q", "--bare", "-b", "main", str(remote))
    clone = tmp_path / "backups" / "offsite"
    git("clone", "-q", str(remote), str(clone))
    git("checkout", "-q", "-b", "main", cwd=clone)
    (clone / "README.md").write_text("snapshots\n", encoding="utf-8")
    git("add", "README.md", cwd=clone)
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "start", cwd=clone)
    git("push", "-q", "-u", "origin", "main", cwd=clone)
    git("config", "user.name", "Test", cwd=clone)
    git("config", "user.email", "test@example.com", cwd=clone)
    return remote, clone


# ------------------------------------------------------------------ retention
def _touch(folder: Path, d: date) -> None:
    (folder / f"auto-{d.isoformat()}.db").write_bytes(b"x")


def test_retention_daily_weekly_monthly(tmp_path):
    today = date(2026, 11, 28)
    for i in range(400):                       # a daily backup for over a year
        _touch(tmp_path, today - timedelta(days=i))
    (tmp_path / "thesis_studio_2026-01-01_manual.db").write_bytes(b"x")     # never touched
    (tmp_path / "auto-notadate.db").write_bytes(b"x")                       # never touched
    prune_auto(tmp_path, today=today)
    kept = sorted(p.name[5:15] for p in tmp_path.glob("auto-????-??-??.db"))
    dates = [date.fromisoformat(k) for k in kept]
    assert len([d for d in dates if (today - d).days < 14]) == 14             # every day of the last two weeks
    assert all((today - d).days < 366 for d in dates)                         # nothing older than a year
    months = {(d.year, d.month) for d in dates}
    assert len(months) == 12                                                  # one per month for 12 months
    assert len(kept) <= 14 + 8 + 12
    assert (tmp_path / "thesis_studio_2026-01-01_manual.db").exists() and (tmp_path / "auto-notadate.db").exists()


def test_retention_is_idempotent(tmp_path):
    today = date(2026, 11, 28)
    for i in range(60):
        _touch(tmp_path, today - timedelta(days=i))
    prune_auto(tmp_path, today=today)
    before = sorted(p.name for p in tmp_path.iterdir())
    assert prune_auto(tmp_path, today=today) == []
    assert sorted(p.name for p in tmp_path.iterdir()) == before


# ------------------------------------------------------------------ verification and restore
def test_verify_good_and_bad_backups(live, tmp_path):
    conn = connect(live)
    good = backup_database(conn, tmp_path / "bk")
    conn.close()
    v = verify_backup(good)
    assert v["ok"] and v["integrity"] == "ok" and v["rows"]["papers"] == 1 and v["rows"]["framework_cells"] == 21
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"this is not a database at all" * 100)
    assert not verify_backup(bad)["ok"]


def test_snapshot_round_trip(live, tmp_path):
    conn = connect(live)
    a = snapshot(conn)
    assert snapshot(conn) == a                         # deterministic
    conn.close()
    counts = build_from_snapshot(a, tmp_path / "rebuilt.db")
    assert counts["framework_cells"] == 21 and counts["papers"] == 1
    rebuilt = connect(tmp_path / "rebuilt.db")
    assert snapshot(rebuilt) == a                      # identical content
    assert [p["code"] for p in find_papers(rebuilt, text="buffaloes")] == ["P-0001"]   # search index rebuilt
    rebuilt.close()
    with pytest.raises(FileExistsError):
        build_from_snapshot(a, tmp_path / "rebuilt.db")


def test_restore_from_json_and_db(live, tmp_path, me):
    conn = connect(live)
    snap = tmp_path / "snap.json"
    snap.write_text(json.dumps(snapshot(conn)), encoding="utf-8")
    good_db = backup_database(conn, tmp_path / "bk", label="good")
    add_decision(conn, me, "A decision made after the backup")
    n_after = conn.execute("SELECT count(*) FROM decisions").fetchone()[0]
    conn.close()

    r = restore(snap, live, tmp_path / "bk")
    conn = connect(live)
    assert conn.execute("SELECT count(*) FROM decisions").fetchone()[0] == n_after - 1
    conn.close()
    saved = connect(r["previous_saved_as"])                 # the state before the restore was kept
    assert saved.execute("SELECT count(*) FROM decisions").fetchone()[0] == n_after
    saved.close()
    assert not list((tmp_path / "bk").glob("restore-staging*"))

    restore(good_db, live, tmp_path / "bk")
    assert verify_backup(live)["rows"]["papers"] == 1


def test_restore_refuses_a_broken_backup(live, tmp_path):
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"\0" * 4096)
    with pytest.raises(ValueError):
        restore(bad, live, tmp_path / "bk")
    assert verify_backup(live)["ok"]                        # nothing was changed


# ------------------------------------------------------------------ the routine
def test_routine_with_offsite_push(live, tmp_path, offsite, me):
    remote, clone = offsite
    s = routine.run(live, tmp_path / "backups", clone)
    assert s["ok"], s
    names = [x["step"] for x in s["steps"]]
    assert names == ["local backup", "verify", "retention", "off-site (GitHub)"]
    assert "committed, pushed" in s["steps"][3]["detail"]
    pushed = json.loads(git("--git-dir", str(remote), "show", "main:thesis_studio_data.json"))
    assert len(pushed["tables"]["framework_cells"]) == 21
    assert routine.last_status(tmp_path / "backups")["ok"]

    again = routine.run(live, tmp_path / "backups", clone)
    assert again["ok"] and again["steps"][0]["detail"] == "already made today"
    assert again["steps"][3]["detail"] == "unchanged, already on GitHub"

    conn = connect(live)
    add_decision(conn, me, "Something new")
    conn.close()
    third = routine.run(live, tmp_path / "backups", clone)
    assert "committed, pushed" in third["steps"][3]["detail"]
    assert int(git("--git-dir", str(remote), "rev-list", "--count", "main")) == 3      # start + 2 snapshots


def test_routine_catches_up_a_failed_push(live, tmp_path, offsite):
    remote, clone = offsite
    s = routine.run(live, tmp_path / "backups", clone, push=False)
    assert s["steps"][3]["detail"] == "committed"
    later = routine.run(live, tmp_path / "backups", clone)
    assert "pushed" in later["steps"][3]["detail"]
    assert git("--git-dir", str(remote), "rev-parse", "main") == git("rev-parse", "HEAD", cwd=clone)


def test_offsite_is_optional(live, tmp_path):
    s = routine.run(live, tmp_path / "backups", tmp_path / "no-clone-here")
    assert s["ok"]
    by = {x["step"]: x for x in s["steps"]}
    assert by["off-site (GitHub)"]["skipped"] and "Not set up (optional)" in by["off-site (GitHub)"]["detail"]


def test_routine_reports_problems_without_stopping(live, tmp_path):
    broken = tmp_path / "broken-clone"
    (broken / ".git").mkdir(parents=True)          # looks like a clone, but git cannot use it
    s = routine.run(live, tmp_path / "backups", broken)
    assert not s["ok"]
    by = {x["step"]: x for x in s["steps"]}
    assert by["local backup"]["ok"] and by["verify"]["ok"] and by["retention"]["ok"]
    assert not by["off-site (GitHub)"]["ok"]


def test_api_backup_status(tmp_path, live, thesis_dir):
    from thesis_studio.api import create_app
    app = create_app(live, token="t", thesis_dir=thesis_dir, backup_dir=tmp_path / "bk", export_dir=tmp_path / "ex")
    c = app.test_client()
    c.environ_base["HTTP_X_STUDIO_TOKEN"] = "t"
    assert c.get("/api/data/backup-status").get_json()["last"] is None
    r = c.post("/api/data/backup-routine").get_json()
    assert r["steps"][0]["ok"] and r["ok"]                   # off-site not set up: skipped, not a failure
    assert c.get("/api/data/backup-status").get_json()["last"]["at"] == r["at"]
