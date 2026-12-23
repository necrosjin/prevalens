"""The desktop app's JSON API: token and host guard, and the main read/write routes."""
import pytest

from conftest import HUB_ORIGINAL
from thesis_studio.api import create_app
from thesis_studio.dataio.hub_import import import_hub
from thesis_studio.db import open_database

TOKEN = "test-token"


@pytest.fixture
def client(tmp_path, thesis_dir):
    db_path = tmp_path / "api.db"
    conn = open_database(db_path)
    import_hub(conn, HUB_ORIGINAL)
    conn.close()
    static = tmp_path / "dist"
    static.mkdir()
    (static / "index.html").write_text("<html>app</html>", encoding="utf-8")
    app = create_app(db_path, token=TOKEN, thesis_dir=thesis_dir, backup_dir=tmp_path / "bk",
                     export_dir=tmp_path / "exports", static_dir=static)
    app.config["ALLOWED_HOSTS"] = {"localhost"}
    c = app.test_client()
    c.environ_base["HTTP_X_STUDIO_TOKEN"] = TOKEN
    return c


def test_token_required(client):
    bare = client.application.test_client()
    assert bare.get("/api/status").status_code == 401
    assert bare.get("/api/status", headers={"X-Studio-Token": "wrong"}).status_code == 401
    assert client.get("/api/status").status_code == 200


def test_host_guard(client):
    assert client.get("/api/status", headers={"Host": "evil.example"}).status_code == 403


def test_spa_served_without_token(client, tmp_path):
    bare = client.application.test_client()
    r = bare.get("/")
    assert r.status_code == 200 and b"app" in r.data
    assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
    assert bare.get("/some/deep/link").status_code == 200


def test_scripts_served_as_javascript(client):
    """Windows can map .js to text/plain; browsers then refuse to run the app."""
    static = client.application.config["STATIC_DIR"]
    (static / "assets").mkdir()
    (static / "assets" / "app.js").write_text("export {}", encoding="utf-8")
    (static / "assets" / "app.css").write_text("body{}", encoding="utf-8")
    bare = client.application.test_client()
    assert bare.get("/assets/app.js").mimetype == "text/javascript"
    assert bare.get("/assets/app.css").mimetype == "text/css"


def test_status_and_framework(client):
    s = client.get("/api/status").get_json()
    assert s["counts"]["cells"]["to verify"] == 21
    fw = client.get("/api/framework").get_json()
    assert len(fw["cells"]) == 21


def test_cell_update_needs_reason_and_records_me(client):
    r = client.patch("/api/cells/GI-I", json={"status": "promising"})
    assert r.status_code == 422 and "reason" in r.get_json()["error"]
    r = client.patch("/api/cells/GI-I", json={"status": "promising", "reason": "Abattoir samples available"})
    assert r.status_code == 200 and r.get_json()["status"] == "promising"
    h = client.get("/api/history?entity=cell&entity_id=GI-I").get_json()[0]
    assert h["actor"] == "me" and h["channel"] == "app" and h["reason"] == "Abattoir samples available"


def test_paper_topic_score_flow(client):
    client.patch("/api/cells/GI-I", json={"status": "promising", "reason": "setup"})
    r = client.post("/api/papers", json={"title": "Campylobacter in broilers of Punjab", "doi": "10.1000/campy"})
    assert r.get_json()["status"] == "created"
    r = client.post("/api/papers", json={"title": "Campylobacter in broilers of Punjab", "doi": "10.1000/CAMPY"})
    assert r.get_json()["status"] == "unchanged"
    r = client.post("/api/topics", json={"cell": "GI-I", "title": "Campylobacter risk mapping in broiler farms"})
    assert r.status_code == 200
    code = r.get_json()["code"]
    r = client.put(f"/api/topics/{code}/scores/interest", json={"value": 4, "justification": "I like it"})
    t = r.get_json()
    row = next(c for c in t["scores"]["criteria"] if c["key"] == "interest")
    assert row["value"] == 4 and row["status"] == "reviewed"
    r = client.put(f"/api/topics/{code}/costs", json={"items": [
        {"category": "tests", "description": "Culture", "quantity": 100, "unit_cost_low_pkr": 500}]})
    assert r.get_json()["cost"]["high_pkr"] == 50_000
    r = client.put(f"/api/topics/{code}/gate/budget", json={"result": "pass", "justification": "x"})
    assert r.status_code == 422                                   # computed check
    r = client.post("/api/evidence", json={"papers": ["P-0001"], "role": "method", "topic": code})
    assert r.get_json()[0]["status"] == "linked"
    assert client.get(f"/api/papers?topic={code}").get_json()[0]["code"] == "P-0001"


def test_errors_are_json(client):
    assert client.get("/api/topics/T-999").status_code == 404
    assert "error" in client.get("/api/topics/T-999").get_json()
    r = client.post("/api/topics", json={"cell": "GI-I", "title": "x"})
    assert r.status_code == 422


def test_settings_whitelist_and_weights(client):
    s = client.get("/api/settings").get_json()
    assert s["values"]["budget"]["amount_pkr"] == 150_000
    assert client.put("/api/settings/simulation", json={"value": {}}).status_code == 422
    r = client.put("/api/settings/budget", json={"value": {"amount_pkr": 200_000, "provisional": True}})
    assert r.status_code == 200
    r = client.post("/api/weight-sets", json={"name": "Mine", "status": "approved", "weights": {
        "novelty": 25, "publishability": 15, "supervisor_fit": 15, "phd_fit": 10, "edge": 15, "interest": 10,
        "impact": 10}})
    assert r.status_code == 200
    s = client.get("/api/settings").get_json()
    assert s["overview"]["weights"]["status"] == "approved" and s["overview"]["weights"]["weights"]["novelty"] == 25
    r = client.patch("/api/criteria/interest", json={"floor": 3})
    assert r.get_json()["floor"] == 3


def test_plan_and_records(client):
    client.put("/api/plan", json={"next_step": "Check burden data for the GI row"})
    assert client.get("/api/plan").get_json()["next_step"] == "Check burden data for the GI row"
    pid = client.get("/api/plan").get_json()["phases"][0]["id"]
    assert client.patch(f"/api/phases/{pid}", json={"status": "current"}).get_json()["status"] == "current"
    assert client.post("/api/decisions", json={"decision": "Use OpenAlex"}).status_code == 200
    qid = client.post("/api/questions", json={"question": "Lab price list?"}).get_json()["id"]
    r = client.post(f"/api/questions/{qid}/resolve", json={"answer": "Got it from the lab"})
    assert r.get_json()["status"] == "done"


def test_data_routes(client):
    assert client.post("/api/data/backup", json={}).get_json()["path"].endswith(".db")
    assert client.post("/api/data/export", json={"format": "csv"}).status_code == 200
    r = client.post("/api/data/hub").get_json()
    assert any(p.endswith("Thesis Hub.html") for p in r["written"])
    assert len(client.get("/api/data/backups").get_json()) == 1


def test_reference_import_and_export_routes(client, tmp_path):
    bib = "@article{k1, title={Brucella in buffaloes of Punjab}, author={Khan, M. A.}, year={2023}, doi={10.5555/api.1}}"
    r = client.post("/api/papers/import", json={"text": bib, "source_tool": "Zotero", "tags": ["thesis"]}).get_json()
    assert r["format"] == "bibtex" and r["counts"] == {"created": 1}
    assert client.post("/api/papers/import", json={"text": "nonsense"}).status_code == 422
    out = client.post("/api/papers/export", json={"format": "ris"}).get_json()
    assert out["papers"] == 1 and out["path"].endswith(".ris")


def test_research_design_routes(client):
    v = client.get("/api/research/vocabulary").get_json()
    assert "cross_sectional" in v["design"]["designs"] and "jbi_prevalence" in v["appraisal"]
    assert len(v["provinces"]) == 7
    r = client.post("/api/research/sample-size", json={"method": "proportion", "inputs": {"expected_p": 0.5, "precision": 0.05},
                                                     "unit": "animal"})
    assert r.get_json()["n_total"] == 385 and "385 animals" in r.get_json()["writeup"]
    bad = client.post("/api/research/sample-size", json={"method": "proportion", "inputs": {"expected_p": 2}})
    assert bad.status_code == 422 and "below 1" in bad.get_json()["error"]

    client.patch("/api/cells/GI-I", json={"status": "promising", "reason": "test"})
    code = client.post("/api/topics", json={"cell": "GI-I", "title": "Brucella in Exampletown buffaloes"}).get_json()["code"]
    f = client.put(f"/api/topics/{code}/framing", json={"question_type": "prevalence", "design": "cross_sectional"}).get_json()
    assert f["verdict"] == "incomplete"
    assert client.put(f"/api/topics/{code}/framing", json={"design": "nonsense"}).status_code == 422
    plan = client.put(f"/api/topics/{code}/sample-plan", json={"method": "proportion",
                                                              "inputs": {"expected_p": 0.2, "precision": 0.05}}).get_json()
    assert plan["sample_plan"]["n_total"] == 246
    assert client.delete(f"/api/topics/{code}/sample-plan").get_json()["sample_plan"] is None
    assert client.get(f"/api/topics/{code}/framing").get_json()["fields"]["design"] == "cross_sectional"
    assert client.get(f"/api/topics/{code}/field-scan").get_json() is None

    p = client.post("/api/papers", json={"title": "Brucellosis in Punjab buffaloes", "doi": "10.5555/api.1"}).get_json()
    pc = p["code"]
    e = client.put(f"/api/papers/{pc}/extraction", json={"design": "cross_sectional", "question_type": "prevalence",
                                                         "province": "Punjab", "host": "Buffalo", "n": 100,
                                                         "n_positive": 10}).get_json()
    assert e["derived"]["proportion_pct"] == 10.0
    a = client.put(f"/api/papers/{pc}/appraisal", json={"answers": {str(i): "yes" for i in range(1, 10)}}).get_json()
    assert a["appraisal"]["overall"] == "low"
    own = client.put(f"/api/papers/{pc}/appraisal", json={"overall": "high"})
    assert own.status_code == 422 and "reason" in own.get_json()["error"]
    assert client.get("/api/extraction-status").get_json()[pc]["risk_of_bias"] == "low"
    m = client.get("/api/evidence-map?rows=host&cols=province").get_json()
    assert m["grid"][0]["label"] == "Buffalo" and m["coverage"]["extracted"] == 1
    assert client.get("/api/evidence-map?rows=host&cols=host").status_code == 422


def test_lens_routes(client):
    out = client.get("/api/lenses").get_json()
    assert len(out["lenses"]) == 7
    bad = client.patch("/api/lens-items/CR-01", json={"status": "promising"})
    assert bad.status_code == 422 and "reason" in bad.get_json()["error"]
    ok = client.patch("/api/lens-items/CR-01", json={"status": "promising", "reason": "Checked"}).get_json()
    assert ok["status"] == "promising"
    item = client.post("/api/lenses/groups/items", json={"name": "Brick-kiln families"}).get_json()
    assert item["code"] == "GR-20"
    src = client.post("/api/sources", json={"kind": "dataset", "title": "District disease reports", "year": 2024}).get_json()
    assert client.post(f"/api/sources/{src['code']}/links", json={"role": "data_access", "item": "DA-01"}).get_json()["links"]
    assert client.get("/api/sources").get_json()[0]["link_count"] == 1
    idea = client.post("/api/ideas/preview", json={"items": ["CR-01", "ME-01"], "outcome": "ESBL E. coli"}).get_json()
    assert idea["can_create"]
    made = client.post("/api/ideas/create", json={"items": ["CR-01", "ME-01"], "title": "Mapping antibiotic misuse",
                                                  "outcome": "ESBL E. coli"}).get_json()
    assert client.get(f"/api/topics?lens_item=ME-01").get_json()[0]["code"] == made["code"]
    assert client.get(f"/api/topics/{made['code']}/framing").get_json()["fields"]["outcome"] == "ESBL E. coli"


def test_setup_through_the_api(tmp_path, thesis_dir):
    db_path = tmp_path / "new.db"
    open_database(db_path).close()
    app = create_app(db_path, token=TOKEN, thesis_dir=thesis_dir, backup_dir=tmp_path / "bk",
                     export_dir=tmp_path / "exports")
    app.config["ALLOWED_HOSTS"] = {"localhost"}
    c = app.test_client()
    c.environ_base["HTTP_X_STUDIO_TOKEN"] = TOKEN
    s = c.get("/api/setup").get_json()
    assert s["set_up"] is False and len(s["packs"]) == 5 and any(x["code"] == "KE" for x in s["countries"])
    r = c.post("/api/setup", json={"profile": {"student": "Wanjiru", "country": "KE", "field_pack": "ecology"},
                                    "budget": "50000"})
    assert r.status_code == 200, r.get_json()
    fw = c.get("/api/framework").get_json()
    assert fw["map"]["label"] == "Zoology, botany and ecology" and len(fw["cells"]) == 40
    assert c.get("/api/profile").get_json()["currency"] == "KES"
    assert c.post("/api/setup", json={"profile": {"student": "x", "country": "KE", "field_pack": "ecology"}}).status_code == 422
    r = c.put("/api/profile", json={"value": {"supervisor": "Dr. Otieno"}})
    assert r.get_json()["supervisor"] == "Dr. Otieno"


def test_opportunities_and_outputs_routes(client):
    t = client.post("/api/topics", json={"cell": "AMR-I", "title": "x", "reason": "r"})
    client.patch("/api/cells/AMR-I", json={"status": "promising", "reason": "test"})
    t = client.post("/api/topics", json={"cell": "AMR-I", "title": "Resistance in dairy"}).get_json()
    code = client.post("/api/opportunities", json={"title": "Travel grant", "deadline": "2027-02-01",
                                                   "topics": [t["code"]]}).get_json()["code"]
    assert client.get("/api/opportunities").get_json()["items"][0]["topics"] == [t["code"]]
    assert client.patch(f"/api/opportunities/{code}", json={"status": "secured", "amount_pkr": 1000}).get_json()["status"] == "secured"
    out = client.put(f"/api/topics/{t['code']}/outputs", json={"outputs": [{"kind": "paper", "title": "Main paper"}]})
    assert out.get_json()[0]["kind_label"] == "Research paper"
    assert client.get(f"/api/topics/{t['code']}").get_json()["budget"]["secured"] == 1000
