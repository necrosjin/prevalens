"""Topic lenses and their items, sources that are not papers, and topic ideas built from lens items.

Lens items are checked like map cells: to verify -> verified -> promising (or dropped), and a
status change needs a reason. A topic needs at least one promising anchor: its cell or a lens item.
"""
from __future__ import annotations

import sqlite3

from ..db.connection import write_tx
from ..research import lenses as L
from ..research import packs
from .audit import diff, log_change
from .common import Actor, NotFound, RuleViolation, clean, dumps, loads, next_code, now_iso, row_to_dict
from .profile import refuse_plain

STATUSES = ("to_verify", "verified", "promising", "dropped")
ITEM_TEXT = ("name", "description", "why_it_matters", "examples", "evidence_note")
ROLES = ("supports_need", "names_gap", "prior_work", "method", "against", "context")
SOURCE_KINDS = ("policy", "priority_list", "dataset", "report", "supervisor", "expert", "news", "other")
SOURCE_ROLES = ("supports_need", "names_gap", "priority", "data_access", "method", "context")
SYSTEM = Actor("system", "system", tool="starter lens items")


def _status(s: str) -> str:
    v = (s or "").strip().lower().replace(" ", "_").replace("-", "_")
    if v not in STATUSES:
        raise RuleViolation(f"Status must be one of: to verify, verified, promising, dropped (got {s!r}).")
    return v


# ------------------------------------------------------------------ starter content
def seed_lenses(conn: sqlite3.Connection, pack_key: str | None = None) -> int:
    """Adds the lenses and their starter items once, to a database that has none, worded for the field
    pack in the profile (or ``pack_key``). A brand-new database with no profile yet gets nothing until it
    is set up. Returns items added."""
    if conn.execute("SELECT count(*) FROM lenses").fetchone()[0]:
        return 0
    if pack_key is None:
        from .profile import get_profile
        pack_key = get_profile(conn).get("field_pack")
    if not pack_key or not packs.load(pack_key).get("lenses"):
        return 0
    L.validate(pack_key)
    lenses, starter = L.lenses_for(pack_key), L.starter_for(pack_key)
    ts = now_iso()
    added = 0
    with write_tx(conn):
        for order, lens in enumerate(lenses):
            conn.execute("INSERT INTO lenses (key, label, prefix, question, description, sort_order) VALUES (?, ?, ?, ?, ?, ?)",
                         (lens["key"], lens["label"], lens["prefix"], lens["question"], lens["description"], order))
            for n, it in enumerate(starter[lens["key"]], start=1):
                code = f"{lens['prefix']}-{n:02d}"
                conn.execute(
                    """INSERT INTO lens_items (code, lens_key, name, description, why_it_matters, examples, framing_hint,
                                               origin, created_at, created_by, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, 'starter', ?, 'system', ?)""",
                    (code, lens["key"], it["name"], it["description"], it["why_it_matters"], it["examples"],
                     dumps(it["framing_hint"]), ts, ts))
                added += 1
        log_change(conn, SYSTEM, "lenses", "starter", "create", None,
                   {"lenses": [x["key"] for x in lenses], "field_pack": pack_key, "items": added,
                    "status": "to_verify"})
    return added


# ------------------------------------------------------------------ reading
def get_item_row(conn: sqlite3.Connection, code: str) -> dict:
    row = conn.execute("SELECT * FROM lens_items WHERE code = ?", ((code or "").strip().upper(),)).fetchone()
    if row is None:
        raise NotFound(f"No lens item {code!r}. Codes look like CR-03 (lens prefix and number); call get_lenses to list them.")
    return dict(row)


def _item_out(r: dict) -> dict:
    d = dict(r)
    d["framing_hint"] = loads(d["framing_hint"], {})
    return d


def list_lenses(conn: sqlite3.Connection, include_archived: bool = False) -> dict:
    topics = {r["item_id"]: r["n"] for r in conn.execute(
        """SELECT tl.item_id, count(*) AS n FROM topic_lens_items tl JOIN topics t ON t.id = tl.topic_id
           WHERE t.archived = 0 GROUP BY tl.item_id""")}
    papers = {r["item_id"]: r["n"] for r in conn.execute(
        "SELECT item_id, count(DISTINCT paper_id) AS n FROM lens_item_papers GROUP BY item_id")}
    sources = {r["item_id"]: r["n"] for r in conn.execute(
        "SELECT item_id, count(*) AS n FROM source_links WHERE item_id IS NOT NULL GROUP BY item_id")}
    out = []
    totals = {s: 0 for s in STATUSES}
    for lens in conn.execute("SELECT * FROM lenses ORDER BY sort_order"):
        items = []
        for r in conn.execute("SELECT * FROM lens_items WHERE lens_key = ? AND (archived = 0 OR ?) ORDER BY code",
                              (lens["key"], 1 if include_archived else 0)):
            d = _item_out(dict(r))
            d.update(topic_count=topics.get(d["id"], 0), paper_count=papers.get(d["id"], 0),
                     source_count=sources.get(d["id"], 0))
            items.append(d)
            if not d["archived"]:
                totals[d["status"]] += 1
        out.append({**dict(lens), "items": items,
                    "status_counts": {s: sum(1 for i in items if i["status"] == s and not i["archived"]) for s in STATUSES}})
    return {"lenses": out, "status_counts": totals}


def get_lens_item(conn: sqlite3.Connection, code: str) -> dict:
    it = _item_out(get_item_row(conn, code))
    lens = dict(conn.execute("SELECT * FROM lenses WHERE key = ?", (it["lens_key"],)).fetchone())
    it["lens"] = {k: lens[k] for k in ("key", "label", "question")}
    it["papers"] = [dict(r) for r in conn.execute(
        """SELECT p.code, p.title, p.year, p.evidence_type, lp.role, lp.note FROM lens_item_papers lp
           JOIN papers p ON p.id = lp.paper_id WHERE lp.item_id = ? ORDER BY p.year DESC, p.code""", (it["id"],))]
    it["sources"] = [dict(r) for r in conn.execute(
        """SELECT s.code, s.kind, s.title, s.issuer, s.year, s.url, s.verified, sl.role, sl.note FROM source_links sl
           JOIN sources s ON s.id = sl.source_id WHERE sl.item_id = ? ORDER BY s.code""", (it["id"],))]
    it["topics"] = [dict(r) for r in conn.execute(
        """SELECT t.code, t.title, t.status FROM topic_lens_items tl JOIN topics t ON t.id = tl.topic_id
           WHERE tl.item_id = ? AND t.archived = 0 ORDER BY t.code""", (it["id"],))]
    return it


# ------------------------------------------------------------------ writing items
def add_lens_item(conn: sqlite3.Connection, actor: Actor, lens: str, name: str, *, description: str | None = None,
                  why_it_matters: str | None = None, examples: str | None = None,
                  framing_hint: dict | None = None) -> str:
    name = clean(name)
    if not name or len(name) < 3:
        raise RuleViolation("A lens item needs a name of at least 3 characters.")
    hint = _check_hint(framing_hint or {})
    with write_tx(conn):
        row = conn.execute("SELECT * FROM lenses WHERE key = ?", ((lens or "").strip().lower(),)).fetchone()
        if row is None:
            keys = [r["key"] for r in conn.execute("SELECT key FROM lenses ORDER BY sort_order")]
            raise NotFound(f"No lens {lens!r}. Lenses: {', '.join(keys)}.")
        dup = conn.execute("SELECT code FROM lens_items WHERE lens_key = ? AND lower(name) = lower(?)",
                           (row["key"], name)).fetchone()
        if dup:
            raise RuleViolation(f"{dup['code']} already has this name.")
        code = next_code(conn, "lens_items", row["prefix"], 2)
        ts = now_iso()
        values = {"code": code, "lens_key": row["key"], "name": name, "description": clean(description),
                  "why_it_matters": clean(why_it_matters), "examples": clean(examples), "framing_hint": dumps(hint),
                  "origin": "added", "created_at": ts, "created_by": actor.who, "updated_at": ts}
        conn.execute(f"INSERT INTO lens_items ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
                     list(values.values()))
        log_change(conn, actor, "lens_item", code, "create", None,
                   {k: v for k, v in values.items() if v not in (None, "", "{}") and k not in ("created_at", "updated_at")})
        return code


def _check_hint(h: dict) -> dict:
    from ..research.design import DESIGNS, MEASURES, QUESTION_TYPES, UNITS
    allowed = {"question_type": QUESTION_TYPES, "design": DESIGNS, "measure": MEASURES, "unit": UNITS}
    roles = ("exposure", "population", "setting", "data", "method", "economic", "context")
    out = {}
    for k, v in (h or {}).items():
        if v in (None, ""):
            continue
        if k == "role":
            if v not in roles:
                raise RuleViolation(f"Hint role must be one of: {', '.join(roles)}.")
        elif k not in allowed or v not in allowed[k]:
            raise RuleViolation(f"Hint {k}={v!r} is not known; use keys from the research guide.")
        out[k] = v
    return out


def update_lens_item(conn: sqlite3.Connection, actor: Actor, code: str, **fields) -> dict:
    """Change an item's text, hint, status (needs a reason) or archive it (the student only)."""
    allowed = set(ITEM_TEXT) | {"status", "framing_hint", "archived"}
    unknown = set(fields) - allowed
    if unknown:
        raise RuleViolation(f"Cannot set {', '.join(sorted(unknown))} on a lens item. Allowed: {', '.join(sorted(allowed))}.")
    with write_tx(conn):
        it = get_item_row(conn, code)
        changes = {}
        for k, v in fields.items():
            if k == "status":
                if v is not None:
                    changes[k] = _status(v)
            elif k == "framing_hint":
                if v is not None:
                    changes[k] = dumps(_check_hint(v))
            elif k == "archived":
                if v is not None:
                    if actor.is_claude:
                        raise RuleViolation("Claude cannot archive lens items; drop it with a reason instead.")
                    changes[k] = 1 if v else 0
            elif v is not None:
                changes[k] = clean(v)
        if "name" in changes and (not changes["name"] or len(changes["name"]) < 3):
            raise RuleViolation("A lens item needs a name of at least 3 characters.")
        if "status" in changes and changes["status"] != it["status"] and not clean(actor.reason):
            raise RuleViolation("Changing a lens item's status needs a reason (what the evidence showed).")
        before, after = diff(it, {**it, **changes})
        if after:
            sets = ", ".join(f"{k} = ?" for k in after)
            conn.execute(f"UPDATE lens_items SET {sets}, updated_at = ? WHERE id = ?", [*after.values(), now_iso(), it["id"]])
            log_change(conn, actor, "lens_item", it["code"], "update", before, after)
        return get_lens_item(conn, code)


def link_item_papers(conn: sqlite3.Connection, actor: Actor, code: str, paper_codes: list[str], role: str,
                     note: str | None = None) -> dict:
    if role not in ROLES:
        raise RuleViolation(f"Role must be one of: {', '.join(ROLES)}.")
    if not paper_codes:
        raise RuleViolation("Give at least one paper code.")
    from .papers import get_paper_row
    with write_tx(conn):
        it = get_item_row(conn, code)
        added = []
        for pc in paper_codes:
            p = get_paper_row(conn, pc)
            cur = conn.execute("""INSERT OR IGNORE INTO lens_item_papers (item_id, paper_id, role, note, created_at, created_by)
                                  VALUES (?, ?, ?, ?, ?, ?)""", (it["id"], p["id"], role, clean(note), now_iso(), actor.who))
            if cur.rowcount:
                added.append(p["code"])
        if added:
            log_change(conn, actor, "lens_evidence", f"{','.join(added)}->{it['code']}", "link", None,
                       {"papers": added, "role": role, "note": clean(note)})
    return get_lens_item(conn, code)


def unlink_item_paper(conn: sqlite3.Connection, actor: Actor, code: str, paper_code: str, role: str) -> dict:
    from .papers import get_paper_row
    with write_tx(conn):
        it = get_item_row(conn, code)
        p = get_paper_row(conn, paper_code)
        n = conn.execute("DELETE FROM lens_item_papers WHERE item_id = ? AND paper_id = ? AND role = ?",
                         (it["id"], p["id"], role)).rowcount
        if n:
            log_change(conn, actor, "lens_evidence", f"{p['code']}->{it['code']}", "unlink", {"role": role}, None)
    return get_lens_item(conn, code)


# ------------------------------------------------------------------ sources that are not papers
def add_source(conn: sqlite3.Connection, actor: Actor, kind: str, title: str, *, issuer: str | None = None,
               year: int | None = None, url: str | None = None, access: str | None = None,
               note: str | None = None) -> str:
    if kind not in SOURCE_KINDS:
        raise RuleViolation(f"Kind must be one of: {', '.join(SOURCE_KINDS)}.")
    title = clean(title)
    if not title or len(title) < 4:
        raise RuleViolation("A source needs a title.")
    if year is not None and not 1900 <= int(year) <= 2100:
        raise RuleViolation("Year must be between 1900 and 2100.")
    url = clean(url)
    if url and not url.lower().startswith(("http://", "https://")):
        raise RuleViolation("A link must start with http:// or https://.")
    with write_tx(conn):
        code = next_code(conn, "sources", "SRC", 3)
        ts = now_iso()
        values = {"code": code, "kind": kind, "title": title, "issuer": clean(issuer), "year": year, "url": url,
                  "access": clean(access), "note": clean(note), "verified": 0, "created_at": ts,
                  "created_by": actor.who, "updated_at": ts}
        conn.execute(f"INSERT INTO sources ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
                     list(values.values()))
        log_change(conn, actor.with_(source=actor.source or title), "source", code, "create", None,
                   {k: v for k, v in values.items() if v not in (None, "") and k not in ("created_at", "updated_at")})
        return code


def get_source_row(conn: sqlite3.Connection, code: str) -> dict:
    row = conn.execute("SELECT * FROM sources WHERE code = ?", ((code or "").strip().upper(),)).fetchone()
    if row is None:
        raise NotFound(f"No source {code!r}.")
    return dict(row)


def update_source(conn: sqlite3.Connection, actor: Actor, code: str, **fields) -> dict:
    allowed = {"kind", "title", "issuer", "year", "url", "access", "note", "verified"}
    unknown = set(fields) - allowed
    if unknown:
        raise RuleViolation(f"Cannot set {', '.join(sorted(unknown))} on a source.")
    with write_tx(conn):
        s = get_source_row(conn, code)
        changes = {k: (clean(v) if isinstance(v, str) else v) for k, v in fields.items() if v is not None}
        if "kind" in changes and changes["kind"] not in SOURCE_KINDS:
            raise RuleViolation(f"Kind must be one of: {', '.join(SOURCE_KINDS)}.")
        if "verified" in changes:
            if actor.is_claude and changes["verified"]:
                raise RuleViolation("Only the student marks a source as checked; Claude can add a note saying what it checked.")
            changes["verified"] = 1 if changes["verified"] else 0
        before, after = diff(s, {**s, **changes})
        if after:
            sets = ", ".join(f"{k} = ?" for k in after)
            conn.execute(f"UPDATE sources SET {sets}, updated_at = ? WHERE id = ?", [*after.values(), now_iso(), s["id"]])
            log_change(conn, actor, "source", s["code"], "update", before, after)
    return get_source(conn, code)


def get_source(conn: sqlite3.Connection, code: str) -> dict:
    s = get_source_row(conn, code)
    s["links"] = [dict(r) for r in conn.execute(
        """SELECT sl.role, sl.note, li.code AS item, li.name AS item_name, t.code AS topic, t.title AS topic_title
           FROM source_links sl LEFT JOIN lens_items li ON li.id = sl.item_id LEFT JOIN topics t ON t.id = sl.topic_id
           WHERE sl.source_id = ? ORDER BY sl.id""", (s["id"],))]
    return s


def list_sources(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) | {"link_count": r["n"]} for r in conn.execute(
        """SELECT s.*, (SELECT count(*) FROM source_links sl WHERE sl.source_id = s.id) AS n
           FROM sources s ORDER BY s.code""")]


def link_source(conn: sqlite3.Connection, actor: Actor, source: str, role: str, *, item: str | None = None,
                topic: str | None = None, note: str | None = None) -> dict:
    if role not in SOURCE_ROLES:
        raise RuleViolation(f"Role must be one of: {', '.join(SOURCE_ROLES)}.")
    if bool(item) == bool(topic):
        raise RuleViolation("Link a source to exactly one lens item or one topic.")
    from .topics import get_topic_row
    with write_tx(conn):
        s = get_source_row(conn, source)
        target = get_item_row(conn, item) if item else get_topic_row(conn, topic)
        col = "item_id" if item else "topic_id"
        cur = conn.execute(f"""INSERT OR IGNORE INTO source_links (source_id, {col}, role, note, created_at, created_by)
                               VALUES (?, ?, ?, ?, ?, ?)""", (s["id"], target["id"], role, clean(note), now_iso(), actor.who))
        if cur.rowcount:
            log_change(conn, actor, "source_link", f"{s['code']}->{target['code']}", "link", None,
                       {"role": role, "note": clean(note)})
    return get_source(conn, source)


# ------------------------------------------------------------------ topic anchors
def anchor_problem(conn: sqlite3.Connection, cell: dict | None, item_ids: list[int]) -> str | None:
    """Why the anchors do not allow a topic (no promising cell or lens item), or None if they do."""
    if cell is None and not item_ids:
        return "A topic needs a map cell or at least one lens item."
    if cell is not None and cell["status"] == "promising":
        return None
    items = [dict(r) for r in conn.execute(
        f"SELECT code, status FROM lens_items WHERE id IN ({','.join('?' * len(item_ids))})", item_ids)] if item_ids else []
    if any(i["status"] == "promising" for i in items):
        return None
    parts = ([f"cell {cell['code']} is '{cell['status'].replace('_', ' ')}'"] if cell else []) + \
            [f"{i['code']} is '{i['status'].replace('_', ' ')}'" for i in items]
    return ("Topics need at least one promising anchor (a map cell or a lens item); "
            + "; ".join(parts) + ".")


def resolve_items(conn: sqlite3.Connection, codes: list[str]) -> list[dict]:
    out, seen = [], set()
    if codes:
        refuse_plain(conn)
    for c in codes or []:
        it = get_item_row(conn, c)
        if it["archived"]:
            raise RuleViolation(f"{it['code']} is archived.")
        if it["id"] not in seen:
            seen.add(it["id"])
            out.append(it)
    return out


# ------------------------------------------------------------------ topic ideas
def _mid(s: str) -> str:
    """Lower-case the first letter for use inside a sentence, unless it starts an acronym (GIS, WHO)."""
    return s[0].lower() + s[1:] if len(s) > 1 and s[1].islower() else s


ORDER = ("method", "economic", "data", "setting", "exposure", "population", "context")


def build_idea(items: list[dict], *, outcome: str | None = None, place: str | None = None,
               cell: dict | None = None) -> dict:
    """A draft topic from lens items (dicts with code, name, status, why_it_matters, framing_hint)."""
    outcome, place = clean(outcome), clean(place)
    by_role: dict[str, list[dict]] = {}
    for it in items:
        hint = it["framing_hint"] if isinstance(it["framing_hint"], dict) else loads(it["framing_hint"], {})
        by_role.setdefault(hint.get("role", "context"), []).append({**it, "hint": hint})
    names = lambda role: [x["name"] for x in by_role.get(role, [])]
    fields: dict[str, str] = {}
    for key in ("question_type", "design", "measure", "unit"):
        for role in ORDER:
            hit = next((x["hint"][key] for x in by_role.get(role, []) if key in x["hint"]), None)
            if hit:
                fields[key] = hit
                break
    if names("exposure"):
        fields["exposure"] = "; ".join(names("exposure"))
        fields.setdefault("question_type", "risk_factors")
    if names("population"):
        fields["population"] = "; ".join(names("population"))
    if outcome:
        fields["outcome"] = outcome
    if place:
        fields["setting"] = place
    subject = names("setting") + names("exposure") + names("economic")
    head = " and ".join([subject[0]] + [_mid(s) for s in subject[1:]]) if subject else (outcome or (cell["examples"] if cell and cell.get("examples") else ""))
    title = head
    if subject and outcome:
        title += f": {_mid(outcome)}" if not title.endswith(outcome) else ""
    if names("population"):
        title += f" among {_mid(names('population')[0])}"
    if place:
        title += f" in {place}"
    method = names("method") + names("data")
    if method:
        title += f" ({_mid(method[0])})"
    title = title.strip() or "New topic"
    notes = []
    if not any(i["status"] == "promising" for i in items) and not (cell and cell["status"] == "promising"):
        notes.append("None of these is promising yet. Verify at least one (or use a promising map cell) before "
                     "the topic can be created.")
    if not outcome:
        notes.append("Add the outcome: the disease, infection or result you will measure.")
    if "question_type" not in fields:
        notes.append("No question type follows from these items; choose one in Question & design.")
    notes.append("This is a draft. Rewrite the title in your own words and finish the framing in Question & design.")
    return {"title": title[:200], "framing": fields, "anchors": [i["code"] for i in items],
            "why": [f"{i['code']} {i['name']}: {i['why_it_matters']}" for i in items if i.get("why_it_matters")],
            "context": names("context"), "notes": notes}


def suggest_idea(conn: sqlite3.Connection, item_codes: list[str], *, outcome: str | None = None,
                 place: str | None = None, cell: str | None = None) -> dict:
    from .framework import get_cell
    items = resolve_items(conn, item_codes)
    if not items:
        raise RuleViolation("Choose at least one lens item.")
    c = get_cell(conn, cell) if cell else None
    idea = build_idea(items, outcome=outcome, place=place, cell=c)
    ids = [i["id"] for i in items]
    same = conn.execute(
        f"""SELECT t.code, t.title FROM topics t WHERE t.archived = 0 AND
            (SELECT count(*) FROM topic_lens_items tl WHERE tl.topic_id = t.id AND tl.item_id IN ({','.join('?' * len(ids))})) = ?""",
        [*ids, len(ids)]).fetchall()
    idea["existing_topics"] = [dict(r) for r in same]
    idea["can_create"] = anchor_problem(conn, c, ids) is None
    return idea


def create_topic_from_idea(conn: sqlite3.Connection, actor: Actor, item_codes: list[str], title: str, *,
                           outcome: str | None = None, place: str | None = None, cell: str | None = None,
                           pathogen: str | None = None) -> dict:
    """Creates the topic with its lens items and fills the framing fields the items imply."""
    from . import framing as framing_svc
    from .topics import add_topic
    with write_tx(conn):
        idea = suggest_idea(conn, item_codes, outcome=outcome, place=place, cell=cell)
        code = add_topic(conn, actor, {"title": title, "cell": cell or None, "lens_items": item_codes,
                                       "pathogen": clean(pathogen)})
        if idea["framing"]:
            framing_svc.set_framing(conn, actor, code, idea["framing"])
    return {"code": code, "idea": idea}
