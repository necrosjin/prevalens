"""Snapshots for the off-site copy, and restoring the database from a backup or a snapshot.

The snapshot is the whole database as JSON, written deterministically (rows in id order, no timestamp
inside), so git stores only what changed from one day to the next and the file can be read by eye.
A restore always saves the current database first, then copies the restored data in with SQLite's
backup API.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from ..config import APP_NAME
from ..db import connect, open_database
from .backup import backup_database, verify_backup
from .export import user_tables


def snapshot(conn: sqlite3.Connection) -> dict:
    tables = {}
    for t in user_tables(conn):
        cur = conn.execute(f"SELECT * FROM {t} ORDER BY rowid")
        cols = [d[0] for d in cur.description]
        tables[t] = [dict(zip(cols, row)) for row in cur.fetchall()]
    return {"format": "thesis-studio-snapshot", "schema_version": conn.execute("PRAGMA user_version").fetchone()[0],
            "tables": tables}


def write_snapshot(conn: sqlite3.Connection, path: str | Path) -> dict:
    data = snapshot(conn)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return {t: len(rows) for t, rows in data["tables"].items()}


def build_from_snapshot(data: dict, target: str | Path) -> dict:
    """Creates a new database at ``target`` (which must not exist) from a snapshot. Returns row counts."""
    target = Path(target)
    if target.exists():
        raise FileExistsError(f"{target} already exists")
    if data.get("format") != "thesis-studio-snapshot":
        raise ValueError(f"Not a {APP_NAME} snapshot.")
    conn = open_database(target)          # current schema, empty tables
    try:
        known = set(user_tables(conn))
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("BEGIN IMMEDIATE")
        counts = {}
        for table, rows in data["tables"].items():
            if table not in known:
                continue
            conn.execute(f"DELETE FROM {table}")     # the snapshot replaces starter rows made on opening
            if not rows:
                continue
            cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
            use = [c for c in cols if c in rows[0]]
            sql = f"INSERT INTO {table} ({', '.join(use)}) VALUES ({', '.join('?' * len(use))})"
            conn.executemany(sql, [[r.get(c) for c in use] for r in rows])
            counts[table] = len(rows)
        conn.execute("COMMIT")
        conn.execute("PRAGMA foreign_keys = ON")
        problems = conn.execute("PRAGMA foreign_key_check").fetchall()
        if problems:
            raise ValueError(f"The snapshot has {len(problems)} broken references.")
        return counts
    finally:
        conn.close()


def replace_database(source: str | Path, live: str | Path, backup_dir: str | Path) -> dict:
    """Puts ``source`` (a verified backup) in place of the live database, after backing the live one up."""
    check = verify_backup(source)
    if not check["ok"]:
        raise ValueError(f"The backup failed its check ({check['integrity']}); nothing was changed.")
    live_conn = connect(live)
    try:
        saved = backup_database(live_conn, backup_dir, label="before-restore")
        src = sqlite3.connect(Path(source).resolve().as_uri() + "?mode=ro", uri=True)
        try:
            src.backup(live_conn)
        finally:
            src.close()
    finally:
        live_conn.close()
    return {"restored_from": str(source), "previous_saved_as": str(saved), "rows": check["rows"]}


def restore(source: str | Path, live: str | Path, backup_dir: str | Path) -> dict:
    """Restore from a .db backup or a .json snapshot (for example from the off-site repo)."""
    source = Path(source)
    if source.suffix.lower() == ".json":
        data = json.loads(source.read_text(encoding="utf-8"))
        staging = Path(backup_dir) / "restore-staging.db"
        for suffix in ("", "-wal", "-shm"):
            Path(str(staging) + suffix).unlink(missing_ok=True)
        try:
            build_from_snapshot(data, staging)
            return replace_database(staging, live, backup_dir)
        finally:
            for suffix in ("", "-wal", "-shm"):
                Path(str(staging) + suffix).unlink(missing_ok=True)
    return replace_database(source, live, backup_dir)
