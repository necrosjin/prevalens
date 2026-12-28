"""File locations.

A fresh install keeps its data in a folder called DATA_FOLDER (below) in the operating system's user-data
folder, never inside the app's folder:

  Windows  %APPDATA%
  macOS    ~/Library/Application Support
  Linux    $XDG_DATA_HOME   (~/.local/share when XDG_DATA_HOME is unset)

Inside it: thesis_studio.db, backups/, logs/, cache/, exports/ and papers/ (PDFs you attach).

Environment variables override each location:

  THESIS_STUDIO_DATA      the data folder itself
  THESIS_STUDIO_DB        the database file
  THESIS_STUDIO_BACKUPS   the backups folder
  THESIS_STUDIO_EXPORTS   where exports are written
  THESIS_STUDIO_PAPERS    where attached PDFs are copied
  THESIS_STUDIO_HUB       an old Thesis Hub file to import into an empty database (legacy, optional)
  THESIS_STUDIO_OFFSITE_URL  a private git repo for off-site backup snapshots (optional)

Legacy layout: an installation made before this (database at <app>/data/thesis_studio.db) keeps working
where it is. Nothing is moved; its folders, its old Thesis Hub and its write guard (the folder above the
app's parent) stay as they were.

The app writes only inside its allowed folders: the data folder (and the papers, exports and backups
folders, wherever they are), or for a legacy installation the folder that contains it.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

STUDIO_DIR = Path(__file__).resolve().parent.parent          # the app's folder (the repository)
# The name people see. It is typed once, as "productName" in desktop/package.json, where the window reads it too.
APP_NAME = json.loads((STUDIO_DIR / "desktop" / "package.json").read_text(encoding="utf-8"))["productName"]
APP_TOKEN = re.sub(r"[^A-Za-z0-9.-]", "", APP_NAME) or "app"      # for web requests: headers take plain letters only
# Never change this, even when APP_NAME changes: people's data is in this folder, and a new name would leave it behind.
DATA_FOLDER = "Prevalens"


def user_data_dir() -> Path:
    """The operating system's per-user data folder for the app."""
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / DATA_FOLDER


def _env_path(name: str) -> Path | None:
    v = os.environ.get(name)
    return Path(v).expanduser() if v else None


LEGACY_DATA_DIR = STUDIO_DIR / "data"
_LEGACY_INSTALL = _env_path("THESIS_STUDIO_DATA") is None and (LEGACY_DATA_DIR / "thesis_studio.db").exists()
# Where the first project and the list of projects are kept. Every later project has its own folder in ROOT_DIR/projects.
ROOT_DIR = _env_path("THESIS_STUDIO_DATA") or (LEGACY_DATA_DIR if _LEGACY_INSTALL else user_data_dir())


def _open_project() -> str:
    """The id of the project that is open; "" is the first one. projects.py writes the file, and
    desktop/electron/main.cjs reads it by the same rule."""
    if _env_path("THESIS_STUDIO_DB"):
        return ""
    try:
        data = json.loads((ROOT_DIR / "projects.json").read_text(encoding="utf-8"))
        pid = data.get("open") or ""
        return pid if re.fullmatch(r"[a-z0-9-]{1,40}", pid) and any(p.get("id") == pid for p in data["projects"]) else ""
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ""


PROJECT = _open_project()
LEGACY = _LEGACY_INSTALL and not PROJECT      # a later project never touches the first one's Thesis Hub or papers folder
THESIS_DIR = STUDIO_DIR.parent if LEGACY else None
# The owner's own installation shows the Data and backups page; the published app does not (its backups
# still run on every open and from backup_routine.py). PREVALENS_DATA_PAGE=1 shows it anywhere.
PRIVATE_EDITION = LEGACY or os.environ.get("PREVALENS_DATA_PAGE") == "1"             # the legacy layout's project folder

DATA_DIR = ROOT_DIR / "projects" / PROJECT if PROJECT else ROOT_DIR
DB_PATH = _env_path("THESIS_STUDIO_DB") or DATA_DIR / "thesis_studio.db"
BACKUP_DIR = _env_path("THESIS_STUDIO_BACKUPS") or DATA_DIR / "backups"
LOG_DIR = DATA_DIR / "logs"
EXPORT_DIR = _env_path("THESIS_STUDIO_EXPORTS") or (STUDIO_DIR / "exports" if LEGACY else DATA_DIR / "exports")
# Attached PDFs are stored relative to LIBRARY_DIR (paper.pdf_path), and copied into PAPERS_DIR.
LIBRARY_DIR = THESIS_DIR if LEGACY else DATA_DIR
PAPERS_DIR = _env_path("THESIS_STUDIO_PAPERS") or (THESIS_DIR / "03 Papers" if LEGACY else DATA_DIR / "papers")

# The legacy Thesis Hub (a one-page HTML summary): imported into an empty database once, and rewritten on
# close, only where that file exists. A fresh install has none unless THESIS_STUDIO_HUB names one.
HUB_JSON = _env_path("THESIS_STUDIO_HUB") or ((THESIS_DIR / "data" / "hub_data.json") if LEGACY
                                              else DATA_DIR / "hub" / "hub_data.json")
HUB_DIR = HUB_JSON.parent.parent                                # export_hub writes <dir>/data/hub_data.json
HUB_HTML = HUB_DIR / "Thesis Hub.html"

# The optional offline model (1.6 GB): downloaded once per computer, outside the data folder and its backups.
OFFLINE_MODEL_DIR = _env_path("THESIS_STUDIO_OFFLINE_MODEL") or (
    Path(os.environ["LOCALAPPDATA"]) / DATA_FOLDER if os.environ.get("LOCALAPPDATA") else ROOT_DIR) / "offline-model"

AUTO_BACKUPS_TO_KEEP = 14

# Off-site backups (optional): a local clone of a private git repository, inside the backups folder.
OFFSITE_REPO = BACKUP_DIR / "offsite"
OFFSITE_URL = os.environ.get("THESIS_STUDIO_OFFSITE_URL") or None
BACKUP_TASK_NAME = "Thesis Studio daily backup"     # Windows task name; kept for existing installations
BACKUP_TIME = "21:00"


def contact_email(saved: str | None = None) -> str | None:
    """The optional contact email sent to OpenAlex and Crossref (their faster "polite pool"): the one saved
    in Settings, else PREVALENS_CONTACT_EMAIL. There is no built-in fallback: without one, none is sent."""
    return (saved or "").strip() or os.environ.get("PREVALENS_CONTACT_EMAIL", "").strip() or None


def allowed_roots() -> list[Path]:
    if _env_path("THESIS_STUDIO_ALLOWED_ROOT"):
        return [_env_path("THESIS_STUDIO_ALLOWED_ROOT")]
    if LEGACY:
        return [STUDIO_DIR.parent.parent]                       # the legacy installation's own rule
    return [DATA_DIR, BACKUP_DIR, EXPORT_DIR, PAPERS_DIR, DB_PATH.parent, HUB_DIR]


ALLOWED_ROOT = allowed_roots()[0]


class OutsideAllowedFolder(RuntimeError):
    pass


def assert_writable(path: Path) -> Path:
    """Refuse any write target outside the app's allowed folders."""
    resolved = Path(path).resolve()
    roots = [r.resolve() for r in allowed_roots()]
    if not any(resolved == r or r in resolved.parents for r in roots):
        raise OutsideAllowedFolder(f"Refusing to write outside {', '.join(map(str, roots))}: {resolved}")
    return resolved
