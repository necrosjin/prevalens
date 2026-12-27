"""The backend process the desktop app starts.

    python -m thesis_studio.server                (Electron passes the token in THESIS_STUDIO_TOKEN)
    python -m thesis_studio.server --port 8765 --dev-token dev   (for UI development in a browser)

Prints ``THESIS_STUDIO_READY <port>`` once it is listening. Exits when Electron closes its
stdin (so it never outlives the window), or when the app calls /api/shutdown, which first
rewrites Thesis Hub.html from the database.
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
import threading
from logging.handlers import RotatingFileHandler

from werkzeug.serving import make_server

from . import config
from .api import create_app
from .dataio.backup import auto_backup
from .dataio.hub_export import export_hub
from .dataio.hub_import import import_hub, is_empty
from .db import connect, open_database
from .services import offline_model

log = logging.getLogger("thesis_studio")
STATIC_DIR = config.STUDIO_DIR / "desktop" / "dist"
LOG_DIR = config.LOG_DIR


def _setup_logging() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(LOG_DIR / "server.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)


def prepare_database() -> None:
    """Migrate (backing up first), import the hub on the very first run, and make the day's backup."""
    for p in (config.DB_PATH, config.BACKUP_DIR):
        config.assert_writable(p)
    conn = open_database(config.DB_PATH, backup_dir=config.BACKUP_DIR)
    try:
        if is_empty(conn) and config.HUB_JSON.exists():
            counts = import_hub(conn, config.HUB_JSON)
            log.info("First run: imported hub_data.json %s", counts)
        elif is_empty(conn):
            log.info("First run: waiting for the student to set up the app")
        made = auto_backup(conn, config.BACKUP_DIR, keep=config.AUTO_BACKUPS_TO_KEEP)
        if made:
            log.info("Automatic backup %s", made)
    finally:
        conn.close()


def rewrite_hub_quietly() -> None:
    if not config.HUB_JSON.exists():      # only the first student's database came from (and feeds) the hub
        return
    try:
        conn = connect(config.DB_PATH)
        try:
            export_hub(conn, config.HUB_DIR)
            log.info("Rewrote Thesis Hub.html on shutdown")
        finally:
            conn.close()
    except Exception:  # never block shutdown
        log.exception("Could not rewrite the hub on shutdown")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="thesis_studio.server")
    parser.add_argument("--port", type=int, default=0, help="0 picks a free port")
    parser.add_argument("--dev-token", help="fixed token for browser development (never use in the app)")
    parser.add_argument("--no-static", action="store_true", help="API only (the Vite dev server serves the UI)")
    parser.add_argument("--watch-stdin", action="store_true", help="exit when stdin closes (set by Electron)")
    args = parser.parse_args(argv)

    _setup_logging()
    token = args.dev_token or os.environ.get("THESIS_STUDIO_TOKEN")
    if not token:
        print("THESIS_STUDIO_ERROR no token: set THESIS_STUDIO_TOKEN", flush=True)
        return 2
    try:
        prepare_database()
    except Exception as e:
        log.exception("Database preparation failed")
        print(f"THESIS_STUDIO_ERROR {e}", flush=True)
        return 1

    app = create_app(config.DB_PATH, token=token, thesis_dir=config.HUB_DIR, backup_dir=config.BACKUP_DIR,
                     export_dir=config.EXPORT_DIR, static_dir=None if args.no_static else STATIC_DIR,
                     library_dir=config.LIBRARY_DIR, papers_dir=config.PAPERS_DIR)
    server = make_server("127.0.0.1", args.port, app, threaded=True)
    port = server.server_port
    app.config["ALLOWED_HOSTS"] = {f"127.0.0.1:{port}", f"localhost:{port}"}

    def stop() -> None:
        def _run():
            rewrite_hub_quietly()
            server.shutdown()
        threading.Thread(target=_run, daemon=True).start()

    app.config["ON_SHUTDOWN"] = stop
    if args.watch_stdin:
        def _watch():
            try:
                sys.stdin.read()          # returns when Electron closes the pipe or exits
            finally:
                stop()
        threading.Thread(target=_watch, daemon=True).start()

    log.info("Listening on 127.0.0.1:%s", port)
    print(f"THESIS_STUDIO_READY {port}", flush=True)
    offline_model.resume()
    server.serve_forever()
    offline_model.stop()
    log.info("Server stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
