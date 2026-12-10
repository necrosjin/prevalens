"""The daily backup routine (run by Windows Task Scheduler, or from the app's Data page).

1. Local backup of the live database into data/backups (one per day).
2. Verify it: SQLite integrity check and row counts.
3. Thin old automatic backups: 14 daily, then weekly for 8 weeks, then monthly for 12 months.
4. Off-site (optional): write a JSON snapshot into a local clone of a private git repository,
   commit it if anything changed, and push.
Each step is recorded on its own in data/backups/last_run.json, so one failure never hides another.
"""
from __future__ import annotations

import json
import subprocess
import traceback
from datetime import datetime
from pathlib import Path

from ..db import connect
from .backup import auto_backup, prune_auto, verify_backup
from .restore import write_snapshot

SNAPSHOT_NAME = "thesis_studio_data.json"
STATUS_NAME = "last_run.json"


def _git(repo: Path, *args: str, timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=timeout,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def remote_url(repo: Path) -> str | None:
    """The web address of the off-site clone's remote, for the Data page's link (None if it has none)."""
    try:
        url = _git(repo, "remote", "get-url", "origin", timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    if url.startswith("git@") and ":" in url:                     # git@host:owner/repo.git
        host, _, path = url[4:].partition(":")
        url = f"https://{host}/{path}"
    url = url.removesuffix(".git")
    return url if url.startswith("https://") else None


def offsite_push(conn, repo: Path, *, push: bool = True) -> dict:
    """Writes the snapshot into the off-site clone, commits if it changed, and pushes."""
    if not (repo / ".git").exists():
        # Off-site copies are optional: without a clone of a private repository there is nothing to push.
        return {"ok": True, "skipped": True,
                "detail": f"Not set up (optional). To keep off-site copies, clone a private git repository into {repo}."}
    counts = write_snapshot(conn, repo / SNAPSHOT_NAME)
    _git(repo, "add", SNAPSHOT_NAME)
    if _git(repo, "diff", "--cached", "--quiet").returncode == 0:
        status = "unchanged"
    else:
        summary = ", ".join(f"{t} {counts.get(t, 0)}" for t in ("papers", "topics", "scores", "searches", "decisions"))
        msg = f"Snapshot {datetime.now():%Y-%m-%d %H:%M} ({summary})"
        c = _git(repo, "commit", "-q", "-m", msg)
        if c.returncode != 0:
            return {"ok": False, "detail": f"git commit failed: {c.stderr.strip() or c.stdout.strip()}"}
        status = "committed"
    if push:
        # Push whenever the remote is behind, so a failed push yesterday is caught up today.
        ahead = _git(repo, "rev-list", "--count", "@{u}..HEAD")
        if ahead.returncode != 0 or ahead.stdout.strip() != "0":
            p = _git(repo, "push", "-q", "origin", "HEAD")
            if p.returncode != 0:
                return {"ok": False, "detail": f"Saved locally ({status}) but the push failed: {p.stderr.strip()[:300]}"}
            status += ", pushed"
        else:
            status += ", already on GitHub"
    head = _git(repo, "rev-parse", "--short", "HEAD").stdout.strip()
    return {"ok": True, "detail": status, "commit": head, "rows": counts}


def run(db_path: str | Path, backup_dir: str | Path, offsite_repo: str | Path | None, *, push: bool = True) -> dict:
    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    steps: list[dict] = []
    started = datetime.now().astimezone()

    def step(name: str, fn):
        try:
            out = fn() or {}
            steps.append({"step": name, "ok": out.get("ok", True), **{k: v for k, v in out.items() if k != "ok"}})
        except Exception as e:  # recorded, never raised: the other steps still run
            steps.append({"step": name, "ok": False, "detail": f"{type(e).__name__}: {e}",
                          "trace": traceback.format_exc(limit=3)})

    conn = connect(db_path)
    made: dict = {}
    try:
        def local():
            p = auto_backup(conn, backup_dir, keep=10_000)        # thinning is its own step below
            made["path"] = p or backup_dir / f"auto-{started:%Y-%m-%d}.db"
            return {"detail": "made" if p else "already made today", "path": str(made["path"])}
        step("local backup", local)

        def verify():
            v = verify_backup(made["path"])
            return {"ok": v["ok"], "detail": f"integrity {v['integrity']}", "rows": v.get("rows", {})}
        step("verify", verify)

        def thin():
            removed = prune_auto(backup_dir)
            return {"detail": f"removed {len(removed)} old automatic backup(s)", "removed": [p.name for p in removed]}
        step("retention", thin)

        if offsite_repo:
            step("off-site (GitHub)", lambda: offsite_push(conn, Path(offsite_repo), push=push))
        else:
            steps.append({"step": "off-site (GitHub)", "ok": False, "detail": "not configured"})
    finally:
        conn.close()

    status = {"at": started.isoformat(timespec="seconds"), "finished": datetime.now().astimezone().isoformat(timespec="seconds"),
              "ok": all(s["ok"] for s in steps), "steps": steps}
    (backup_dir / STATUS_NAME).write_text(json.dumps(status, indent=1, ensure_ascii=False), encoding="utf-8")
    return status


def last_status(backup_dir: str | Path) -> dict | None:
    p = Path(backup_dir) / STATUS_NAME
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return None
