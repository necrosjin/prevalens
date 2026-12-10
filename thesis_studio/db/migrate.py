"""Numbered SQL migrations tracked with ``PRAGMA user_version``.

Files are named ``NNNN_description.sql``. Before migrating a database that already
holds data, a backup is taken so a failed or unwanted migration can be undone.
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Callable

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
_NAME = re.compile(r"^(\d{4})_[\w-]+\.sql$")


def available_migrations() -> list[tuple[int, Path]]:
    found = []
    for p in MIGRATIONS_DIR.glob("*.sql"):
        m = _NAME.match(p.name)
        if m:
            found.append((int(m.group(1)), p))
    found.sort()
    numbers = [n for n, _ in found]
    if numbers != list(range(1, len(numbers) + 1)):
        raise RuntimeError(f"Migrations must be numbered 1..N without gaps, found {numbers}")
    return found


def current_version(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def latest_version() -> int:
    migrations = available_migrations()
    return migrations[-1][0] if migrations else 0


def migrate(conn: sqlite3.Connection, backup: Callable[[str], object] | None = None) -> list[int]:
    """Apply pending migrations in order. Returns the numbers applied.

    ``backup(label)`` is called once before the first migration when the database
    already has tables (so a brand-new file is not backed up pointlessly).
    """
    version = current_version(conn)
    pending = [(n, p) for n, p in available_migrations() if n > version]
    if not pending:
        return []
    has_tables = conn.execute(
        "SELECT count(*) FROM sqlite_master WHERE type = 'table'").fetchone()[0] > 0
    if backup is not None and has_tables:
        backup(f"before-migration-{pending[0][0]:04d}")
    applied = []
    for number, path in pending:
        sql = path.read_text(encoding="utf-8")
        # executescript commits anything pending first; wrap each file in its own transaction.
        try:
            conn.executescript(f"BEGIN IMMEDIATE;\n{sql}\nPRAGMA user_version = {number};\nCOMMIT;")
        except sqlite3.Error:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        applied.append(number)
    return applied
