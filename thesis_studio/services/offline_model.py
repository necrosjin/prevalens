"""The optional offline model: a small language model that runs on this computer and finds the aim, method and
findings in an abstract. The student chooses it on the first start; the app works without it.

Two pinned files are fetched once, checked against their checksums, and kept outside the database: the model
(MiniCPM5-2B, Apache 2.0) and the program that runs it (llama.cpp, MIT). Nothing about a paper leaves the computer."""
from __future__ import annotations

import atexit
import hashlib
import json
import logging
import os
import platform
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from .. import config
from ..literature.http import _context as ssl_context
from .common import RuleViolation

log = logging.getLogger("thesis_studio")
ROOT = config.OFFLINE_MODEL_DIR
CHOICE = config.ROOT_DIR / "offline_model.json"     # one answer for all projects; not a setting: any setting marks a database as set up

# shortcut: the processor-only Windows build, add the others (and graphics cards) once they can be tested
RUNNER = {"name": "llama-b13735-bin-win-cpu-x64.zip", "size": 27_794_999,
          "sha256": "00c6c040dd4937e81dd1a0c9960a2e7c26d6b72eb80c0c69d4c42e1f679c21fc",
          "url": "https://github.com/ggml-org/llama.cpp/releases/download/b13735/llama-b13735-bin-win-cpu-x64.zip"}
MODEL = {"name": "MiniCPM5-2B-Q4_K_M.gguf", "size": 1_561_318_368,
         "sha256": "ec2d5801640099e97d8d7e8003ad4d81f336e757811f03a26173dddf386602fd",
         "url": "https://huggingface.co/openbmb/MiniCPM5-2B-GGUF/resolve/8ad02b786ab81e33d465e1c80562640c55ab2877/"
                "MiniCPM5-2B-Q4_K_M.gguf"}
TRIES, WAIT = 5, 3
MAX_SENTENCES = 40
PARTS = ("aim", "method", "findings")

_lock = threading.Lock()                       # one download thread
_serve_lock = threading.Lock()                 # one question at a time
_stop = threading.Event()
_thread: threading.Thread | None = None
_error: str | None = None
_server: dict = {}


class _Paused(Exception):
    pass


# ------------------------------------------------------------------ choice and state
def supported() -> bool:
    return sys.platform == "win32" and platform.machine().upper() == "AMD64"


def _exe() -> Path:
    return ROOT / RUNNER["name"].removesuffix(".zip") / "llama-server.exe"


def _part(item: dict) -> Path:
    return ROOT / (item["name"] + ".part")


def ready() -> bool:
    return _exe().exists() and (ROOT / MODEL["name"]).exists()


def _choice() -> str | None:
    try:
        return json.loads(CHOICE.read_text(encoding="utf-8")).get("choice")
    except (OSError, ValueError, AttributeError):
        return None


def _choose(choice: str) -> None:
    CHOICE.parent.mkdir(parents=True, exist_ok=True)
    CHOICE.write_text(json.dumps({"choice": choice}), encoding="utf-8")


def _have(item: dict, done: Path) -> int:
    return item["size"] if done.exists() else _part(item).stat().st_size if _part(item).exists() else 0


def status() -> dict:
    running = bool(_thread and _thread.is_alive())
    return {"supported": supported(), "choice": _choice(), "error": _error,
            "state": "ready" if ready() else "downloading" if running else "absent",
            "done": _have(RUNNER, _exe()) + _have(MODEL, ROOT / MODEL["name"]), "total": RUNNER["size"] + MODEL["size"]}


def act(action: str) -> dict:
    if action in ("manual", "claude"):             # how the student chose to work; neither downloads anything
        _choose(action)
    elif action == "download":
        if not supported():
            raise RuleViolation("The offline model needs 64-bit Windows for now. The rest of the app works without it.")
        _choose("download")
        _start()
    elif action == "pause":
        _halt()
    elif action == "remove":
        _halt()
        stop()
        for path in (ROOT / MODEL["name"], _part(MODEL), _part(RUNNER)):
            path.unlink(missing_ok=True)
        shutil.rmtree(_exe().parent, ignore_errors=True)
        _choose("manual")
    else:
        raise RuleViolation(f"Unknown action {action!r}.")
    return status()


def resume() -> None:
    """On start: carry on with a download that closing the app cut off."""
    if supported() and _choice() == "download" and not ready():
        _start()


# ------------------------------------------------------------------ download
def _start() -> None:
    global _thread, _error
    with _lock:
        if ready() or (_thread and _thread.is_alive()):
            return
        _error = None
        _stop.clear()
        _thread = threading.Thread(target=_download, daemon=True)
        _thread.start()


def _halt() -> None:
    _stop.set()
    if _thread:
        _thread.join(70)                       # a stalled connection gives up after 60 seconds


def _download() -> None:
    global _error
    try:
        ROOT.mkdir(parents=True, exist_ok=True)
        s = status()
        if shutil.disk_usage(ROOT).free < s["total"] - s["done"] + 500_000_000:
            raise RuleViolation(f"Not enough free space on the disk that holds {ROOT}: about 2.1 GB is needed.")
        # The small program first: if it cannot run here, the student learns that before the large download.
        if not _exe().exists():
            packed, folder = _fetch(RUNNER), _exe().parent
            shutil.rmtree(folder, ignore_errors=True)
            with zipfile.ZipFile(packed) as z:
                z.extractall(folder)
            packed.unlink()
            _try_runner(folder)
        _fetch(MODEL).replace(ROOT / MODEL["name"])
        log.info("Offline model ready")
    except _Paused:
        pass
    except Exception as e:                     # it runs in the background: the page is the only place to say so
        log.warning("Offline model download: %s", e, exc_info=True)
        _error = str(e)


def _fetch(item: dict) -> Path:
    """Downloads to a .part file, carrying on where an earlier try stopped, and checks it."""
    part, digest, have = _part(item), hashlib.sha256(), 0
    if part.exists():
        with part.open("rb") as f:
            while chunk := f.read(1 << 20):
                digest.update(chunk)
                have += len(chunk)
    reason: object = "the connection closed"
    for attempt in range(TRIES):
        if have >= item["size"]:
            break
        if attempt and _stop.wait(WAIT):
            raise _Paused
        try:
            headers = {"User-Agent": config.APP_TOKEN} | ({"Range": f"bytes={have}-"} if have else {})
            with urllib.request.urlopen(urllib.request.Request(item["url"], headers=headers), timeout=60,
                                        context=ssl_context()) as r:
                if have and r.status != 206:   # this server cannot carry on: start again
                    digest, have = hashlib.sha256(), 0
                with part.open("ab" if have else "wb") as f:
                    while chunk := r.read(1 << 18):
                        if _stop.is_set():
                            raise _Paused
                        f.write(chunk)
                        digest.update(chunk)
                        have += len(chunk)
        except (OSError, urllib.error.URLError) as e:
            reason = e
    if have < item["size"]:
        raise RuleViolation(f"The download stopped ({reason}). Press Continue: what you have so far is kept.")
    if digest.hexdigest() != item["sha256"]:
        part.unlink()
        raise RuleViolation("The downloaded file was damaged and has been deleted. Please try again.")
    return part


def _try_runner(folder: Path) -> None:
    _no_error_window()
    try:
        ok = subprocess.run([str(folder / "llama-server.exe"), "--version"], capture_output=True, timeout=60,
                            creationflags=_NO_WINDOW).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        ok = False
    if not ok:
        shutil.rmtree(folder, ignore_errors=True)
        raise RuleViolation("The program that runs the model does not start on this computer. It usually needs "
                            "Microsoft's Visual C++ files: install https://aka.ms/vs/17/release/vc_redist.x64.exe "
                            "and press Continue.")


_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _no_error_window() -> None:
    """A missing DLL should come back as an error, not as a Windows message box nobody asked for."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)


# ------------------------------------------------------------------ asking the model
# The model only names sentence numbers, so the table can quote the abstract and never shows invented text.
_SYSTEM = (
    "You sort the sentences of a research abstract. Sentences are numbered. Give the numbers of the sentences that state:\n"
    "aim: what this study set out to do (usually one sentence; not background about the topic)\n"
    "method: how this study was done: design, place, people or data, measurements, analysis\n"
    "findings: what this study found; not background, not advice\n"
    "At most 3 numbers for each. If the abstract does not say, give an empty list. Answer in JSON.")
_EXAMPLE = (
    "1. Many cities have lost trees.\n2. Little is known about how residents see this.\n"
    "3. We studied how residents of Leeds value street trees.\n4. We interviewed 30 residents in 2019.\n"
    "5. Interviews were coded by theme.\n6. Most residents valued shade above beauty.\n"
    "7. Older residents worried about falling branches.\n8. Councils should ask residents before planting.")
_NUMBERS = {"type": "array", "items": {"type": "integer", "minimum": 1, "maximum": MAX_SENTENCES}, "maxItems": 3}
_SCHEMA = {"type": "object", "properties": {p: _NUMBERS for p in PARTS}, "required": list(PARTS),
           "additionalProperties": False}


def pick(sentences: list[str]) -> dict[str, list[str]]:
    """The sentences on the aim, the method and the findings, word for word, in the order of the abstract."""
    if not ready():
        raise RuleViolation("The offline model is not downloaded. You can get it in Settings.")
    sentences = sentences[:MAX_SENTENCES]
    question = {"messages": [{"role": "system", "content": _SYSTEM}, {"role": "user", "content": _EXAMPLE},
                             {"role": "assistant", "content": '{"aim": [3], "method": [4, 5], "findings": [6, 7]}'},
                             {"role": "user", "content": "\n".join(f"{i}. {s}" for i, s in enumerate(sentences, 1))}],
                "temperature": 0, "max_tokens": 120, "chat_template_kwargs": {"enable_thinking": False},
                "response_format": {"type": "json_schema", "json_schema": {"name": "picks", "schema": _SCHEMA, "strict": True}}}
    return _answer(question, lambda out: {p: [sentences[n - 1] for n in sorted(set(out[p])) if 1 <= n <= len(sentences)]
                                          for p in PARTS})


MAX_QUESTION, MAX_HELP = 300, 3000
_HELPER = ("You are the helper inside a desktop app that students use to choose a thesis topic. Answer the student's question "
           "about the page they are on. Use only the help text. Two short sentences at most. If the help text does not answer "
           "the question, set in_help to false and say that the help does not say. Never choose for the student.")
# in_help is not used: the model sets it wrongly. But without it, it adds "the help does not say" to good answers (40 questions tried).
_REPLY = {"type": "object", "properties": {"in_help": {"type": "boolean"}, "answer": {"type": "string"}},
          "required": ["in_help", "answer"], "additionalProperties": False}


_NOTES = "Page: Notes\nHelp text: The list shows your saved notes, newest first. Click a note to open it. New note adds one.\n\nQuestion: "
# Two worked examples. Without them it says yes to things no help text mentions, such as undo (tried on 95 questions).
_SHOWN = [{"role": "user", "content": _NOTES + "Can I undo a change to a note?"},
          {"role": "assistant", "content": '{"in_help": false, "answer": "The help for this page does not say."}'},
          {"role": "user", "content": _NOTES + "How do I add a note?"},
          {"role": "assistant", "content": '{"in_help": true, "answer": "Use New note."}'}]


MAX_SCREEN = 2500
_SEES = (" You also get the text that is on the student's screen now. Use it for questions about the student's own work, and say "
         "only what it shows.")
_NOTES_SEEN = (_NOTES[:-len("\n\nQuestion: ")] + "\nOn the screen now: Notes. 3 notes. Lab visit, 12 May. Budget talk, 20 May. "
               "Ethics form, 2 June. New note\n\nQuestion: ")
_SHOWN_SEEN = [{"role": "user", "content": _NOTES_SEEN + "How many notes do I have?"},
               {"role": "assistant", "content": '{"in_help": true, "answer": "Three: Lab visit, Budget talk and Ethics form."}'},
               {"role": "user", "content": _NOTES_SEEN + "Which note is the most important?"},
               {"role": "assistant", "content": '{"in_help": false, "answer": "That is for you to judge. The screen shows three notes: '
                                                'Lab visit, Budget talk and Ethics form."}'},
               {"role": "user", "content": _NOTES_SEEN + "When is my exam?"},
               {"role": "assistant", "content": '{"in_help": false, "answer": "The help and the screen do not say."}'}]


def explain(page: str, text: str, question: str, screen: str | None = None) -> str:
    """A short answer to a question about one page, from that page's help text and, when given, the text on the screen."""
    if not ready():
        raise RuleViolation("The offline model is not downloaded. You can get it in Settings.")
    page, text, question, screen = (" ".join(str(x or "").split()) for x in (page, text, question, screen))
    if not question or not text:
        raise RuleViolation("Write a question first.")
    if len(question) > MAX_QUESTION:
        raise RuleViolation(f"Keep the question under {MAX_QUESTION} characters.")
    seen = f"\nOn the screen now: {screen[:MAX_SCREEN]}" if screen else ""
    ask = {"messages": [{"role": "system", "content": _HELPER + (_SEES if seen else "")}, *_SHOWN, *(_SHOWN_SEEN if seen else []),
                        {"role": "user", "content": f"Page: {page[:80]}\nHelp text: {text[:MAX_HELP]}{seen}\n\nQuestion: {question}"}],
           "temperature": 0, "max_tokens": 200, "chat_template_kwargs": {"enable_thinking": False},
           "response_format": {"type": "json_schema", "json_schema": {"name": "reply", "schema": _REPLY, "strict": True}}}
    return _answer(ask, _said)


def _said(out: dict) -> str:
    answer = out["answer"].strip()
    if not answer:
        raise ValueError("an empty answer")
    return answer


def _answer(question: dict, read):
    """One question to the model, and what `read` makes of its JSON answer."""
    with _serve_lock:
        try:
            _serve()
            return read(json.loads(_ask("/v1/chat/completions", question, 300)["choices"][0]["message"]["content"]))
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
            log.warning("Offline model: %s", e)
            stop()                             # a fresh start next time
            raise RuleViolation("The offline model did not answer. Close other programs to free memory, then try "
                                "again.") from None


def _ask(path: str, body: dict | None, timeout: float) -> dict:
    req = urllib.request.Request(f"http://127.0.0.1:{_server['port']}{path}", json.dumps(body).encode() if body else None,
                                 {"Content-Type": "application/json", "Authorization": f"Bearer {_server['key']}"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=timeout) as r:
        return json.load(r)


def _serve() -> None:
    if _server and _server["process"].poll() is None:
        return
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    _no_error_window()
    key = secrets.token_hex(16)
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.LOG_DIR / "offline_model.log", "wb") as out:
        # It drops the model from memory after a minute without questions, and it ends with the app.
        # shortcut: if the app is killed by force the idle program stays until a restart, use a Windows job object if that matters
        process = subprocess.Popen(
            [str(_exe()), "--model", str(ROOT / MODEL["name"]), "--host", "127.0.0.1", "--port", str(port),
             "--ctx-size", "8192", "--parallel", "1", "--offline", "--no-webui", "--sleep-idle-seconds", "60"],
            env={**os.environ, "LLAMA_API_KEY": key}, stdin=subprocess.DEVNULL, stdout=out, stderr=out,
            creationflags=_NO_WINDOW)
    _server.update(process=process, port=port, key=key)
    for _ in range(240):
        if process.poll() is not None:
            raise OSError(f"the model's program ended with code {process.returncode}")
        try:
            _ask("/health", None, 5)
            return
        except OSError:                        # still loading
            time.sleep(0.5)
    raise OSError("the model did not load in two minutes")


def stop() -> None:
    process = _server.get("process")
    if process and process.poll() is None:
        process.terminate()
        process.wait(10)
    _server.clear()


atexit.register(stop)
