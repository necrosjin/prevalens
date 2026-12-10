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
# The legacy Thesis Hub renderer: the installation's own copy next to the app when there is one,
# otherwise the copy kept with the tests.
_OWN_BUILD_HUB = STUDIO.parent / "build_hub.py"
BUILD_HUB_CURRENT = _OWN_BUILD_HUB if _OWN_BUILD_HUB.exists() else FIXTURES / "build_hub_current.py"

ME = Actor("me", "app", tool="test")
CLAUDE = Actor("claude", "mcp", tool="test", source="PubMed")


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
