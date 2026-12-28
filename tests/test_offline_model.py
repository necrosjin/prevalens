"""The offline model: the first-start choice, a checked download that can stop and carry on, and filling blanks."""
import hashlib
import io
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from test_api import client  # noqa: F401  (fixture)

from thesis_studio.services import offline_model as om

ABSTRACT = "Homework is common in schools. Teachers in Lagos were asked about it at length. Most of them liked the textbook."


@pytest.fixture
def web(tmp_path, monkeypatch):
    """Both files on a local web server that cuts the first answer for the model halfway."""
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as z:
        z.writestr("llama-server.exe", "program")
    files = {"/run.zip": packed.getvalue(), "/m.gguf": bytes(range(256)) * 4000}
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            data, start = files[self.path], int((self.headers.get("Range") or "bytes=0-")[6:-1])
            seen.append((self.path, start))
            self.send_response(206 if start else 200)
            self.send_header("Content-Length", str(len(data) - start))
            self.end_headers()
            self.wfile.write(data[start:len(data) // 2] if seen.count(("/m.gguf", 0)) == 1 and not start and self.path == "/m.gguf"
                             else data[start:])

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for name, path in (("RUNNER", "/run.zip"), ("MODEL", "/m.gguf")):
        data = files[path]
        monkeypatch.setattr(om, name, {"name": path[1:], "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                                       "url": f"http://127.0.0.1:{server.server_port}{path}"})
    monkeypatch.setattr(om, "ROOT", tmp_path / "offline-model")
    monkeypatch.setattr(om, "CHOICE", tmp_path / "choice.json")
    monkeypatch.setattr(om, "WAIT", 0)
    monkeypatch.setattr(om, "_error", None)
    monkeypatch.setattr(om, "supported", lambda: True)
    monkeypatch.setattr(om, "_try_runner", lambda folder: None)
    yield seen
    server.shutdown()


def _finished() -> dict:
    om._thread.join(20)
    return om.status()


def test_choosing_manual_downloads_nothing_and_does_not_set_the_app_up(web, client):  # noqa: F811
    assert client.get("/api/offline-model").get_json()["choice"] is None
    before = client.get("/api/settings").get_json()["values"]
    out = client.post("/api/offline-model", json={"action": "manual"}).get_json()
    assert (out["choice"], out["state"], web) == ("manual", "absent", [])
    assert client.get("/api/settings").get_json()["values"] == before, "a setting would make a new database count as set up"
    om.resume()
    assert web == []


def test_download_carries_on_after_a_cut_and_is_checked(web):
    om.act("download")
    s = _finished()
    assert (s["state"], s["error"], s["done"]) == ("ready", None, s["total"])
    assert [p for p, _ in web] == ["/run.zip", "/m.gguf", "/m.gguf"] and web[2][1] > 0, "the second try carries on"
    assert om.act("remove")["state"] == "absent" and om.status()["done"] == 0


def test_a_damaged_file_is_refused_and_deleted(web, monkeypatch):
    monkeypatch.setitem(om.MODEL, "sha256", "0" * 64)
    om.act("download")
    s = _finished()
    assert s["state"] == "absent" and "damaged" in s["error"]
    assert not om._part(om.MODEL).exists()


def test_blanks_are_filled_from_the_abstract_and_an_edited_abstract_is_read_again(client, monkeypatch):  # noqa: F811
    code = client.post("/api/papers", json={"title": "Homework", "abstract": ABSTRACT, "aim": "My aim"}).get_json()["code"]
    row = lambda: client.get("/api/findings-table").get_json()[0]                       # noqa: E731
    assert row()["for_model"] and row()["findings"] is None
    monkeypatch.setattr(om, "pick", lambda s: {"aim": [s[0]], "method": [s[1]], "findings": [s[2]]})
    assert client.post("/api/findings-table/pick", json={"code": code}).status_code == 200
    r = row()
    assert (r["aim"], r["aim_from"]) == ("My aim", "saved"), "the student's words stay"
    assert (r["findings"], r["findings_from"], r["for_model"]) == ("Most of them liked the textbook.", "model", False)
    client.patch(f"/api/papers/{code}", json={"abstract": "Nothing is said here."})
    assert row()["findings"] is None and row()["for_model"]


def test_the_helper_answers_from_the_help_text_only_when_asked_properly(client, monkeypatch):  # noqa: F811
    ask = lambda **b: client.post("/api/offline-model/explain", json={"page": "Papers", "text": "Your library.", **b})  # noqa: E731
    assert ask(question="What is this?").status_code == 422, "no model, no answer"
    sent = []
    monkeypatch.setattr(om, "ready", lambda: True)
    monkeypatch.setattr(om, "_serve", lambda: None)
    monkeypatch.setattr(om, "_ask", lambda path, q, t: sent.append(q) or {"choices": [{"message": {"content": '{"answer": " Your papers. "}'}}]})
    assert ask(question="What is this?").get_json() == {"answer": "Your papers."}
    assert sent[0]["messages"][-1]["content"] == "Page: Papers\nHelp text: Your library.\n\nQuestion: What is this?"
    ask(question="How many?", screen="Library\n13  papers")
    assert sent[1]["messages"][-1]["content"].endswith("Help text: Your library.\nOn the screen now: Library 13 papers\n\nQuestion: How many?")
    assert len(sent[1]["messages"]) > len(sent[0]["messages"]) and "screen" in sent[1]["messages"][0]["content"], "its own examples"
    sent[:] = sent[:1]
    assert ask(question=" ").status_code == 422 and ask(question="x" * 301).status_code == 422 and len(sent) == 1
    monkeypatch.setattr(om, "stop", lambda: None)
    monkeypatch.setattr(om, "_ask", lambda *a: {"choices": [{"message": {"content": '{"answer": ""}'}}]})
    assert "did not answer" in ask(question="What is this?").get_json()["error"], "an empty answer is not shown as one"


def test_the_model_can_only_quote(monkeypatch):
    monkeypatch.setattr(om, "ready", lambda: True)
    monkeypatch.setattr(om, "_serve", lambda: None)
    monkeypatch.setattr(om, "_ask", lambda *a: {"choices": [{"message": {"content": '{"aim": [9], "method": [2, 1, 2], "findings": []}'}}]})
    assert om.pick(["One.", "Two."]) == {"aim": [], "method": ["One.", "Two."], "findings": []}
