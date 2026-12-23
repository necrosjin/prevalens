"""Field packs, the student's profile, and setting up a new database."""
from __future__ import annotations

import pytest

from thesis_studio.research import countries, packs
from thesis_studio.services import profile as prof
from thesis_studio.services import setup as S
from thesis_studio.services.common import RuleViolation
from thesis_studio.services.framework import get_framework
from thesis_studio.services.lenses import list_lenses
from thesis_studio.services.settings import get_criteria, get_gate_checks, get_setting

PROFILE = {"student": "Amina Khan", "degree": "MS", "programme": "MS Microbiology", "university": "University of Ghana",
           "supervisor": "Dr. Mensah", "country": "GH", "field_pack": "microbiology", "skills": "bioinformatics"}


@pytest.mark.parametrize("key", packs.PACK_KEYS)
def test_every_pack_is_valid(key):
    assert packs.validate(packs.load(key)) == []


def test_pack_validator_catches_problems():
    bad = {**packs.load("ecology")}
    bad["lens_items"] = {**bad["lens_items"], "cost": bad["lens_items"]["cost"][:2]}
    bad["map"] = {**bad["map"], "cells": dict(list(bad["map"]["cells"].items())[1:])}
    problems = packs.validate(bad)
    assert any("cost: needs 6 to 24" in p for p in problems)
    assert any("cells must cover" in p for p in problems)


def test_countries_and_regions():
    assert countries.country("pk")["currency"] == "PKR"
    assert set(countries.region_codes("PK")) == {"PK", "IN", "BD", "NP", "LK", "AF", "BT", "MV"}
    assert "GH" in countries.region_codes("NG")


def test_new_database_waits_for_setup(empty_db):
    assert not S.is_set_up(empty_db)
    assert empty_db.execute("SELECT count(*) FROM lenses").fetchone()[0] == 0
    assert prof.get_profile(empty_db)["onboarded"] is False


@pytest.mark.parametrize("key", [k for k in packs.PACK_KEYS if "map" in packs.load(k)])
def test_set_up_builds_the_field(empty_db, me, key):
    pack = packs.load(key)
    out = S.set_up(empty_db, me, profile={**PROFILE, "field_pack": key}, budget=2000, openalex_email="a@b.org")
    rows, cols = len(pack["map"]["rows"]), len(pack["map"]["columns"])
    assert out["cells"] == rows * cols
    fw = get_framework(empty_db)
    assert len(fw["cells"]) == rows * cols and fw["status_counts"]["to_verify"] == rows * cols
    assert fw["map"]["title"] == pack["map"]["title"]
    first = pack["map"]["rows"][0]["code"] + "-" + pack["map"]["columns"][0]["code"]
    assert any(c["code"] == first for c in fw["cells"])
    lenses = list_lenses(empty_db)
    assert [lens["label"] for lens in lenses["lenses"]] == [pack["lenses"][k]["label"] for k in packs.LENS_KEYS]
    assert out["lens_items"] == sum(len(v) for v in pack["lens_items"].values())


def test_set_up_words_rules_for_the_student(empty_db, me):
    S.set_up(empty_db, me, profile=PROFILE, budget=2000, openalex_email=None)
    p = prof.get_profile(empty_db)
    assert p["currency"] == "GHS" and p["country_name"] == "Ghana" and p["world_region"] == "Western Africa"
    crit = {c["key"]: c for c in get_criteria(empty_db)}
    assert crit["supervisor_fit"]["label"] == "Supervisor fit (Dr. Mensah)"
    assert "impact" in crit and "vet_appeal" not in crit
    assert "Ghana" in crit["novelty"]["rubric"]["0"] and "Western Africa" in crit["novelty"]["rubric"]["3"]
    assert crit["edge"]["label"] == "Uses your skills" and "bioinformatics" in crit["edge"]["description"]
    gates = {g["key"]: g["label"] for g in get_gate_checks(empty_db)}
    assert "Ghana" in gates["samples"] and "University of Ghana" in gates["tests"]
    assert get_setting(empty_db, "budget")["amount_pkr"] == 2000
    assert get_setting(empty_db, "cost_bands")[0]["max_pkr"] == 2000
    assert get_setting(empty_db, "openalex")["email"] is None
    assert prof.money(p, 1500) == "GHS 1,500"


def test_set_up_refusals(empty_db, me, claude):
    with pytest.raises(RuleViolation):
        S.set_up(empty_db, claude, profile=PROFILE)
    with pytest.raises(RuleViolation):
        S.set_up(empty_db, me, profile={**PROFILE, "country": "XX"})
    with pytest.raises(RuleViolation):
        S.set_up(empty_db, me, profile={**PROFILE, "field_pack": ""})
    S.set_up(empty_db, me, profile=PROFILE)
    with pytest.raises(RuleViolation):
        S.set_up(empty_db, me, profile=PROFILE)


def test_hub_database_gets_the_first_students_profile(db):
    p = prof.get_profile(db)
    assert (p["country"], p["currency"], p["field_pack"], p["onboarded"]) == ("PK", "PKR", "health", True)
    assert "Punjab" in p["regions"] and p["region_label"] == "Province"
    assert get_framework(db)["map"]["name"] == "Disease map"


def test_profile_edits(db, me, claude):
    with pytest.raises(RuleViolation):
        prof.save_profile(db, claude, {"supervisor": "x"})
    p = prof.save_profile(db, me, {"supervisor": "Dr. Example", "regions": "Punjab; Sindh"})
    assert p["supervisor"] == "Dr. Example" and p["regions"] == ["Punjab", "Sindh"]
    with pytest.raises(RuleViolation):
        prof.save_profile(db, me, {"field_pack": "ecology"})
    assert prof.region_alias(p, "kpk") is None          # not in the edited list
    assert prof.region_alias({**p, "regions": []}, "Ashanti") == "Ashanti"


def test_connector_instructions_follow_the_profile(tmp_path, me):
    from thesis_studio.db import open_database
    from thesis_studio.mcp_server import NOT_SET_UP, instructions
    path = tmp_path / "new.db"
    conn = open_database(path)
    assert instructions(path) == NOT_SET_UP
    S.set_up(conn, me, profile=PROFILE, budget=2000)
    conn.close()
    text = instructions(path)
    for bit in ("Amina Khan", "University of Ghana", "Dr. Mensah", "Microbiology and molecular biology", "Ghana",
                "GHS 2,000", "bioinformatics", "BAC-C"):
        assert bit in text, bit
    for gone in ("Pakistan", "PKR", "Punjab", "Example Student", "Example University"):   # nothing from other databases
        assert gone not in text, gone


# ------------------------------------------------------------------ changing the field
def test_field_can_change_while_nothing_is_built(empty_db, me, claude):
    S.set_up(empty_db, me, profile={**PROFILE, "field_pack": "health"})
    assert S.field_change_blockers(empty_db) == []
    with pytest.raises(RuleViolation):
        S.change_field(empty_db, claude, "microbiology")
    out = S.change_field(empty_db, me, "microbiology")
    assert out["cells"] == 35 and prof.get_profile(empty_db)["field_pack"] == "microbiology"
    fw = get_framework(empty_db)
    assert fw["map"]["title"] == packs.load("microbiology")["map"]["title"] and len(fw["cells"]) == 35
    labels = [x["label"] for x in list_lenses(empty_db)["lenses"]]
    assert labels[0] == packs.load("microbiology")["lenses"]["causes"]["label"]
    from thesis_studio.services.audit import history
    h = history(empty_db, entity="setup")[0]
    assert h["before"]["field_pack"] == "health" and "GI-I" in h["before"]["map"]["cells"]


def test_field_is_fixed_once_work_starts(db, me):
    from thesis_studio.services.framework import update_cell
    assert S.field_change_blockers(db) == []          # the hub database is still untouched
    update_cell(db, me.with_(reason="checked"), "GI-I", status="verified")
    assert any("map cell" in b for b in S.field_change_blockers(db))
    with pytest.raises(RuleViolation, match="new database"):
        S.change_field(db, me, "ecology")
