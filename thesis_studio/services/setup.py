"""Setting up a new student's database: profile, field pack (map and lenses, if it has them), scoring rules and plan.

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
from .settings import get_setting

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

NEXT_STEP = "Check the first cells of the topic map."

# Where the student starts: a proposal they can change in Settings. WEIGHTS is for a master's and every other degree.
WEIGHTS = {"novelty": 20, "publishability": 15, "supervisor_fit": 15, "phd_fit": 10, "edge": 15, "interest": 15,
           "impact": 10}
WEIGHTS_BY_DEGREE = {
    "Bachelor's": {"novelty": 15, "publishability": 0, "supervisor_fit": 20, "phd_fit": 0, "edge": 20, "interest": 25,
                   "impact": 20},
    "PhD": {"novelty": 30, "publishability": 20, "supervisor_fit": 15, "phd_fit": 10, "edge": 10, "interest": 10,
            "impact": 5},
}


def impact_criterion() -> dict:
    from .seed import IMPACT
    return {**IMPACT, "rubric": dict(IMPACT["rubric"])}


def _in_pack_words(p: dict, kind: str, entries: list[dict]) -> list[dict]:
    """The entries with the field pack's own words over the shared ones; None in the pack leaves an entry out."""
    words = packs.load(p["field_pack"]).get(kind, {}) if p.get("field_pack") else {}
    names = {"country": p.get("country_name") or "your country", "supervisor": p.get("supervisor") or "your supervisor",
             "goal": f" ({p['goal']})" if p.get("goal") else ""}

    def fill(v):
        return v.format(**names) if isinstance(v, str) else {k: fill(x) for k, x in v.items()} if isinstance(v, dict) else v
    return [{**e, **fill(words.get(e["key"], {}))} for e in entries if words.get(e["key"], {}) is not None]


def criteria_for(p: dict) -> list[dict]:
    """The seven criteria, worded for this student's country, supervisor, skills and field."""
    country = p.get("country_name") or "your country"
    region = p.get("world_region") or "your region"
    sup = p.get("supervisor")
    skills = p.get("skills")
    return _in_pack_words(p, "criteria", [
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
        {"key": "edge", "label": "Uses your skills", "kind": "judged", "scored_by": "anyone", "floor": None,
         "description": "How central your particular skills are to the contribution."
                        + (f" What you can already use: {skills}" if skills else ""),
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
    ])


def gates_for(p: dict) -> list[dict]:
    country = p.get("country_name") or "your country"
    uni = p.get("university") or "your university"
    degree = p.get("degree") or "degree"
    return _in_pack_words(p, "gates", [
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
    ])


def bands_for(budget: float | None) -> list[dict]:
    if not budget:
        return [{"band": "Any cost", "min_pkr": 0, "max_pkr": None}]
    return [{"band": "Low", "min_pkr": 0, "max_pkr": budget},
            {"band": "Medium", "min_pkr": budget, "max_pkr": budget * 3},
            {"band": "High", "min_pkr": budget * 3, "max_pkr": None}]


def _insert_map(conn: sqlite3.Connection, m: dict | None, ts: str) -> int:
    """Writes a pack's topic map; returns how many cells it has (0 for a pack without a map)."""
    if m is None:
        return 0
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
    return len(m["rows"]) * len(m["columns"])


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
    for k, what in (("field_pack", "your subject"), ("degree", "your degree"), ("country", "your country")):
        if not p.get(k):
            raise RuleViolation(f"Setup needs {what}.")
    if budget is not None and budget < 0:
        raise RuleViolation("The budget cannot be negative.")
    pack = packs.load(p["field_pack"])
    if pack.get("plain") and not p["programme"]:
        raise RuleViolation("Setup needs the name of your subject.")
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
        phases = pack.get("phases", PHASES)
        setting("plan", {"current_phase": phases[0][0], "next_step": pack.get("next_step", NEXT_STEP)})

        for i, (name, work, output) in enumerate(phases):
            conn.execute("INSERT INTO phases (name, period, status, work, output, sort_order) VALUES (?, ?, ?, ?, ?, ?)",
                         (name, None, "current" if i == 0 else "todo", work, output, i))

        cells = _insert_map(conn, pack.get("map"), ts)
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
                         [(ws, k, w) for k, w in WEIGHTS_BY_DEGREE.get(p["degree"], WEIGHTS).items()])
        for i, g in enumerate(gates_for(full)):
            conn.execute("INSERT INTO gate_checks (key, label, description, mode, sort_order, active) VALUES (?, ?, ?, ?, ?, 1)",
                         (g["key"], g["label"], g["description"], g["mode"], i))
        log_change(conn, actor, "setup", p["field_pack"], "create", None,
                   {"profile": p, "field_pack": pack["label"], "map": (pack.get("map") or {}).get("title"),
                    "cells": cells, "criteria": [c["key"] for c in crit],
                    "budget": money(full, budget) if budget else None})
        items = seed_lenses(conn, p["field_pack"])
    return {"profile": get_profile(conn), "field_pack": pack["label"], "cells": cells, "lens_items": items}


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


def _reword_rules(conn: sqlite3.Connection, old: dict, new: dict) -> tuple[dict, dict]:
    """Gives the criteria, checks and plan the new field's words, wherever the two packs word them differently.
    old and new are the full profile with each field. Returns what was replaced and what replaced it."""
    before, after = {}, {}
    was = {c["key"]: c for c in criteria_for(old)}
    for c in criteria_for(new):
        if c != was[c["key"]]:
            row = conn.execute("SELECT label, description, rubric, floor FROM criteria WHERE key = ?", (c["key"],)).fetchone()
            values = (c["label"], c["description"], dumps(c["rubric"]), c["floor"])
            if row is not None and tuple(row) != values:
                before[c["key"]], after[c["key"]] = tuple(row), values
                conn.execute("UPDATE criteria SET label = ?, description = ?, rubric = ?, floor = ? WHERE key = ?",
                             (*values, c["key"]))
    if gates_for(old) != gates_for(new):
        before["checks"] = [r["label"] for r in conn.execute("SELECT label FROM gate_checks ORDER BY sort_order")]
        after["checks"] = [g["label"] for g in gates_for(new)]
        conn.execute("DELETE FROM gate_checks")             # safe: a field changes only while no topic exists
        conn.executemany("INSERT INTO gate_checks (key, label, description, mode, sort_order, active) VALUES (?, ?, ?, ?, ?, 1)",
                         [(g["key"], g["label"], g["description"], g["mode"], i) for i, g in enumerate(gates_for(new))])
    a, b = packs.load(old["field_pack"]) if old["field_pack"] else {}, packs.load(new["field_pack"])
    plan = get_setting(conn, "plan") or {}
    for x, y in zip(a.get("phases", PHASES), b.get("phases", PHASES)):
        if x != y and conn.execute("UPDATE phases SET name = ?, work = ?, output = ? WHERE name = ? AND work = ? AND output = ?",
                                   (*y, *x)).rowcount and plan.get("current_phase") == x[0]:
            plan["current_phase"] = y[0]
    if plan.get("next_step") == a.get("next_step", NEXT_STEP):
        plan["next_step"] = b.get("next_step", NEXT_STEP)
    conn.execute("UPDATE settings SET value = ? WHERE key = 'plan'", (dumps(plan),))
    return before, after


def change_field(conn: sqlite3.Connection, actor: Actor, pack_key: str) -> dict:
    """Swap the topic map and lenses for another field's, while nothing has been built on them yet.
    Papers, searches, settings and the rest are kept, and so are the criteria, checks and plan unless the new
    field words them differently. What is replaced is recorded in History first."""
    if actor.is_claude:
        raise RuleViolation("Only the student changes the field.")
    if pack_key not in packs.PACK_KEYS:
        raise RuleViolation(f"Unknown field {pack_key!r}. Fields: {', '.join(packs.PACK_KEYS)}.")
    p = get_profile(conn)
    if p.get("field_pack") == pack_key:
        raise RuleViolation("That is already your field.")
    blockers = field_change_blockers(conn)
    if blockers:
        raise RuleViolation("The field can change only before any work is built on it: "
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
        cells = _insert_map(conn, pack.get("map"), ts)
        reworded, now = _reword_rules(conn, p, {**p, "field_pack": pack_key})
        conn.execute("UPDATE settings SET value = ?, updated_at = ? WHERE key = 'profile'",
                     (dumps(clean_profile({"field_pack": pack_key}, old=p)), ts))
        items = seed_lenses(conn, pack_key)
        log_change(conn, actor, "setup", pack_key, "update", before | ({"rules": reworded} if reworded else {}),
                   {"field_pack": pack_key, "field": pack["label"], "map": (pack.get("map") or {}).get("title"),
                    "cells": cells, "lens_items": items} | ({"rules": now} if now else {}))
    return {"profile": get_profile(conn), "field_pack": pack["label"], "cells": cells, "lens_items": items}
