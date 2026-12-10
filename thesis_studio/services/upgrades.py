"""One-off upgrades of existing databases that need the service layer (and the change log), run when a
database is opened. Each is safe to run again: it does nothing once done."""
from __future__ import annotations

import sqlite3

from ..db.connection import write_tx
from .audit import log_change
from .common import Actor, dumps, next_code, normalize_text, now_iso

UPGRADE = Actor("system", "system", tool="upgrade")


def replace_vet_appeal(conn: sqlite3.Connection) -> bool:
    """Second round: 'Impact' replaces 'Vet-department appeal' with the same weight in every weight set.
    Vet-department appeal stays in the database, switched off, so any score given on it is still on record."""
    have = {r["key"]: r for r in conn.execute("SELECT key, sort_order, active FROM criteria")}
    if "vet_appeal" not in have or "impact" in have:
        return False
    from .seed import IMPACT
    with write_tx(conn):
        conn.execute("""INSERT INTO criteria (key, label, description, kind, scored_by, floor, rubric, sort_order, active)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                     (IMPACT["key"], IMPACT["label"], IMPACT["description"], IMPACT["kind"], IMPACT["scored_by"],
                      IMPACT["floor"], dumps(IMPACT["rubric"]), have["vet_appeal"]["sort_order"]))
        moved = [dict(r) for r in conn.execute(
            "SELECT weight_set_id, weight FROM criterion_weights WHERE criterion_key = 'vet_appeal'")]
        conn.execute("UPDATE criterion_weights SET criterion_key = 'impact' WHERE criterion_key = 'vet_appeal'")
        conn.execute("UPDATE criteria SET active = 0 WHERE key = 'vet_appeal'")
        scored = conn.execute("SELECT count(*) FROM scores WHERE criterion_key = 'vet_appeal'").fetchone()[0]
        log_change(conn, UPGRADE.with_(reason="Impact replaces vet-department appeal so the app suits every biology "
                                              "field (agreed in the second round)"),
                   "criterion", "impact", "create", None,
                   {"replaces": "vet_appeal", "weights_moved": moved, "vet_appeal_scores_kept": scored})
    return True


def add_human_health_lens_items(conn: sqlite3.Connection) -> int:
    """2026-12-04: the epidemiology field's human public health starter items (packs/health_human.py) are
    added to databases set up before them, after the items already there, as "to verify". An item whose
    name is already in its lens (archived ones included) is skipped, so nothing is duplicated and nothing
    existing changes. Returns how many were added."""
    row = conn.execute("SELECT value FROM settings WHERE key = 'profile'").fetchone()
    from .common import loads
    if row is None or (loads(row["value"], {}) or {}).get("field_pack") != "health":
        return 0
    if not conn.execute("SELECT count(*) FROM lenses").fetchone()[0]:
        return 0
    from ..research.packs import LENS_PREFIX
    from ..research.packs.health_human import HUMAN
    have = {(r["lens_key"], normalize_text(r["name"])) for r in conn.execute("SELECT lens_key, name FROM lens_items")}
    todo = [(lens, it) for lens, items in HUMAN.items() for it in items if (lens, normalize_text(it["name"])) not in have]
    if not todo:
        return 0
    ts = now_iso()
    added = {}
    with write_tx(conn):
        for lens, it in todo:
            code = next_code(conn, "lens_items", LENS_PREFIX[lens], 2)
            conn.execute(
                """INSERT INTO lens_items (code, lens_key, name, description, why_it_matters, examples, framing_hint,
                                           origin, created_at, created_by, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'starter', ?, 'system', ?)""",
                (code, lens, it["name"], it["description"], it["why_it_matters"], it["examples"],
                 dumps(it["framing_hint"]), ts, ts))
            added[code] = it["name"]
        log_change(conn, UPGRADE.with_(reason="Human public health starter items for the epidemiology field "
                                              "(research moved to human public health)"),
                   "lenses", "human health items", "create", None, {"items": added, "status": "to_verify"})
    return len(added)


def run_all(conn: sqlite3.Connection) -> list[str]:
    done = []
    if replace_vet_appeal(conn):
        done.append("impact replaces vet_appeal")
    n = add_human_health_lens_items(conn)
    if n:
        done.append(f"{n} human health lens items added")
    return done
