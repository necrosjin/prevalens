"""Setting up a new student's database: profile, field pack (map and lenses), scoring rules and plan.

The first student's database came from the old Thesis Hub (dataio/hub_import.py). Everyone else starts
here, from the setup screen: they say who they are, where they study and which field they work in, and
the app builds the rest from the field pack and the profile.
"""
from __future__ import annotations

import sqlite3

from ..db.connection import write_tx
from ..research import packs
from .audit import log_change
from .common import Actor, RuleViolation, dumps, now_iso
from .profile import clean_profile, get_profile, money

SETUP_ACTOR = Actor("system", "system", tool="setup")

PHASES = [
    ("Explore your field", "Read recent reviews in your field; set up your profile; skim the topic map and lenses.",
     "A feel for where the open questions are"),
    ("Check the map and lenses", "Check map cells and lens items one by one: importance, research volume, samples or "
     "data, cost. Mark each verified, promising or dropped with a reason.", "A short list of promising cells and items"),
    ("Build and frame topics", "Turn promising cells and items into topics; frame each research question and check "
     "the design fits.", "Framed topics with a design and sample size"),
    ("Check feasibility and cost", "Cost each topic, check samples, tests, ethics and time; record opportunities and "
     "funding.", "Topics that pass the feasibility gate"),
    ("Score, rank and pick three", "Score every criterion with evidence, review the scores, run the ranking.",
     "The final three: safe, balanced and ambitious"),
    ("Agree with your supervisor", "Take the final-three report to your supervisor; choose one and write the synopsis.",
     "An approved topic and synopsis"),
]

WEIGHTS = {"novelty": 20, "publishability": 15, "supervisor_fit": 15, "phd_fit": 10, "edge": 15, "interest": 15,
           "impact": 10}


def impact_criterion() -> dict:
    from .seed import IMPACT
    return {**IMPACT, "rubric": dict(IMPACT["rubric"])}


def criteria_for(p: dict) -> list[dict]:
    """The seven criteria, worded for this student's country, supervisor and skills."""
    country = p.get("country_name") or "your country"
    region = p.get("world_region") or "your region"
    sup = p.get("supervisor")
    skills = p.get("skills")
    return [
        {"key": "novelty", "label": "Novelty", "kind": "hybrid", "scored_by": "anyone", "floor": None,
         "description": "How far the topic goes beyond what is already published, judged with the OpenAlex novelty signal.",
         "rubric": {
             "0": f"Already done in {country} with the same question and design.",
             "1": f"Well studied globally and in {country}; only a new district, year or species.",
             "3": f"Studied globally but little or not at all in {country} or {region}, or a new method on a known question.",
             "5": "Fills a gap named by recent papers or reviews; no published or preprint work found after a logged "
                  "disconfirmation search."}},
        {"key": "publishability", "label": "Publishability (indexed journal)", "kind": "judged", "scored_by": "anyone",
         "floor": 2, "description": "Realistic chance of acceptance in an indexed (Scopus / Web of Science) journal.",
         "rubric": {
             "0": "Unlikely to be accepted by any indexed journal.",
             "1": "Realistic only in local or non-indexed journals.",
             "3": "A mid-tier indexed journal in your field is realistic.",
             "5": "Strong fit for a well-regarded indexed journal; design and sample size meet the reporting standard "
                  "for the design (for example STROBE, ARRIVE or MIQE)."}},
        {"key": "supervisor_fit", "label": f"Supervisor fit ({sup})" if sup else "Supervisor fit", "kind": "judged",
         "scored_by": "anyone", "floor": None,
         "description": f"How well the topic fits {sup or 'your supervisor'}'s work, projects, data and lab.",
         "rubric": {
             "0": "Outside their field, with no link to their work.",
             "1": "Same broad field only.",
             "3": "Related to areas or methods they have published on.",
             "5": "Directly extends their current projects, data, samples or lab work."}},
        {"key": "phd_fit", "label": "Further study and career fit", "kind": "judged", "scored_by": "anyone",
         "floor": None,
         "description": "How well the topic leads where you want to go next" + (f" ({p['goal']})" if p.get("goal") else "")
                        + ": a PhD, a job in industry, a lab or a public service.",
         "rubric": {
             "0": "No link to where you want to go next.",
             "1": "Only a loose link.",
             "3": "Matches the themes of several groups or employers you would like to join.",
             "5": "Closely matches named groups' or employers' current work; a strong writing sample for applications."}},
        {"key": "edge", "label": f"Uses your skills ({skills})" if skills else "Uses your skills", "kind": "judged",
         "scored_by": "anyone", "floor": None,
         "description": "How central your particular skills" + (f" ({skills})" if skills else "")
                        + " are to the contribution.",
         "rubric": {
             "0": "Uses none of your particular skills.",
             "1": "Uses them only in a small, routine way.",
             "3": "Your skills are part of the core methods.",
             "5": "Your skills are central to the contribution and unusual in this field locally."}},
        {"key": "interest", "label": "Your interest", "kind": "judged", "scored_by": "me", "floor": 2,
         "description": "Your own interest. Only you score this.",
         "rubric": {"0": "You would not want to do it.", "1": "Little interest.", "3": "Interested.",
                    "5": "Excited; you would keep working on it after the thesis."}},
        impact_criterion(),
    ]


def gates_for(p: dict) -> list[dict]:
    country = p.get("country_name") or "your country"
    uni = p.get("university") or "your university"
    degree = p.get("degree") or "degree"
    return [
        {"key": "budget", "mode": "computed", "label": "Total cost fits the budget",
         "description": "Computed from the cost estimate: the high estimate must be within the budget."},
        {"key": "samples", "mode": "judged", "label": f"Samples or data can actually be obtained in {country}",
         "description": None},
        {"key": "tests", "mode": "judged",
         "label": f"Tests and analyses can be run at {uni} or an affordable nearby lab or service", "description": None},
        {"key": "ethics", "mode": "judged", "label": "Ethics or biosafety approval is realistic within the timeline",
         "description": None},
        {"key": "timeline", "mode": "judged", "label": f"One student can finish it in the {degree} period",
         "description": None},
    ]


def bands_for(budget: float | None) -> list[dict]:
    if not budget:
        return [{"band": "Any cost", "min_pkr": 0, "max_pkr": None}]
    return [{"band": "Low", "min_pkr": 0, "max_pkr": budget},
            {"band": "Medium", "min_pkr": budget, "max_pkr": budget * 3},
            {"band": "High", "min_pkr": budget * 3, "max_pkr": None}]


def is_set_up(conn: sqlite3.Connection) -> bool:
    return conn.execute("SELECT count(*) FROM settings").fetchone()[0] > 0


def set_up(conn: sqlite3.Connection, actor: Actor, *, profile: dict, budget: float | None = None,
           openalex_email: str | None = None) -> dict:
    """Builds a new database for a student. Refuses a database that is already set up."""
    if actor.is_claude:
        raise RuleViolation("Only the student sets up the app.")
    if is_set_up(conn):
        raise RuleViolation("This database is already set up.")
    p = clean_profile({**profile, "onboarded": True})
    for k, what in (("student", "your name"), ("country", "your country"), ("field_pack", "your field")):
        if not p.get(k):
            raise RuleViolation(f"Setup needs {what}.")
    if budget is not None and budget < 0:
        raise RuleViolation("The budget cannot be negative.")
    pack = packs.load(p["field_pack"])
    problems = packs.validate(pack)
    if problems:
        raise RuleViolation(f"The {pack['label']} field pack has problems: {problems[0]}")
    from . import seed
    from .lenses import seed_lenses
    ts = now_iso()
    with write_tx(conn):
        def setting(key, value):
            conn.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)", (key, dumps(value), ts))
        setting("profile", p)
        full = get_profile(conn)
        for key, value in seed.DEFAULT_SETTINGS.items():
            setting(key, value)
        conn.execute("UPDATE settings SET value = ? WHERE key = 'budget'",
                     (dumps({"applies": True, "amount_pkr": budget, "provisional": True,
                             "note": "Set at setup; replace it when your department confirms the real budget."}),))
        conn.execute("UPDATE settings SET value = ? WHERE key = 'cost_bands'", (dumps(bands_for(budget)),))
        conn.execute("UPDATE settings SET value = ? WHERE key = 'openalex'",
                     (dumps({"enabled": True, "email": (openalex_email or "").strip() or None}),))
        setting("meta", {"title": f"{p['degree']} thesis topic".strip(), "student": p["student"],
                         "programme": p["programme"], "supervisor": p["supervisor"], "timeline_note": None})
        setting("plan", {"current_phase": PHASES[0][0], "next_step": "Check the first cells of the topic map."})

        for i, (name, work, output) in enumerate(PHASES):
            conn.execute("INSERT INTO phases (name, period, status, work, output, sort_order) VALUES (?, ?, ?, ?, ?, ?)",
                         (name, None, "current" if i == 0 else "todo", work, output, i))

        m = pack["map"]
        for i, col in enumerate(m["columns"]):
            conn.execute("INSERT INTO tiers (key, label, definition, cost_note, sort_order) VALUES (?, ?, ?, ?, ?)",
                         (col["key"], col["label"], col["definition"], col.get("cost_note"), i))
        for i, row in enumerate(m["rows"]):
            cur = conn.execute("INSERT INTO body_systems (code, name, cross_cutting, sort_order) VALUES (?, ?, 0, ?)",
                               (row["code"], row["name"], i))
            for col in m["columns"]:
                conn.execute("""INSERT INTO framework_cells (code, tier_key, system_id, examples, status, created_at,
                                                             updated_at) VALUES (?, ?, ?, ?, 'to_verify', ?, ?)""",
                             (f"{row['code']}-{col['code']}", col["key"], cur.lastrowid,
                              m["cells"][f"{row['code']}-{col['code']}"], ts, ts))

        crit = criteria_for(full)
        for i, c in enumerate(crit):
            conn.execute("""INSERT INTO criteria (key, label, description, kind, scored_by, floor, rubric, sort_order, active)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                         (c["key"], c["label"], c["description"], c["kind"], c["scored_by"], c["floor"],
                          dumps(c["rubric"]), i))
        ws = conn.execute("""INSERT INTO weight_sets (name, status, is_active, note, created_at, created_by)
                             VALUES ('Starting weights', 'proposed', 1, ?, ?, 'setup')""",
                          ("The app's suggested weights. Change and approve them in Settings.", ts)).lastrowid
        conn.executemany("INSERT INTO criterion_weights (weight_set_id, criterion_key, weight) VALUES (?, ?, ?)",
                         [(ws, k, w) for k, w in WEIGHTS.items()])
        for i, g in enumerate(gates_for(full)):
            conn.execute("INSERT INTO gate_checks (key, label, description, mode, sort_order, active) VALUES (?, ?, ?, ?, ?, 1)",
                         (g["key"], g["label"], g["description"], g["mode"], i))
        log_change(conn, actor, "setup", p["field_pack"], "create", None,
                   {"profile": p, "field_pack": pack["label"], "map": m["title"],
                    "cells": len(m["rows"]) * len(m["columns"]), "criteria": [c["key"] for c in crit],
                    "budget": money(full, budget) if budget else None})
        items = seed_lenses(conn, p["field_pack"])
    return {"profile": get_profile(conn), "field_pack": pack["label"], "cells": len(m["rows"]) * len(m["columns"]),
            "lens_items": items}


# ------------------------------------------------------------------ changing the field
_MAP_REFS = (("topics", "cell_id"), ("evidence_links", "cell_id"), ("searches", "cell_id"), ("gap_metrics", "cell_id"))
_LENS_REFS = (("topic_lens_items", "item_id"), ("lens_item_papers", "item_id"), ("source_links", "item_id"))


def field_change_blockers(conn: sqlite3.Connection) -> list[str]:
    """Why the field cannot be changed now; empty when it can. The field fixes the topic map and the lens
    items, so it can change only while none of them has been worked on and no topic exists."""
    out = []
    n = conn.execute("SELECT count(*) FROM topics").fetchone()[0]
    if n:
        out.append(f"{n} topic(s) exist (archived ones count too)")
    for table, col in _MAP_REFS[1:] + _LENS_REFS[1:]:
        k = conn.execute(f"SELECT count(*) FROM {table} WHERE {col} IS NOT NULL").fetchone()[0]
        if k:
            out.append(f"{k} {table.replace('_', ' ')} point at map cells or lens items")
    k = conn.execute("""SELECT count(*) FROM framework_cells WHERE status != 'to_verify' OR coalesce(burden_note, '') != ''
                        OR coalesce(research_volume_note, '') != '' OR coalesce(sample_sources_note, '') != ''
                        OR coalesce(test_cost_note, '') != '' OR coalesce(summary, '') != ''""").fetchone()[0]
    if k:
        out.append(f"{k} map cell(s) have been checked or have notes")
    k = conn.execute("""SELECT count(*) FROM lens_items WHERE status != 'to_verify' OR origin != 'starter'
                        OR coalesce(evidence_note, '') != ''""").fetchone()[0]
    if k:
        out.append(f"{k} lens item(s) have been checked or added by hand")
    return out


def change_field(conn: sqlite3.Connection, actor: Actor, pack_key: str) -> dict:
    """Swap the topic map and lenses for another field's, while nothing has been built on them yet.
    Papers, searches, settings, criteria and the rest are kept. The old map and lens items are recorded in
    History before they are replaced."""
    if actor.is_claude:
        raise RuleViolation("Only the student changes the field.")
    if pack_key not in packs.PACK_KEYS:
        raise RuleViolation(f"Unknown field {pack_key!r}. Fields: {', '.join(packs.PACK_KEYS)}.")
    p = get_profile(conn)
    if p.get("field_pack") == pack_key:
        raise RuleViolation("That is already your field.")
    blockers = field_change_blockers(conn)
    if blockers:
        raise RuleViolation("The field can change only before any work is built on the map or lenses: "
                            + "; ".join(blockers) + ". Start a new database instead (see the README).")
    pack = packs.load(pack_key)
    problems = packs.validate(pack)
    if problems:
        raise RuleViolation(f"The {pack['label']} field pack has problems: {problems[0]}")
    from .lenses import seed_lenses
    ts = now_iso()
    with write_tx(conn):
        before = {
            "field_pack": p.get("field_pack"),
            "map": {"columns": [r["key"] for r in conn.execute("SELECT key FROM tiers ORDER BY sort_order")],
                    "rows": [r["code"] for r in conn.execute("SELECT code FROM body_systems ORDER BY sort_order")],
                    "cells": {r["code"]: r["examples"] for r in conn.execute("SELECT code, examples FROM framework_cells")}},
            "lens_items": {r["code"]: r["name"] for r in conn.execute("SELECT code, name FROM lens_items")},
        }
        for table in ("lens_items", "lenses", "framework_cells", "body_systems", "tiers"):
            conn.execute(f"DELETE FROM {table}")
        m = pack["map"]
        for i, col in enumerate(m["columns"]):
            conn.execute("INSERT INTO tiers (key, label, definition, cost_note, sort_order) VALUES (?, ?, ?, ?, ?)",
                         (col["key"], col["label"], col["definition"], col.get("cost_note"), i))
        for i, row in enumerate(m["rows"]):
            cur = conn.execute("INSERT INTO body_systems (code, name, cross_cutting, sort_order) VALUES (?, ?, 0, ?)",
                               (row["code"], row["name"], i))
            for col in m["columns"]:
                code = f"{row['code']}-{col['code']}"
                conn.execute("""INSERT INTO framework_cells (code, tier_key, system_id, examples, status, created_at,
                                                             updated_at) VALUES (?, ?, ?, ?, 'to_verify', ?, ?)""",
                             (code, col["key"], cur.lastrowid, m["cells"][code], ts, ts))
        new_profile = {**{k: p[k] for k in p if k in ("student", "degree", "programme", "university", "department",
                                                      "supervisor", "country", "currency", "region_label", "regions",
                                                      "skills", "goal", "onboarded")}, "field_pack": pack_key}
        conn.execute("UPDATE settings SET value = ?, updated_at = ? WHERE key = 'profile'",
                     (dumps(clean_profile(new_profile)), ts))
        items = seed_lenses(conn, pack_key)
        log_change(conn, actor, "setup", pack_key, "update", before,
                   {"field_pack": pack_key, "field": pack["label"], "map": m["title"],
                    "cells": len(m["rows"]) * len(m["columns"]), "lens_items": items})
    return {"profile": get_profile(conn), "field_pack": pack["label"], "cells": len(m["rows"]) * len(m["columns"]),
            "lens_items": items}
