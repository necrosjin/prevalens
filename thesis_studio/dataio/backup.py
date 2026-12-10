"""Database backups using SQLite's online backup API (safe while the app or MCP server is running)."""
from __future__ import annotations

import re
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

AUTO_PREFIX = "auto-"


def _safe_label(label: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", label).strip("-") or "backup"


def backup_database(conn: sqlite3.Connection, backup_dir: str | Path, label: str = "manual") -> Path:
    """Copy the live database to ``backup_dir`` and return the new file's path."""
    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    target = backup_dir / f"thesis_studio_{stamp}_{_safe_label(label)}.db"
    n = 1
    while target.exists():
        n += 1
        target = backup_dir / f"thesis_studio_{stamp}_{_safe_label(label)}_{n}.db"
    dest = sqlite3.connect(target)
    try:
        conn.backup(dest)
    finally:
        dest.close()
    return target


def auto_backup(conn: sqlite3.Connection, backup_dir: str | Path, keep: int = 14) -> Path | None:
    """At most one automatic backup per day, then thinned on a sliding scale (see prune_auto).

    Manual and pre-migration backups are never deleted.
    """
    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    day = datetime.now().strftime("%Y-%m-%d")
    target = backup_dir / f"{AUTO_PREFIX}{day}.db"
    made = None
    if not target.exists():
        dest = sqlite3.connect(target)
        try:
            conn.backup(dest)
        finally:
            dest.close()
        made = target
    prune_auto(backup_dir, daily=keep)
    return made


_AUTO_NAME = re.compile(r"^auto-(\d{4})-(\d{2})-(\d{2})\.db$")


def prune_auto(backup_dir: str | Path, *, daily: int = 14, weekly: int = 8, monthly: int = 12,
               today: date | None = None) -> list[Path]:
    """Keeps the newest ``daily`` automatic backups, plus the newest one in each of the last ``weekly``
    weeks and each of the last ``monthly`` months. Deletes the other automatic backups and returns them.
    Only files named auto-YYYY-MM-DD.db are ever touched."""
    today = today or date.today()
    dated: list[tuple[date, Path]] = []
    for p in Path(backup_dir).glob("auto-*.db"):
        m = _AUTO_NAME.match(p.name)
        if m:
            try:
                dated.append((date(int(m.group(1)), int(m.group(2)), int(m.group(3))), p))
            except ValueError:
                continue
    dated.sort(reverse=True)
    keep: set[Path] = {p for _, p in dated[:daily]}
    week_start = today - timedelta(days=today.weekday())
    weeks = {week_start - timedelta(weeks=i) for i in range(weekly)}
    months = set()
    y, mth = today.year, today.month
    for _ in range(monthly):
        months.add((y, mth))
        y, mth = (y, mth - 1) if mth > 1 else (y - 1, 12)
    seen_weeks: set[date] = set()
    seen_months: set[tuple[int, int]] = set()
    for d, p in dated:                      # newest first, so the first per period is kept
        wk = d - timedelta(days=d.weekday())
        if wk in weeks and wk not in seen_weeks:
            seen_weeks.add(wk)
            keep.add(p)
        if (d.year, d.month) in months and (d.year, d.month) not in seen_months:
            seen_months.add((d.year, d.month))
            keep.add(p)
    removed = [p for _, p in dated if p not in keep]
    for p in removed:
        p.unlink()
    return removed


KEY_TABLES = ("papers", "topics", "scores", "searches", "framework_cells", "decisions", "change_log")


def verify_backup(path: str | Path) -> dict:
    """Opens a backup read-only and checks it: SQLite integrity check plus row counts of the key tables."""
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True)
    except sqlite3.Error as e:
        return {"ok": False, "integrity": f"cannot open: {e}", "rows": {}}
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        rows = {t: conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in KEY_TABLES if t in names}
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        ok = integrity == "ok" and "change_log" in rows
        return {"ok": ok, "integrity": integrity, "rows": rows, "schema_version": version,
                "size_bytes": Path(path).stat().st_size}
    except sqlite3.Error as e:
        return {"ok": False, "integrity": f"error: {e}", "rows": {}}
    finally:
        conn.close()
