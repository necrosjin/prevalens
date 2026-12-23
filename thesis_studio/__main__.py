"""Command line for the app.

    python -m thesis_studio init          create the database and import hub_data.json (first run)
    python -m thesis_studio status        phase, counts and what needs attention
    python -m thesis_studio export-hub    rewrite data/hub_data.json and Thesis Hub.html from the database
    python -m thesis_studio export        JSON and CSV exports into studio/exports
    python -m thesis_studio backup        a manual backup into studio/data/backups
    python -m thesis_studio backup --routine   the daily routine (local, verify, thin, off-site push)
    python -m thesis_studio backup-status      how the last routine went
    python -m thesis_studio restore FILE       restore from a .db backup or the off-site .json snapshot
    python -m thesis_studio history       the latest changes (who, when, what)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import config
from .dataio.backup import auto_backup, backup_database
from .dataio import routine
from .dataio.export import export_csv, export_json
from .dataio.hub_export import export_hub
from .dataio.hub_import import import_hub, is_empty
from .db import open_database
from .services.audit import history
from .services.cards import get_status
from .services.common import StudioError


def _open():
    config.assert_writable(config.DB_PATH)
    return open_database(config.DB_PATH, backup_dir=config.BACKUP_DIR)


def cmd_init(args) -> None:
    conn = _open()
    hub = Path(args.hub) if args.hub else config.HUB_JSON
    if is_empty(conn) and not hub.exists():
        print("New database: open the desktop app to set it up (your name, country and field).")
    elif is_empty(conn):
        counts = import_hub(conn, hub)
        print("Imported hub_data.json:", ", ".join(f"{k} {v}" for k, v in counts.items()))
        print("Run 'python -m thesis_studio export-hub' to have the database rewrite the hub.")
    else:
        print("Database already set up:", config.DB_PATH)
    made = auto_backup(conn, config.BACKUP_DIR, keep=config.AUTO_BACKUPS_TO_KEEP)
    if made:
        print("Automatic backup:", made)


def cmd_status(args) -> None:
    print(json.dumps(get_status(_open()), indent=2, ensure_ascii=False))


def cmd_export_hub(args) -> None:
    for p in (config.HUB_JSON, config.HUB_HTML):
        config.assert_writable(p)
    result = export_hub(_open(), config.HUB_DIR, force=True)
    for p in result["written"]:
        print("Wrote", p)
    if result["backup_of_original"]:
        print("Original hub data kept at", result["backup_of_original"])


def cmd_export(args) -> None:
    config.assert_writable(config.EXPORT_DIR)
    conn = _open()
    print("JSON:", export_json(conn, config.EXPORT_DIR))
    print("CSV: ", export_csv(conn, config.EXPORT_DIR))


def cmd_backup(args) -> None:
    config.assert_writable(config.BACKUP_DIR)
    if args.routine:
        _open().close()   # migrate first if needed
        status = routine.run(config.DB_PATH, config.BACKUP_DIR, config.OFFSITE_REPO, push=not args.no_push)
        _print_status(status)
        if not status["ok"]:
            raise SystemExit(1)
        return
    print("Backup:", backup_database(_open(), config.BACKUP_DIR, label=args.label))


def _print_status(status: dict | None) -> None:
    if not status:
        print("The backup routine has not run yet.")
        return
    print(f"Backup routine {status['at']}: {'OK' if status['ok'] else 'PROBLEM'}")
    for s in status["steps"]:
        print(f"  {'ok ' if s['ok'] else 'FAIL'} {s['step']}: {s.get('detail', '')}")


def cmd_backup_status(args) -> None:
    _print_status(routine.last_status(config.BACKUP_DIR))


def cmd_restore(args) -> None:
    """Restore from a .db backup or a .json snapshot. The current database is backed up first."""
    from .dataio.restore import restore
    config.assert_writable(config.DB_PATH)
    if not args.yes:
        print(f"Close {config.APP_NAME} first, and quit Claude so the research chat is not writing.")
        print(f"This replaces the data in {config.DB_PATH} with {args.source}.")
        print("The current data is saved to data\\backups first. Run again with --yes to go ahead.")
        return
    result = restore(args.source, config.DB_PATH, config.BACKUP_DIR)
    print("Restored from", result["restored_from"])
    print("Previous data saved as", result["previous_saved_as"])
    print("Rows:", ", ".join(f"{k} {v}" for k, v in result["rows"].items()))


def cmd_history(args) -> None:
    for h in reversed(history(_open(), entity=args.entity, entity_id=args.id, limit=args.limit)):
        what = h["after"] if h["after"] is not None else h["before"]
        print(f"{h['at']}  {h['actor']:<7} {h['channel']:<6} {h['action']:<7} {h['entity']} {h['entity_id']}"
              f"{'  [' + h['source'] + ']' if h['source'] else ''}")
        if args.verbose:
            print("    ", json.dumps(what, ensure_ascii=False)[:300])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="thesis_studio", description=f"{config.APP_NAME} command line")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init", help="create the database and import hub_data.json")
    p.add_argument("--hub", help="path to hub_data.json (default: Thesis/data/hub_data.json)")
    p.set_defaults(func=cmd_init)
    sub.add_parser("status", help="dashboard summary").set_defaults(func=cmd_status)
    sub.add_parser("export-hub", help="rewrite hub_data.json and Thesis Hub.html").set_defaults(func=cmd_export_hub)
    sub.add_parser("export", help="JSON and CSV exports").set_defaults(func=cmd_export)
    p = sub.add_parser("backup", help="manual backup, or --routine for the full daily routine")
    p.add_argument("--label", default="manual")
    p.add_argument("--routine", action="store_true", help="local backup, verify, thin old backups, off-site push")
    p.add_argument("--no-push", action="store_true", help="with --routine: commit the snapshot but do not push")
    p.set_defaults(func=cmd_backup)
    sub.add_parser("backup-status", help="result of the last backup routine").set_defaults(func=cmd_backup_status)
    p = sub.add_parser("restore", help="restore from a .db backup or the off-site .json snapshot")
    p.add_argument("source")
    p.add_argument("--yes", action="store_true", help="really replace the current data (it is backed up first)")
    p.set_defaults(func=cmd_restore)
    p = sub.add_parser("history", help="latest changes")
    p.add_argument("--entity")
    p.add_argument("--id")
    p.add_argument("--limit", type=int, default=30)
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(func=cmd_history)
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles default to cp1252
    try:
        args.func(args)
    except StudioError as e:
        print("Error:", e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
