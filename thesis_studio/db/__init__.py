"""Opening the Prevalens database: connect, migrate (with a backup first)."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from .connection import connect, write_tx
from .migrate import current_version, latest_version
from .migrate import migrate as run_migrations  # not "migrate": that would hide the submodule

__all__ = ["connect", "write_tx", "open_database", "run_migrations", "current_version", "latest_version"]


def open_database(path: str | Path, backup_dir: str | Path | None = None) -> sqlite3.Connection:
    """Connect and bring the schema up to date.

    When ``backup_dir`` is given, a database that already holds data is backed up
    before any migration runs.
    """
    conn = connect(path)
    backup = None
    if backup_dir is not None:
        from ..dataio.backup import backup_database

        def backup(label: str) -> None:
            backup_database(conn, backup_dir, label=label)

    run_migrations(conn, backup=backup)
    from ..services.profile import ensure_profile
    ensure_profile(conn)                        # databases made before profiles existed
    from ..services.upgrades import run_all
    run_all(conn)                               # one-off upgrades that need the change log
    from ..services.lenses import seed_lenses   # starter lens items for the profile's field pack, once
    seed_lenses(conn)
    return conn
