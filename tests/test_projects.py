"""Several projects, and connecting Claude in one click."""
import json
import subprocess

from test_api import client  # noqa: F401  (fixture)

from thesis_studio import claude_link, config, projects


def test_projects_are_listed_made_renamed_and_opened(client, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(config, "ROOT_DIR", tmp_path)
    monkeypatch.setattr(config, "PROJECT", "")           # whatever project is open on this computer
    change = lambda **b: client.post("/api/projects", json=b)  # noqa: E731
    assert client.get("/api/projects").get_json() == {"open": "", "next": "", "projects": [{"id": "", "name": "First project", "open": True}]}
    made = change(action="create", name="  Maths   education ").get_json()
    assert made["projects"][1] == {"id": "maths-education", "name": "Maths education", "open": False} and made["next"] == ""
    assert change(action="create", name="maths education").status_code == 422, "the same name twice"
    assert change(action="create", name="").status_code == 422 and change(action="create", name="x" * 61).status_code == 422
    assert change(action="create", name="Maths education!").get_json()["projects"][2]["id"] == "maths-education-2", "ids never clash"
    assert change(action="create", name="../../etc").get_json()["projects"][3]["id"] == "etc", "an id is plain letters only"
    assert change(action="rename", id="", name="Epidemiology thesis").get_json()["projects"][0]["name"] == "Epidemiology thesis"
    assert change(action="open", id="nope").status_code == 404
    assert change(action="open", id="maths-education").get_json()["next"] == "maths-education"
    assert json.loads(projects.FILE.read_text(encoding="utf-8"))["open"] == "maths-education"


def test_only_a_listed_project_with_a_plain_id_opens(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ROOT_DIR", tmp_path)
    monkeypatch.delenv("THESIS_STUDIO_DB", raising=False)
    write = lambda data: (tmp_path / "projects.json").write_text(json.dumps(data), encoding="utf-8")  # noqa: E731
    assert config._open_project() == "", "no file: the first project"
    write({"open": "bio", "projects": [{"id": "bio", "name": "Bio"}]})
    assert config._open_project() == "bio"
    write({"open": "../x", "projects": [{"id": "../x", "name": "Bad"}]})
    assert config._open_project() == "", "never a path"
    write({"open": "gone", "projects": []})
    assert config._open_project() == ""
    (tmp_path / "projects.json").write_text("not json", encoding="utf-8")
    assert config._open_project() == ""


def test_connecting_claude_runs_the_script_and_says_what_it_said(client, monkeypatch):  # noqa: F811
    ran = []
    def fake(command, **kw):
        ran.append(command)
        return subprocess.CompletedProcess(command, fake.code, stdout=fake.said, stderr="")
    monkeypatch.setattr(claude_link.subprocess, "run", fake)
    monkeypatch.setenv("PREVALENS_CLAUDE_CONFIG", "C:/somewhere/config.json")
    fake.code, fake.said = 0, "Config: x\nDone. Quit the Claude desktop app completely and open it again to load the change.\n"
    assert client.post("/api/claude").get_json()["message"].startswith("Done. Quit the Claude desktop app")
    assert ran[0][1].endswith("register_mcp.py") and ran[0][2:] == ["--config", "C:/somewhere/config.json"]
    fake.code, fake.said = 1, "Could not find claude_desktop_config.json. Open Claude Desktop once."
    r = client.post("/api/claude")
    assert r.status_code == 422 and "Could not find" in r.get_json()["error"]
    assert client.post("/api/offline-model", json={"action": "claude"}).get_json()["choice"] == "claude"
