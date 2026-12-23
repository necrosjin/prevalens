"""Rewrite <hub folder>/data/hub_data.json and Thesis Hub.html from the database (legacy installations only).

The JSON keeps the hub's original format, so the existing build_hub.py renders it; the new
fields it does not know about (criterion keys, overall gate, ...) are simply extra keys.
The original hub_data.json is copied to hub_data.original.json the first time.
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import sqlite3
from pathlib import Path

from ..config import APP_NAME
from ..services.cards import list_topics
from ..services.common import now_iso, today_iso
from ..services.framework import STATUS_LABELS
from ..services.records import list_decisions, list_open_questions
from ..services.scoring import score_values
from ..services.settings import active_weight_set, budget, get_criteria, get_gate_checks, get_setting
from ..services.topics import get_topic_row, topic_cost

QUESTION_LABELS = {"open": "Open", "later": "Later", "done": "Done"}


def _k(amount: float | None) -> float | None:
    if amount is None:
        return None
    k = amount / 1000
    return int(k) if k == int(k) else round(k, 1)


def _band_range(b: dict, cur: str = "") -> str:
    lo, hi = b.get("min_pkr") or 0, b.get("max_pkr")
    cur = f"{cur} " if cur else ""
    if not lo:
        return f"Under {cur}{_k(hi)}k"
    if hi is None:
        return f"Over {cur}{_k(lo)}k"
    return f"{cur}{_k(lo)}k – {_k(hi)}k"


def build_hub_data(conn: sqlite3.Connection) -> dict:
    meta = get_setting(conn, "meta") or {}
    plan = get_setting(conn, "plan") or {}
    ws = active_weight_set(conn)
    criteria = {c["key"]: c for c in get_criteria(conn)}
    b = budget(conn)
    from ..services.profile import get_profile
    cur = get_profile(conn)["currency"]

    tiers = [dict(r) for r in conn.execute("SELECT * FROM tiers ORDER BY sort_order")]
    systems = []
    for s in conn.execute("SELECT * FROM body_systems ORDER BY sort_order"):
        cells = {}
        for c in conn.execute("SELECT * FROM framework_cells WHERE system_id = ?", (s["id"],)):
            cells[c["tier_key"]] = {"examples": c["examples"], "status": STATUS_LABELS[c["status"]],
                                    "code": c["code"]}
        systems.append({"name": s["name"], "code": s["code"], "cells": cells})

    gate_labels = []
    for g in get_gate_checks(conn):
        if g["key"] == "budget" and not b["applies"]:
            continue
        label = g["label"]
        if g["key"] == "budget" and b["amount_pkr"] is not None:
            label += f" ({cur} {b['amount_pkr']:,.0f}{', provisional' if b['provisional'] else ''})"
        gate_labels.append(label)

    topics = []
    for row in list_topics(conn):
        t = get_topic_row(conn, row["code"])
        cost = topic_cost(conn, t)
        topics.append({
            "id": t["code"], "date_added": (t["created_at"] or "")[:10], "title": t["title"],
            "question": t["research_question"], "tier": (row["tier"] or "").capitalize(), "system": row["system"],
            "design": t["study_design"], "cost_low_pkr_k": _k(cost["low_pkr"]), "cost_high_pkr_k": _k(cost["high_pkr"]),
            "sample_availability": t["sample_availability"], "sample_cost_pkr": t["sample_cost_pkr"],
            "sample_source": t["sample_source"], "gate": row["gate"], "status": t["status"], "notes": t["notes"],
            "scores": score_values(conn, t["id"]), "cell": row["cell"],
        })

    return {
        "meta": {
            "title": meta.get("title"), "student": meta.get("student"), "programme": meta.get("programme"),
            "supervisor": meta.get("supervisor"), "last_updated": today_iso(),
            "current_phase": plan.get("current_phase"), "next_step": plan.get("next_step"),
            "timeline_note": meta.get("timeline_note"),
        },
        "phases": [{"name": p["name"], "when": p["period"], "status": p["status"], "work": p["work"],
                    "output": p["output"]} for p in conn.execute("SELECT * FROM phases ORDER BY sort_order")],
        "framework": {
            "tiers": [{"id": t["key"], "label": t["label"], "definition": t["definition"],
                       "cost_note": t["cost_note"]} for t in tiers],
            "systems": systems,
        },
        "scoring": {
            "status": "Approved" if ws["status"] == "approved" else "Proposed, waiting for your approval",
            "gate": gate_labels,
            "weights": [{"criterion": criteria[k]["label"], "weight": int(w) if w == int(w) else w, "key": k}
                        for k, w in ws["weights"].items() if w > 0],
            "rule": ("A topic must pass every gate check before it is scored. Each criterion is scored 0–5; "
                     "the weighted total is out of 100."),
        },
        "cost_bands": [{"band": cb["band"], "range": _band_range(cb, cur)} for cb in get_setting(conn, "cost_bands") or []],
        "topics": topics,
        "search_log": [{"date": s["searched_on"], "tool": s["tool"], "query": s["query"], "filters": s["filters"],
                        "hits": s["hits"], "relevant": s["relevant"], "for": s["purpose"], "notes": s["notes"]}
                       for s in conn.execute("SELECT * FROM searches ORDER BY id")],
        "decisions": [{"date": d["decided_on"], "decision": d["decision"]} for d in list_decisions(conn)],
        "open_questions": [{"id": q["id"], "question": q["question"], "owner": q["owner"],
                            "status": QUESTION_LABELS[q["status"]]} for q in list_open_questions(conn)],
        "folders": get_setting(conn, "folders") or [],
        "_generated": {"by": APP_NAME, "at": now_iso(),
                       "note": f"Written from the app's database. Edit in {APP_NAME}, not here."},
    }


def _load_build_hub(build_hub_path: Path):
    spec = importlib.util.spec_from_file_location("build_hub", build_hub_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _content(data: dict) -> dict:
    """The hub data without the parts that change on every write (timestamps)."""
    d = json.loads(json.dumps(data))
    d.pop("_generated", None)
    d.get("meta", {}).pop("last_updated", None)
    return d


def export_hub(conn: sqlite3.Connection, thesis_dir: str | Path, force: bool = False) -> dict:
    """Write hub_data.json and Thesis Hub.html (and the CSV copies) into ``thesis_dir``.

    Nothing is written when only the timestamps would change, so closing the app does not
    leave the files modified for no reason.
    """
    thesis_dir = Path(thesis_dir)
    hub_json = thesis_dir / "data" / "hub_data.json"
    original = thesis_dir / "data" / "hub_data.original.json"
    if hub_json.exists() and not original.exists():
        shutil.copy2(hub_json, original)
    data = build_hub_data(conn)
    if not force and hub_json.exists():
        try:
            current = json.loads(hub_json.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            current = None
        if current is not None and "_generated" in current and _content(current) == _content(data):
            return {"written": [], "unchanged": True,
                    "backup_of_original": str(original) if original.exists() else None}
    hub_json.parent.mkdir(parents=True, exist_ok=True)
    hub_json.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    written = [hub_json]
    build_hub = thesis_dir / "build_hub.py"
    if build_hub.exists():
        module = _load_build_hub(build_hub)
        # build_hub.render mutates topics (adds total_score); give it its own copy.
        html = module.render(json.loads(json.dumps(data)))
        out = thesis_dir / "Thesis Hub.html"
        out.write_text(html, encoding="utf-8", newline="\n")
        module.export_csv(json.loads(json.dumps(data)))
        written += [out, thesis_dir / "data" / "topics.csv", thesis_dir / "data" / "search_log.csv"]
    return {"written": [str(p) for p in written], "unchanged": False,
            "backup_of_original": str(original) if original.exists() else None}
