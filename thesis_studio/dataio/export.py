"""One-click exports: the whole database as one JSON file, or one CSV per table (Excel-friendly)."""
from __future__ import annotations

import csv
import json
import sqlite3
from datetime import datetime
from pathlib import Path

from ..services.common import now_iso


def user_tables(conn: sqlite3.Connection) -> list[str]:
    return [r[0] for r in conn.execute(
        """SELECT name FROM sqlite_master WHERE type = 'table'
           AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'papers_fts%' ORDER BY name""")]


def _stamp() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H%M%S")


def export_json(conn: sqlite3.Connection, out_dir: str | Path) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = {"exported_at": now_iso(), "schema_version": conn.execute("PRAGMA user_version").fetchone()[0],
            "tables": {t: [dict(r) for r in conn.execute(f"SELECT * FROM {t}")] for t in user_tables(conn)}}
    path = out_dir / f"thesis_studio_{_stamp()}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def export_csv(conn: sqlite3.Connection, out_dir: str | Path) -> Path:
    folder = Path(out_dir) / f"thesis_studio_csv_{_stamp()}"
    folder.mkdir(parents=True, exist_ok=True)
    for table in user_tables(conn):
        cur = conn.execute(f"SELECT * FROM {table}")
        cols = [d[0] for d in cur.description]
        with open(folder / f"{table}.csv", "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh)
            w.writerow(cols)
            w.writerows(cur.fetchall())
    return folder
