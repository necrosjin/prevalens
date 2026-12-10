"""Import of an old Thesis Hub (data/hub_data.json) into a new, empty database: the legacy route for
installations that started before the app had its own setup. New users never need it.

The import runs once, into an empty database, as one transaction: either everything
arrives or nothing does. Every row is written through the change log with actor "import".
On top of the hub's content it adds the app's starting design: a profile read from the hub's meta,
criteria and rubrics worded for that profile, the supervisor-fit criterion with the default weights,
and the settings defaults (budget and cost bands from the hub's meta when it has them).
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

from ..db.connection import write_tx
from ..services import seed
from ..services.audit import log_change
from ..services.common import Actor, RuleViolation, dumps, now_iso
from ..services.framework import cell_code, find_cell, normalize_cell_status

IMPORT_ACTOR = Actor("import", "import", tool="hub_import", source="data/hub_data.json")

PHASE_STATUS = {"todo": "todo", "next": "next", "current": "current", "done": "done"}
QUESTION_STATUS = {"open": "open", "later": "later", "done": "done"}


class AlreadyImported(RuleViolation):
    pass


def is_empty(conn: sqlite3.Connection) -> bool:
    return conn.execute("SELECT count(*) FROM settings").fetchone()[0] == 0


def _system_code(name: str, used: set[str]) -> str:
    code = seed.SYSTEM_CODES.get(name.strip().lower())
    if not code:
        code = re.sub(r"[^A-Z]", "", name.upper())[:5] or "SYS"
    base, n = code, 2
    while code in used:
        code, n = f"{base}{n}", n + 1
    used.add(code)
    return code


def _gate_key(text: str, used: set[str], index: int) -> str:
    low = text.lower()
    for word, key in seed.GATE_KEYWORDS:
        if word in low and key not in used:
            used.add(key)
            return key
    key = f"gate_{index + 1}"
    used.add(key)
    return key


def _insert(conn: sqlite3.Connection, table: str, values: dict, entity: str, entity_id_field: str | None = None,
            actor: Actor = IMPORT_ACTOR) -> int:
    cur = conn.execute(f"INSERT INTO {table} ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
                       list(values.values()))
    entity_id = values[entity_id_field] if entity_id_field else cur.lastrowid
    log_change(conn, actor, entity, entity_id, "create", None,
               {k: v for k, v in values.items() if v not in (None, "") and k not in ("created_at", "updated_at")})
    return cur.lastrowid


def _setting(conn: sqlite3.Connection, key: str, value) -> None:
    _insert(conn, "settings", {"key": key, "value": dumps(value), "updated_at": now_iso()}, "setting", "key")


def _parse_k(value) -> float | None:
    """Hub costs are in thousands of PKR ('cost_low_pkr_k')."""
    if value in (None, "", "?"):
        return None
    try:
        return float(value) * 1000
    except (TypeError, ValueError):
        return None


def _parse_bands(bands) -> list[dict] | None:
    """The hub's cost bands, written as "Under X 150k", "X 150k - 500k" and "Over X 500k"."""
    out = []
    for b in bands or []:
        text = str(b.get("range") or "")
        nums = [float(n) * (1000 if k.lower() == "k" else 1) for n, k in re.findall(r"(\d+(?:\.\d+)?)\s*([kK]?)", text)]
        if not nums or not b.get("band"):
            return None
        if text.lower().startswith("under"):
            lo, hi = 0, nums[0]
        elif text.lower().startswith("over"):
            lo, hi = nums[0], None
        elif len(nums) >= 2:
            lo, hi = nums[0], nums[1]
        else:
            return None
        out.append({"band": b["band"], "min_pkr": lo, "max_pkr": hi})
    return out or None


def _num(value) -> float | None:
    try:
        return None if value in (None, "", "?") else float(value)
    except (TypeError, ValueError):
        return None


def import_hub(conn: sqlite3.Connection, hub_path: str | Path) -> dict:
    """Import hub_data.json into an empty database. Returns counts of what was imported."""
    hub = json.loads(Path(hub_path).read_text(encoding="utf-8"))
    if not is_empty(conn):
        raise AlreadyImported("The database already has data; the hub is imported only once.")
    ts = now_iso()
    counts: dict[str, int] = {}
    with write_tx(conn):
        meta = hub.get("meta", {})
        _setting(conn, "meta", {k: meta.get(k) for k in ("title", "student", "programme", "supervisor",
                                                          "timeline_note")})
        _setting(conn, "plan", {"current_phase": meta.get("current_phase"), "next_step": meta.get("next_step")})
        _setting(conn, "folders", hub.get("folders", []))
        _setting(conn, "imported_from_hub", {"path": str(hub_path), "at": ts,
                                             "hub_last_updated": meta.get("last_updated")})
        for key, value in seed.DEFAULT_SETTINGS.items():
            _setting(conn, key, value)
        # The profile, from the hub's meta, so criteria and gates can be worded for this student.
        from ..services.profile import get_profile, profile_from_hub_meta
        from ..services.setup import bands_for, criteria_for
        _setting(conn, "profile", profile_from_hub_meta(meta))
        profile = get_profile(conn)
        budget = _num(meta.get("budget"))
        if budget is not None:
            conn.execute("UPDATE settings SET value = ? WHERE key = 'budget'",
                         (dumps({"applies": True, "amount_pkr": budget, "provisional": True,
                                 "note": "From the hub; replace it when your department confirms the real budget."}),))
            conn.execute("UPDATE settings SET value = ? WHERE key = 'cost_bands'", (dumps(bands_for(budget)),))
        hub_bands = _parse_bands(hub.get("cost_bands"))
        if hub_bands:
            conn.execute("UPDATE settings SET value = ? WHERE key = 'cost_bands'", (dumps(hub_bands),))
        criteria = criteria_for(profile)

        # Plan
        for i, p in enumerate(hub.get("phases", [])):
            _insert(conn, "phases", {"name": p["name"], "period": p.get("when"),
                                     "status": PHASE_STATUS.get(str(p.get("status", "todo")).lower(), "todo"),
                                     "work": p.get("work"), "output": p.get("output"), "sort_order": i}, "phase")
        counts["phases"] = len(hub.get("phases", []))

        # Disease map
        fw = hub.get("framework", {})
        for i, t in enumerate(fw.get("tiers", [])):
            _insert(conn, "tiers", {"key": t["id"], "label": t["label"], "definition": t.get("definition"),
                                    "cost_note": t.get("cost_note"), "sort_order": i}, "tier", "key")
        used_codes: set[str] = set()
        n_cells = 0
        for i, s in enumerate(fw.get("systems", [])):
            code = s["code"] if s.get("code") and s["code"] not in used_codes else _system_code(s["name"], used_codes)
            used_codes.add(code)
            system_id = _insert(conn, "body_systems", {
                "code": code, "name": s["name"], "cross_cutting": 1 if "cross-cutting" in s["name"].lower() else 0,
                "sort_order": i}, "body_system", "code")
            for tier_key, cell in s.get("cells", {}).items():
                _insert(conn, "framework_cells", {
                    "code": cell_code(code, tier_key), "tier_key": tier_key, "system_id": system_id,
                    "examples": cell.get("examples"), "status": normalize_cell_status(cell.get("status", "to verify")),
                    "created_at": ts, "updated_at": ts}, "cell", "code")
                n_cells += 1
        counts["tiers"], counts["systems"], counts["cells"] = len(fw.get("tiers", [])), len(used_codes), n_cells

        # Criteria and weights
        for i, c in enumerate(criteria):
            _insert(conn, "criteria", {"key": c["key"], "label": c["label"], "description": c["description"],
                                       "kind": c["kind"], "scored_by": c["scored_by"], "floor": c["floor"],
                                       "rubric": dumps(c["rubric"]), "sort_order": i, "active": 1},
                    "criterion", "key")
        counts["criteria"] = len(criteria)
        scoring = hub.get("scoring", {})
        known_keys = {c["key"] for c in criteria}
        labels = {c["label"]: c["key"] for c in criteria} | seed.HUB_CRITERION_KEYS
        labels |= {lab: c["key"] for c in criteria for lab in (c["label"].split(" (")[0],)}
        hub_weights = {}
        for w in scoring.get("weights", []):
            # Files written by Thesis Studio carry the key; the original hub only has the label.
            key = w.get("key") if w.get("key") in known_keys else labels.get(w["criterion"])
            if key is None:
                raise RuleViolation(f"Unknown hub criterion {w['criterion']!r}; add it to seed.HUB_CRITERION_KEYS.")
            hub_weights[key] = float(w["weight"])
        from_studio = "_generated" in hub
        for name, status, active, weights, note in (
                ("Weights from hub_data.json" if from_studio else "Original hub proposal", "archived", 0, hub_weights,
                 f"From hub_data.json ({scoring.get('status', 'no status')})."),
                ("Proposal with supervisor fit", "proposed", 1, seed.PROPOSED_WEIGHTS,
                 "The app's suggested weights, with supervisor fit. Change and approve them in Settings.")):
            ws_id = _insert(conn, "weight_sets", {"name": name, "status": status, "is_active": active,
                                                   "note": note, "created_at": ts, "created_by": "import"},
                            "weight_set")
            conn.executemany("INSERT INTO criterion_weights (weight_set_id, criterion_key, weight) VALUES (?, ?, ?)",
                             [(ws_id, k, w) for k, w in weights.items()])
            log_change(conn, IMPORT_ACTOR, "weight_set", ws_id, "update", None, {"weights": weights})

        # Gate checks: the hub's wording, keyed and typed by seed.GATE_CHECKS.
        seed_gates = {g["key"]: g for g in seed.GATE_CHECKS}
        used_gate_keys: set[str] = set()
        for i, text in enumerate(scoring.get("gate", [])):
            key = _gate_key(text, used_gate_keys, i)
            g = seed_gates.get(key, {"mode": "judged", "label": text, "description": None})
            label = g["label"] if key == "budget" else text
            _insert(conn, "gate_checks", {"key": key, "label": label, "description": g.get("description"),
                                          "mode": g["mode"], "sort_order": i, "active": 1}, "gate_check", "key")
        counts["gate_checks"] = len(used_gate_keys)

        # Topics (the hub format), with their scores and overall gate.
        n_topics = 0
        for t in hub.get("topics", []):
            _import_topic(conn, t, ts)
            n_topics += 1
        counts["topics"] = n_topics

        # Search log
        n_search = 0
        for i, s in enumerate(hub.get("search_log", [])):
            _insert(conn, "searches", {
                "code": f"S-{i + 1:03d}", "searched_on": s.get("date") or ts[:10], "tool": s.get("tool") or "unknown",
                "query": s.get("query") or "", "filters": s.get("filters"), "hits": _int(s.get("hits")),
                "relevant": _int(s.get("relevant")), "purpose": s.get("for"), "notes": s.get("notes"),
                "created_at": ts, "created_by": "import"}, "search", "code")
            n_search += 1
        counts["searches"] = n_search

        # Records
        n_dec = 0
        for i, d in enumerate(hub.get("decisions", [])):
            _insert(conn, "decisions", {"code": f"D-{i + 1:03d}", "decided_on": d["date"], "decision": d["decision"],
                                        "created_at": ts, "created_by": "import"}, "decision", "code")
            n_dec += 1
        counts["decisions"] = n_dec
        for q in hub.get("open_questions", []):
            _insert(conn, "open_questions", {
                "id": q.get("id"), "question": q["question"], "owner": q.get("owner"),
                "status": QUESTION_STATUS.get(str(q.get("status", "open")).lower(), "open"),
                "created_at": ts, "created_by": "import"}, "open_question")
        counts["open_questions"] = len(hub.get("open_questions", []))
        # The hub format only held the health map, so the health lenses follow.
        from ..services.lenses import seed_lenses
        counts["lens_items"] = seed_lenses(conn)
    return counts


def _int(value) -> int | None:
    try:
        return None if value in (None, "") else int(value)
    except (TypeError, ValueError):
        return None


def _import_topic(conn: sqlite3.Connection, t: dict, ts: str) -> None:
    cell = find_cell(conn, str(t.get("tier", "")), str(t.get("system", "")))
    notes = [t.get("notes")] if t.get("notes") else []
    availability = str(t.get("sample_availability") or "").strip().lower()
    if availability and availability not in ("easy", "moderate", "hard"):
        notes.append(f"Sample availability (from hub): {t['sample_availability']}")
        availability = None
    code = str(t.get("id") or "").strip().upper()
    if not re.match(r"^T-\d+$", code):
        n = conn.execute("SELECT count(*) FROM topics").fetchone()[0] + 1
        if code:
            notes.append(f"Hub id: {t['id']}")
        code = f"T-{n:03d}"
    gate = str(t.get("gate") or "pending").lower()
    status = str(t.get("status") or "idea").lower()
    if status not in ("idea", "candidate", "shortlisted", "finalist", "chosen", "dropped"):
        notes.append(f"Hub status: {t.get('status')}")
        status = "idea"
    if gate == "fail" and status != "dropped":
        status = "dropped"
    low, high = _parse_k(t.get("cost_low_pkr_k")), _parse_k(t.get("cost_high_pkr_k"))
    if low is not None and high is not None and low > high:
        low, high = high, low
    topic_id = _insert(conn, "topics", {
        "code": code, "cell_id": cell["id"] if cell else None, "title": t.get("title") or code,
        "research_question": t.get("question"), "study_design": t.get("design"),
        "sample_availability": availability or None, "sample_cost_pkr": _num(t.get("sample_cost_pkr")),
        "sample_source": t.get("sample_source"), "cost_low_pkr": low, "cost_high_pkr": high,
        "status": status, "status_reason": "Gate failed (imported from the hub)" if gate == "fail" else None,
        "notes": "\n".join(n for n in notes if n) or None,
        "created_at": (t.get("date_added") or ts[:10]), "created_by": "import", "updated_at": ts}, "topic", "code")
    if gate in ("pass", "fail"):
        result = "pass" if gate == "pass" else "unknown"
        why = ("Imported from the hub, where the overall gate was marked pass."
               if gate == "pass" else "Imported from the hub, where the overall gate was marked fail.")
        for c in conn.execute("SELECT key FROM gate_checks WHERE mode = 'judged'").fetchall():
            conn.execute("""INSERT INTO gate_results (topic_id, check_key, result, justification, set_by, set_at)
                            VALUES (?, ?, ?, ?, 'import', ?)""", (topic_id, c["key"], result, why, ts))
            log_change(conn, IMPORT_ACTOR, "gate_result", f"{code}:{c['key']}", "create", None,
                       {"result": result, "justification": why})
    known = {r["key"] for r in conn.execute("SELECT key FROM criteria")}
    for key, value in (t.get("scores") or {}).items():
        if value in (None, "", "–"):
            continue
        if key not in known:
            raise RuleViolation(f"Topic {code} has a score for unknown criterion {key!r}.")
        why = "Imported from Thesis Hub; no justification was recorded."
        conn.execute(
            """INSERT INTO scores (topic_id, criterion_key, value, justification, scored_by, status, created_at,
                                   reviewed_at)
               VALUES (?, ?, ?, ?, 'me', 'reviewed', ?, ?)""",
            (topic_id, key, float(value), why, ts, ts))
        log_change(conn, IMPORT_ACTOR, "score", f"{code}:{key}", "create", None,
                   {"value": float(value), "status": "reviewed", "justification": why})
