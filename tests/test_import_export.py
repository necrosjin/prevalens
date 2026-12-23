"""hub_data.json import, the hub rewrite, and JSON/CSV exports."""
import copy
import importlib.util
import json

import pytest

from conftest import BUILD_HUB_CURRENT, BUILD_HUB_ORIGINAL, HUB_ORIGINAL
from thesis_studio.config import APP_NAME
from thesis_studio.dataio.export import export_csv, export_json, user_tables
from thesis_studio.dataio.hub_export import build_hub_data, export_hub
from thesis_studio.dataio.hub_import import AlreadyImported, import_hub
from thesis_studio.services.cards import get_topic
from thesis_studio.services.common import RuleViolation
from thesis_studio.services.framework import get_framework
from thesis_studio.services.records import list_decisions, list_open_questions
from thesis_studio.services.settings import active_weight_set, budget, get_criteria, get_gate_checks


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ------------------------------------------------------------------ import
def test_import_counts(db, hub_data):
    fw = get_framework(db)
    assert len(fw["tiers"]) == 3
    assert len(fw["systems"]) == 7
    assert len(fw["cells"]) == 21
    assert fw["status_counts"]["to_verify"] == 21
    assert {c["code"] for c in fw["cells"]} >= {"RESP-S", "GI-I", "VECT-L", "AMR-I", "SKIN-S"}
    assert len(list_open_questions(db)) == len(hub_data["open_questions"])
    assert [q["id"] for q in list_open_questions(db)] == [q["id"] for q in hub_data["open_questions"]]


def test_import_keeps_cell_examples(db, hub_data):
    cells = {(c["system_name"], c["tier_key"]): c for c in get_framework(db)["cells"]}
    for s in hub_data["framework"]["systems"]:
        for tier, cell in s["cells"].items():
            assert cells[(s["name"], tier)]["examples"] == cell["examples"]


def test_import_adds_approved_design(db):
    keys = [c["key"] for c in get_criteria(db)]
    assert keys == ["novelty", "publishability", "supervisor_fit", "phd_fit", "edge", "interest", "impact"]
    assert all(c["rubric"] for c in get_criteria(db))
    interest = next(c for c in get_criteria(db) if c["key"] == "interest")
    assert interest["scored_by"] == "me" and interest["floor"] == 2
    ws = active_weight_set(db)
    assert ws["status"] == "proposed"
    assert sum(ws["weights"].values()) == pytest.approx(100)
    assert ws["weights"]["supervisor_fit"] == 15
    b = budget(db)
    assert b["amount_pkr"] == 150_000 and b["provisional"] is True
    gates = get_gate_checks(db)
    assert [g["key"] for g in gates] == ["budget", "samples", "tests", "ethics", "timeline"]
    assert gates[0]["mode"] == "computed"


def test_original_weights_kept_as_archived_set(db, hub_data):
    row = db.execute("SELECT id FROM weight_sets WHERE status = 'archived'").fetchone()
    weights = {r["criterion_key"]: r["weight"] for r in db.execute(
        "SELECT * FROM criterion_weights WHERE weight_set_id = ?", (row["id"],))}
    assert sum(weights.values()) == pytest.approx(sum(w["weight"] for w in hub_data["scoring"]["weights"]))
    assert weights["novelty"] == 25 and "supervisor_fit" not in weights


def test_import_keeps_only_the_hubs_own_decisions(db, hub_data):
    # The app adds no decisions of its own: those belong to the student who made them.
    decisions = list_decisions(db)
    assert [d["decision"] for d in decisions] == [d["decision"] for d in hub_data["decisions"]]
    codes = [d["code"] for d in decisions]
    assert len(set(codes)) == len(codes)


def test_import_reads_profile_and_budget_from_the_hub(db):
    from thesis_studio.services.profile import get_profile
    p = get_profile(db)
    assert (p["student"], p["supervisor"], p["university"]) == ("Example Student", "Dr. Example Supervisor",
                                                                 "Example University")
    assert (p["country"], p["currency"], p["skills"]) == ("PK", "PKR", "statistics and interviewing")
    assert budget(db)["amount_pkr"] == 150000


def test_import_runs_once(db):
    with pytest.raises(AlreadyImported):
        import_hub(db, HUB_ORIGINAL)


def test_import_is_all_or_nothing(empty_db, hub_data, tmp_path):
    bad = copy.deepcopy(hub_data)
    bad["scoring"]["weights"].append({"criterion": "Something unknown", "weight": 5})
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(RuleViolation):
        import_hub(empty_db, path)
    for table in ("settings", "framework_cells", "decisions"):
        assert empty_db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0
    # only the starter lens items, added when the database was opened
    assert [r[0] for r in empty_db.execute("SELECT entity FROM change_log")] == []


def test_every_import_write_is_logged(db):
    actors = {r[0] for r in db.execute("SELECT DISTINCT actor FROM change_log")}
    assert actors == {"import", "system"}  # system: starter lens items
    logged_cells = db.execute("SELECT count(*) FROM change_log WHERE entity = 'cell'").fetchone()[0]
    assert logged_cells == 21


def test_import_hub_topics(empty_db, hub_data, tmp_path):
    data = copy.deepcopy(hub_data)
    data["topics"] = [{
        "id": "T-007", "date_added": "2027-02-01", "title": "Spatial risk of Salmonella in poultry markets",
        "question": "Where is risk highest?", "tier": "Intermediate", "system": "Gastrointestinal and foodborne",
        "design": "Cross-sectional + GIS", "cost_low_pkr_k": 80, "cost_high_pkr_k": 120,
        "sample_availability": "Easy", "sample_cost_pkr": 400, "sample_source": "Live-bird markets",
        "gate": "pass", "status": "candidate", "notes": "",
        "scores": {"novelty": 4, "publishability": 3, "phd_fit": 3, "edge": 5, "interest": 4, "impact": 5},
    }]
    path = tmp_path / "hub.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    import_hub(empty_db, path)
    t = get_topic(empty_db, "T-007")
    assert t["cell"]["code"] == "GI-I"
    assert t["cost"]["low_pkr"] == 80_000 and t["cost"]["high_pkr"] == 120_000
    assert t["sample_availability"] == "easy"
    assert t["gate"]["overall"] == "pass"            # budget computed: 120k ≤ 150k
    assert t["scores"]["point_score"] is None         # supervisor fit not scored yet
    assert t["scores"]["missing"] == ["supervisor_fit"]


# ------------------------------------------------------------------ hub rewrite
def test_hub_round_trip_keeps_the_original_content(db, hub_data):
    out = build_hub_data(db)
    assert out["phases"] == hub_data["phases"]
    assert out["cost_bands"] == hub_data["cost_bands"]
    assert out["open_questions"] == hub_data["open_questions"]
    assert out["decisions"][:len(hub_data["decisions"])] == hub_data["decisions"]
    assert [t for t in out["framework"]["tiers"]] == hub_data["framework"]["tiers"]
    for new, old in zip(out["framework"]["systems"], hub_data["framework"]["systems"]):
        assert new["name"] == old["name"]
        for tier, cell in old["cells"].items():
            assert new["cells"][tier]["examples"] == cell["examples"]
            assert new["cells"][tier]["status"] == cell["status"]
    for k in ("title", "student", "programme", "supervisor", "current_phase", "next_step", "timeline_note"):
        assert out["meta"][k] == hub_data["meta"][k]


def test_export_hub_writes_files_and_keeps_original(db, thesis_dir):
    original_text = (thesis_dir / "data" / "hub_data.json").read_text(encoding="utf-8")
    export_hub(db, thesis_dir)
    backup = thesis_dir / "data" / "hub_data.original.json"
    assert backup.read_text(encoding="utf-8") == original_text
    written = json.loads((thesis_dir / "data" / "hub_data.json").read_text(encoding="utf-8"))
    assert written["_generated"]["by"] == APP_NAME
    html = (thesis_dir / "Thesis Hub.html").read_text(encoding="utf-8")
    assert "Supervisor fit (Dr. Example Supervisor)" in html and "PKR 150,000, provisional" in html
    # A second export never overwrites the kept original, and skips writing when nothing changed.
    assert export_hub(db, thesis_dir)["unchanged"] is True
    assert backup.read_text(encoding="utf-8") == original_text
    from thesis_studio.services.records import add_decision
    from thesis_studio.services.common import Actor
    add_decision(db, Actor("me", "app"), "A new decision")
    r = export_hub(db, thesis_dir)
    assert r["unchanged"] is False and "A new decision" in (thesis_dir / "data" / "hub_data.json").read_text(encoding="utf-8")


def test_studio_written_hub_can_be_imported_again(db, thesis_dir, tmp_path):
    """If the database is ever recreated, first-run import reads the hub_data.json the app wrote."""
    from thesis_studio.db import open_database
    export_hub(db, thesis_dir, force=True)
    fresh = open_database(tmp_path / "fresh.db")
    counts = import_hub(fresh, thesis_dir / "data" / "hub_data.json")
    assert counts["cells"] == 21 and counts["criteria"] == 7
    assert len(list_decisions(fresh)) == len(list_decisions(db))
    assert {c["code"] for c in get_framework(fresh)["cells"]} == {c["code"] for c in get_framework(db)["cells"]}
    fresh.close()


def test_build_hub_patch_renders_original_data_identically(hub_data):
    old = _load(BUILD_HUB_ORIGINAL, "build_hub_old")
    new = _load(BUILD_HUB_CURRENT, "build_hub_new")
    assert new.render(copy.deepcopy(hub_data)) == old.render(copy.deepcopy(hub_data))


def test_build_hub_total_needs_every_score(hub_data):
    bh = _load(BUILD_HUB_CURRENT, "build_hub_new")
    weights = hub_data["scoring"]["weights"]
    full = {"novelty": 5, "publishability": 5, "phd_fit": 5, "edge": 5, "interest": 5, "vet_appeal": 5}
    assert bh.weighted_total({"scores": full}, weights) == 100
    partial = dict(full)
    del partial["edge"]
    assert bh.weighted_total({"scores": partial}, weights) is None
    with_key = [{"criterion": "Supervisor fit (Dr. Example Supervisor)", "weight": 20, "key": "supervisor_fit"},
                {"criterion": "Novelty", "weight": 80}]
    assert bh.weighted_total({"scores": {"supervisor_fit": 5, "novelty": 0}}, with_key) == 20


# ------------------------------------------------------------------ exports
def test_json_and_csv_export(db, tmp_path):
    path = export_json(db, tmp_path / "exports")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert len(data["tables"]["framework_cells"]) == 21
    assert data["schema_version"] == 7
    folder = export_csv(db, tmp_path / "exports")
    assert {p.stem for p in folder.glob("*.csv")} == set(user_tables(db))
