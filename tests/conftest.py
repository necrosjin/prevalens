"""Shared fixtures. Every test gets its own database in a temporary folder."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from thesis_studio.dataio.hub_import import import_hub
from thesis_studio.db import open_database
from thesis_studio.services.common import Actor
from thesis_studio.services.framework import update_cell

FIXTURES = Path(__file__).parent / "fixtures"
HUB_ORIGINAL = FIXTURES / "hub_data_original.json"
BUILD_HUB_ORIGINAL = FIXTURES / "build_hub_original.py"
STUDIO = Path(__file__).resolve().parent.parent
BUILD_HUB_CURRENT = FIXTURES / "build_hub_current.py"          # the legacy Thesis Hub renderer

ME = Actor("me", "app", tool="test")
CLAUDE = Actor("claude", "mcp", tool="test", source="PubMed")


@pytest.fixture(autouse=True)
def no_real_offline_model(tmp_path, monkeypatch):
    """No test starts the model installed on this computer, or reads or writes its first-start choice."""
    from thesis_studio.services import offline_model
    monkeypatch.setattr(offline_model, "ROOT", tmp_path / "offline-model")
    monkeypatch.setattr(offline_model, "CHOICE", tmp_path / "offline_model.json")


@pytest.fixture(autouse=True)
def no_real_projects(tmp_path, monkeypatch):
    """No test reads or writes the list of projects of this computer."""
    from thesis_studio import projects
    monkeypatch.setattr(projects, "FILE", tmp_path / "projects.json")


@pytest.fixture
def me() -> Actor:
    return ME


@pytest.fixture
def claude() -> Actor:
    return CLAUDE


@pytest.fixture
def hub_data() -> dict:
    return json.loads(HUB_ORIGINAL.read_text(encoding="utf-8"))


@pytest.fixture
def empty_db(tmp_path):
    conn = open_database(tmp_path / "studio.db", backup_dir=tmp_path / "backups")
    yield conn
    conn.close()


@pytest.fixture
def db(tmp_path):
    """A database with the original hub imported."""
    conn = open_database(tmp_path / "studio.db", backup_dir=tmp_path / "backups")
    import_hub(conn, HUB_ORIGINAL)
    yield conn
    conn.close()


@pytest.fixture
def promising(db, me):
    """Mark GI-I (gastrointestinal, intermediate) promising so topics can be added there."""
    update_cell(db, me.with_(reason="test setup"), "GI-I", status="promising")
    update_cell(db, me.with_(reason="test setup"), "VECT-I", status="promising")
    return db


@pytest.fixture
def thesis_dir(tmp_path):
    """A scratch Thesis folder with the original hub data and the current build_hub.py."""
    d = tmp_path / "Thesis"
    (d / "data").mkdir(parents=True)
    shutil.copy(HUB_ORIGINAL, d / "data" / "hub_data.json")
    shutil.copy(BUILD_HUB_CURRENT, d / "build_hub.py")
    return d
