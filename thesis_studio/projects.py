"""Several projects on one computer, each with its own folder, database, backups and subject.

The first project stays where the data always was (config.ROOT_DIR). Each later one lives in ROOT_DIR/projects/<id>.
projects.json names them and says which one opens next. config.py and the desktop window read it when they start,
so opening another project needs a restart of the app. Nothing here deletes a project.
"""
from __future__ import annotations

import json
import os
import re

from . import config
from .services.common import NotFound, RuleViolation

FILE = config.ROOT_DIR / "projects.json"
FIRST = {"id": "", "name": "First project"}


def _read() -> dict:
    try:
        data = json.loads(FILE.read_text(encoding="utf-8"))
        projects = [{"id": p["id"], "name": p["name"]} for p in data["projects"]
                    if isinstance(p.get("id"), str) and isinstance(p.get("name"), str) and p["name"]]
        opens = data.get("open") or ""
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        projects, opens = [], ""
    if not any(p["id"] == "" for p in projects):
        projects.insert(0, dict(FIRST))
    return {"open": opens if any(p["id"] == opens for p in projects) else "", "projects": projects}


def _write(data: dict) -> None:
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, FILE)


def _name(name: object, data: dict, but: str | None = None) -> str:
    name = " ".join(str(name or "").split())
    if not name:
        raise RuleViolation("Give the project a name.")
    if len(name) > 60:
        raise RuleViolation("Keep the name under 60 characters.")
    if any(p["name"].lower() == name.lower() and p["id"] != but for p in data["projects"]):
        raise RuleViolation("A project with this name exists already.")
    return name


def listing() -> dict:
    """The projects, the one that is open now, and the one that opens after the next restart."""
    data = _read()
    return {"open": config.PROJECT, "next": data["open"],
            "projects": [{**p, "open": p["id"] == config.PROJECT} for p in data["projects"]]}


def create(name: object) -> dict:
    data = _read()
    name = _name(name, data)
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:30] or "project"
    pid, n = base, 2
    while any(p["id"] == pid for p in data["projects"]) or (config.ROOT_DIR / "projects" / pid).exists():
        pid, n = f"{base}-{n}", n + 1
    data["projects"].append({"id": pid, "name": name})
    _write(data)
    return listing()


def rename(pid: object, name: object) -> dict:
    data = _read()
    project = next((p for p in data["projects"] if p["id"] == pid), None)
    if project is None:
        raise NotFound("No such project.")
    project["name"] = _name(name, data, but=project["id"])
    _write(data)
    return listing()


def open_next(pid: object) -> dict:
    """Marks the project that opens when the app starts again."""
    data = _read()
    if not any(p["id"] == pid for p in data["projects"]):
        raise NotFound("No such project.")
    data["open"] = pid
    _write(data)
    return listing()
