"""What Windows Task Scheduler runs each day (with pythonw.exe, so no window opens):

    .venv\\Scripts\\pythonw.exe backup_routine.py

Runs the backup routine and logs the result to data\\logs\\backup.log. The Data page of the app shows
the same result.
"""
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from thesis_studio import config  # noqa: E402
from thesis_studio.dataio import routine  # noqa: E402
from thesis_studio.db import open_database  # noqa: E402

log_dir = config.LOG_DIR
log_dir.mkdir(parents=True, exist_ok=True)
handler = RotatingFileHandler(log_dir / "backup.log", maxBytes=500_000, backupCount=2, encoding="utf-8")
handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
log = logging.getLogger("backup")
log.setLevel(logging.INFO)
log.addHandler(handler)

try:
    open_database(config.DB_PATH, backup_dir=config.BACKUP_DIR).close()   # migrations, if any, first
    status = routine.run(config.DB_PATH, config.BACKUP_DIR, config.OFFSITE_REPO)
    for s in status["steps"]:
        log.log(logging.INFO if s["ok"] else logging.ERROR, "%s: %s", s["step"], s.get("detail", ""))
    log.info("Routine %s", "OK" if status["ok"] else "finished with problems")
    sys.exit(0 if status["ok"] else 1)
except Exception:
    log.exception("Backup routine crashed")
    sys.exit(2)
