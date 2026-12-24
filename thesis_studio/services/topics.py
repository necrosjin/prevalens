"""Topics: create and edit, cost breakdown, and the feasibility gate."""
from __future__ import annotations

import sqlite3
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from ..db.connection import write_tx
from ..ranking import gate as gate_rules
from .audit import diff, log_change
from .common import Actor, NotFound, RuleViolation, clean, dumps, loads, next_code, now_iso, row_to_dict
from .framework import get_cell, get_cell_by_id
from .profile import get_profile, is_plain
from .settings import budget, cost_band_range, get_gate_checks, get_setting

TOPIC_STATUSES = ("idea", "candidate", "shortlisted", "finalist", "chosen", "dropped")
CLAUDE_STATUSES = ("idea", "candidate", "dropped")
COST_CATEGORIES = ("samples", "tests", "travel", "consumables", "equipment", "software",
                   "publication", "ethics", "other")


def _validation_message(what: str, e: ValidationError) -> str:
    return f"{what} not valid: " + "; ".join(
        f"{'.'.join(map(str, err['loc'])).removesuffix('_pkr') or 'value'}: {err['msg']}" for err in e.errors())


HEALTH_ONLY = "Health and biology fields only"      # for Claude: the schema is the same for every student


class TopicFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    research_question: str | None = None
    pathogen: str | None = Field(default=None, description=HEALTH_ONLY)
    host_species: str | None = Field(default=None, description=HEALTH_ONLY)
    study_design: str | None = Field(default=None, description=HEALTH_ONLY)
    route: Literal["data", "lab", "field", "mixed"] | None = Field(
        default=None, description="How the work is done; lab is for health and biology fields")
    ai_gis_component: str | None = Field(default=None, description=HEALTH_ONLY)
    objectives: str | None = None
    methods_summary: str | None = None
    sample_availability: Literal["easy", "moderate", "hard"] | None = Field(
        default=None, description="How easy the data or sources are to get (in health and biology, the samples)")
    sample_cost_pkr: float | None = Field(default=None, ge=0, description=HEALTH_ONLY)
    sample_source: str | None = Field(default=None, description="Where the data or sources come from (in health and biology, the samples)")
    sample_size_needed: str | None = Field(default=None, description=HEALTH_ONLY)
    duration_months: float | None = Field(default=None, gt=0)
    external_dependency: str | None = None
    cost_low_pkr: float | None = Field(default=None, ge=0)
    cost_high_pkr: float | None = Field(default=None, ge=0)
    openalex_queries: dict[str, str] | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def _costs(self):
        if self.cost_low_pkr is not None and self.cost_high_pkr is not None \
                and self.cost_low_pkr > self.cost_high_pkr:
            raise ValueError("the low cost cannot be above the high cost")
        return self


class TopicIn(TopicFields):
    cell: str | None = Field(default=None, description=f"Topic-map cell code (optional with lens items). {HEALTH_ONLY}")
    lens_items: list[str] = Field(default_factory=list, description=f"Lens item codes, e.g. CR-01, ME-03. {HEALTH_ONLY}")
    title: str = Field(min_length=5)
    variant_of: str | None = Field(default=None, description="Code of the topic this one is a variant of")
    status: Literal["idea", "candidate"] = "idea"


class CostItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    category: Literal["samples", "tests", "travel", "consumables", "equipment", "software",
                      "publication", "ethics", "other"] = Field(description="samples and tests: health and biology fields only")
    description: str = Field(min_length=1)
    quantity: float = Field(default=1, ge=0)
    unit_cost_low_pkr: float = Field(ge=0)
    unit_cost_high_pkr: float | None = Field(default=None, ge=0)
    source: str | None = None
    is_quote: bool = False
    scales_with: Literal["samples", "clusters"] | None = Field(
        default=None, description=f"Quantity follows the sample plan: samples or clusters x per_unit. {HEALTH_ONLY}")
    per_unit: float = Field(default=1, ge=0, description=f"Units per sample (or per cluster), e.g. 2 tests per sample. {HEALTH_ONLY}")

    @model_validator(mode="after")
    def _range(self):
        if self.unit_cost_high_pkr is None:
            self.unit_cost_high_pkr = self.unit_cost_low_pkr
        if self.unit_cost_high_pkr < self.unit_cost_low_pkr:
            raise ValueError("the high unit cost cannot be below the low unit cost")
        return self


# ------------------------------------------------------------------ lookups
def get_topic_row(conn: sqlite3.Connection, code: str) -> dict:
    row = conn.execute("SELECT * FROM topics WHERE code = ?", ((code or "").strip().upper(),)).fetchone()
    if row is None:
        raise NotFound(f"No topic {code!r}.")
    return dict(row)


def _check_anchor_rule(conn: sqlite3.Connection, actor: Actor, cell: dict | None, item_ids: list[int]) -> None:
    """A topic needs a promising anchor: its disease-map cell or one of its lens items. A plain field has neither."""
    if is_plain(conn):
        return
    from .lenses import anchor_problem
    if cell is None and not item_ids:
        raise RuleViolation("A topic needs a disease-map cell or at least one lens item.")
    rules = get_setting(conn, "topic_rules") or {}
    if not rules.get("require_promising_cell", True):
        return
    problem = anchor_problem(conn, cell, item_ids)
    if problem is None:
        return
    if actor.is_me and clean(actor.reason):
        return  # your explicit override, recorded in the change log
    who = "You can override this with a reason." if actor.is_me else \
        "Claude cannot override this; mark a cell or lens item promising first (with evidence) or ask the student."
    raise RuleViolation(f"{problem} {who}")


def get_cell_by_id_or_none(conn: sqlite3.Connection, cell_id: int | None) -> dict | None:
    return get_cell_by_id(conn, cell_id) if cell_id else None


def topic_item_ids(conn: sqlite3.Connection, topic_id: int) -> list[int]:
    return [r[0] for r in conn.execute("SELECT item_id FROM topic_lens_items WHERE topic_id = ? ORDER BY item_id", (topic_id,))]


def topic_lens_items(conn: sqlite3.Connection, topic_id: int) -> list[dict]:
    return [dict(r) for r in conn.execute(
        """SELECT li.code, li.name, li.status, li.lens_key, l.label AS lens FROM topic_lens_items tl
           JOIN lens_items li ON li.id = tl.item_id JOIN lenses l ON l.key = li.lens_key
           WHERE tl.topic_id = ? ORDER BY l.sort_order, li.code""", (topic_id,))]


def _check_status_change(actor: Actor, new_status: str) -> None:
    if new_status not in TOPIC_STATUSES:
        raise RuleViolation(f"Status must be one of: {', '.join(TOPIC_STATUSES)}.")
    if actor.is_claude and new_status not in CLAUDE_STATUSES:
        raise RuleViolation(f"Claude can set a topic to {', '.join(CLAUDE_STATUSES)} only; "
                            f"'{new_status}' is the student's call.")
    if new_status == "dropped" and not clean(actor.reason):
        raise RuleViolation("Dropping a topic needs a reason.")


# ------------------------------------------------------------------ create and update
def add_topic(conn: sqlite3.Connection, actor: Actor, data: TopicIn | dict) -> str:
    try:
        t = data if isinstance(data, TopicIn) else TopicIn.model_validate(data)
    except ValidationError as e:
        raise RuleViolation(_validation_message("Topic", e)) from None
    from .lenses import resolve_items
    with write_tx(conn):
        cell = get_cell(conn, t.cell) if t.cell else None
        items = resolve_items(conn, t.lens_items)
        _check_anchor_rule(conn, actor, cell, [i["id"] for i in items])
        variant_id = get_topic_row(conn, t.variant_of)["id"] if t.variant_of else None
        code = next_code(conn, "topics", "T", 3)
        ts = now_iso()
        fields = t.model_dump(exclude={"cell", "variant_of", "openalex_queries", "lens_items"})
        values = {
            "code": code, "cell_id": cell["id"] if cell else None, **fields,
            "openalex_queries": dumps(t.openalex_queries or {}),
            "variant_of": variant_id, "created_at": ts, "created_by": actor.who, "updated_at": ts,
        }
        conn.execute(f"INSERT INTO topics ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
                     list(values.values()))
        topic_id = conn.execute("SELECT id FROM topics WHERE code = ?", (code,)).fetchone()[0]
        conn.executemany("INSERT INTO topic_lens_items (topic_id, item_id, created_at, created_by) VALUES (?, ?, ?, ?)",
                         [(topic_id, i["id"], ts, actor.who) for i in items])
        log_change(conn, actor, "topic", code, "create", None,
                   {k: v for k, v in values.items() if v not in (None, "", "{}")
                    and k not in ("created_at", "updated_at", "cell_id")}
                   | {"cell": cell["code"] if cell else None, "lens_items": [i["code"] for i in items]})
        return code


def update_topic(conn: sqlite3.Connection, actor: Actor, code: str, changes: dict) -> dict:
    """Edit topic fields. Special keys: cell (move to another cell), status, title, archived."""
    changes = dict(changes)
    special = {k: changes.pop(k) for k in ("cell", "status", "title", "archived", "variant_of", "lens_items") if k in changes}
    try:
        fields = TopicFields.model_validate(changes).model_dump(exclude_unset=True)
    except ValidationError as e:
        raise RuleViolation(_validation_message("Topic change", e)) from None
    with write_tx(conn):
        topic = get_topic_row(conn, code)
        new = dict(fields)
        if "openalex_queries" in new:
            new["openalex_queries"] = dumps(new["openalex_queries"] or {})
        if "title" in special:
            title = clean(special["title"])
            if not title or len(title) < 5:
                raise RuleViolation("A topic title needs at least 5 characters.")
            new["title"] = title
        anchors_changed = False
        cell = get_cell_by_id_or_none(conn, topic["cell_id"])
        item_ids = topic_item_ids(conn, topic["id"])
        if "cell" in special:
            new_cell = get_cell(conn, special["cell"]) if clean(special["cell"]) else None
            if (new_cell or {}).get("id") != topic["cell_id"]:
                anchors_changed, cell = True, new_cell
            new["cell_id"] = new_cell["id"] if new_cell else None
        if "lens_items" in special:
            from .lenses import resolve_items
            wanted = sorted(i["id"] for i in resolve_items(conn, special["lens_items"] or []))
            if wanted != item_ids:
                anchors_changed = True
                old_codes = [i["code"] for i in topic_lens_items(conn, topic["id"])]
                conn.execute("DELETE FROM topic_lens_items WHERE topic_id = ?", (topic["id"],))
                conn.executemany("INSERT INTO topic_lens_items (topic_id, item_id, created_at, created_by) VALUES (?, ?, ?, ?)",
                                 [(topic["id"], i, now_iso(), actor.who) for i in wanted])
                log_change(conn, actor, "topic_lenses", topic["code"], "update", {"lens_items": old_codes},
                           {"lens_items": [i["code"] for i in topic_lens_items(conn, topic["id"])]})
                item_ids = wanted
        if anchors_changed:
            _check_anchor_rule(conn, actor, cell, item_ids)
        if "status" in special and special["status"] != topic["status"]:
            _check_status_change(actor, special["status"])
            new["status"] = special["status"]
            new["status_reason"] = clean(actor.reason)
        if "archived" in special:
            if actor.is_claude:
                raise RuleViolation("Claude cannot archive topics; drop it with a reason instead.")
            new["archived"] = 1 if special["archived"] else 0
        if "variant_of" in special:
            new["variant_of"] = get_topic_row(conn, special["variant_of"])["id"] if special["variant_of"] else None
        low = new.get("cost_low_pkr", topic["cost_low_pkr"])
        high = new.get("cost_high_pkr", topic["cost_high_pkr"])
        if low is not None and high is not None and low > high:
            raise RuleViolation("The low cost cannot be above the high cost.")
        before, after = diff(topic, {**topic, **new})
        if after:
            sets = ", ".join(f"{k} = ?" for k in after)
            conn.execute(f"UPDATE topics SET {sets}, updated_at = ? WHERE id = ?",
                         [*after.values(), now_iso(), topic["id"]])
            log_change(conn, actor, "topic", topic["code"],
                       "archive" if after.get("archived") == 1 else "update", before, after)
        return get_topic_row(conn, code)


# ------------------------------------------------------------------ cost
def set_cost_breakdown(conn: sqlite3.Connection, actor: Actor, code: str,
                       items: list[CostItemIn | dict]) -> dict:
    """Replace a topic's cost breakdown. An empty list clears it."""
    parsed = []
    for i, it in enumerate(items):
        try:
            parsed.append(it if isinstance(it, CostItemIn) else CostItemIn.model_validate(it))
        except ValidationError as e:
            raise RuleViolation(_validation_message(f"Cost item {i + 1}", e)) from None
    with write_tx(conn):
        topic = get_topic_row(conn, code)
        plan_row = conn.execute("SELECT sample_plan FROM topic_framing WHERE topic_id = ?", (topic["id"],)).fetchone()
        plan = loads(plan_row["sample_plan"], {}) if plan_row else {}
        for it in parsed:
            if it.scales_with == "samples":
                if not plan.get("n_total"):
                    raise RuleViolation(f"'{it.description}' is charged per sample, but this topic has no sample-size "
                                        "calculation yet. Calculate the sample size first.")
                it.quantity = plan["n_total"] * it.per_unit
            elif it.scales_with == "clusters":
                if not plan.get("clusters"):
                    raise RuleViolation(f"'{it.description}' is charged per cluster, but the sample plan has no clusters. "
                                        "Recalculate it with the units per cluster.")
                it.quantity = plan["clusters"] * it.per_unit
        old = cost_items(conn, topic["id"])
        conn.execute("DELETE FROM cost_items WHERE topic_id = ?", (topic["id"],))
        conn.executemany(
            """INSERT INTO cost_items (topic_id, category, description, quantity, unit_cost_low_pkr,
                                       unit_cost_high_pkr, source, is_quote, sort_order, scales_with, per_unit)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [(topic["id"], it.category, it.description, it.quantity, it.unit_cost_low_pkr,
              it.unit_cost_high_pkr, it.source, 1 if it.is_quote else 0, i, it.scales_with, it.per_unit)
             for i, it in enumerate(parsed)])
        conn.execute("UPDATE topics SET updated_at = ? WHERE id = ?", (now_iso(), topic["id"]))
        new = cost_items(conn, topic["id"])
        strip = lambda rows: [{k: v for k, v in r.items() if k not in ("id", "topic_id")} for r in rows]
        log_change(conn, actor, "cost_breakdown", topic["code"], "update", {"items": strip(old)},
                   {"items": strip(new)})
        return topic_cost(conn, topic)


def cost_items(conn: sqlite3.Connection, topic_id: int) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT * FROM cost_items WHERE topic_id = ? ORDER BY sort_order, id", (topic_id,))]


def topic_cost(conn: sqlite3.Connection, topic: dict) -> dict:
    """Total cost from the breakdown when there is one, otherwise from the topic's own estimate."""
    items = cost_items(conn, topic["id"])
    if items:
        low = sum(i["quantity"] * i["unit_cost_low_pkr"] for i in items)
        high = sum(i["quantity"] * i["unit_cost_high_pkr"] for i in items)
        basis = "breakdown"
    elif topic["cost_low_pkr"] is not None or topic["cost_high_pkr"] is not None:
        low = topic["cost_low_pkr"] if topic["cost_low_pkr"] is not None else topic["cost_high_pkr"]
        high = topic["cost_high_pkr"] if topic["cost_high_pkr"] is not None else topic["cost_low_pkr"]
        basis = "estimate"
    else:
        return {"low_pkr": None, "high_pkr": None, "band": None, "basis": None, "items": []}
    return {"low_pkr": low, "high_pkr": high, "band": cost_band_range(conn, low, high), "basis": basis,
            "quoted_share": (sum(i["quantity"] * i["unit_cost_high_pkr"] for i in items if i["is_quote"]) / high
                             if items and high else 0.0),
            "items": items}


# ------------------------------------------------------------------ gate
def set_gate_result(conn: sqlite3.Connection, actor: Actor, code: str, check: str, result: str,
                    justification: str, evidence: str | None = None) -> dict:
    if result not in (gate_rules.PASS, gate_rules.FAIL, gate_rules.UNKNOWN):
        raise RuleViolation("Gate result must be pass, fail or unknown.")
    justification = clean(justification)
    if not justification:
        raise RuleViolation("A gate result needs a justification.")
    with write_tx(conn):
        topic = get_topic_row(conn, code)
        checks = {c["key"]: c for c in get_gate_checks(conn)}
        if check not in checks:
            raise NotFound(f"No gate check {check!r}. Checks: {', '.join(checks)}.")
        if checks[check]["mode"] == "computed" and check == "timeline":
            raise RuleViolation("The time check is worked out from the finish date in the profile and the months the topic "
                                "needs; set the topic's duration_months instead.")
        if checks[check]["mode"] == "computed":
            raise RuleViolation(f"The {check} check is computed from the cost estimate and the budget; "
                                "set the cost breakdown instead.")
        old = row_to_dict(conn.execute("SELECT * FROM gate_results WHERE topic_id = ? AND check_key = ?",
                                       (topic["id"], check)).fetchone())
        new = {"result": result, "justification": justification, "evidence": clean(evidence),
               "set_by": actor.who, "set_at": now_iso()}
        conn.execute(
            """INSERT INTO gate_results (topic_id, check_key, result, justification, evidence, set_by, set_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT (topic_id, check_key) DO UPDATE SET result = excluded.result,
                   justification = excluded.justification, evidence = excluded.evidence,
                   set_by = excluded.set_by, set_at = excluded.set_at""",
            (topic["id"], check, *new.values()))
        log_change(conn, actor, "gate_result", f"{topic['code']}:{check}", "create" if old is None else "update",
                   None if old is None else {k: old[k] for k in ("result", "justification", "evidence")},
                   {k: new[k] for k in ("result", "justification", "evidence")})
        return gate_status(conn, topic)


def gate_status(conn: sqlite3.Connection, topic: dict) -> dict:
    """Per-check results (judged ones from the database, computed ones worked out now) and the overall result.
    With no ceiling to compare against, the budget check is left out (not a pass, not unknown) and named in
    not_checked, so a blank budget does not stop a topic and is not mistaken for a check that passed."""
    stored = {r["check_key"]: dict(r) for r in conn.execute(
        "SELECT * FROM gate_results WHERE topic_id = ?", (topic["id"],))}
    b = budget(conn)
    cost = topic_cost(conn, topic)
    from .opportunities import topic_budget
    tb = topic_budget(conn, topic["id"])
    checks, not_checked = [], []
    for c in get_gate_checks(conn):
        if c["key"] == "budget" and (not b["applies"] or tb["total"] is None):
            not_checked.append({"key": c["key"], "label": c["label"],
                                "why": ("No budget is set" if b["applies"] else "No budget limit applies")
                                       + ", so cost is not checked."})
            continue
        if c["mode"] == "computed" and c["key"] == "budget":
            from .profile import money
            prof = get_profile(conn)
            result, why = gate_rules.budget_check(cost["low_pkr"], cost["high_pkr"], tb["total"], prof["currency"],
                                                  provisional=bool(b["provisional"]))
            if tb["secured"]:
                why += (f" The ceiling includes {money(prof, tb['secured'])} of secured funding linked to this topic"
                        f" on top of the thesis budget{' of ' + money(prof, tb['base']) if tb['base'] is not None else ''}.")
            if b["provisional"] and "provisional" not in why:
                why += " (Budget is provisional.)"
            checks.append({"key": c["key"], "label": c["label"], "mode": "computed", "result": result,
                           "justification": why, "evidence": None, "set_by": "system", "set_at": None})
        elif c["mode"] == "computed" and c["key"] == "timeline":
            result, why = gate_rules.timeline_check(topic["duration_months"], get_profile(conn)["finish_by"], date.today())
            checks.append({"key": c["key"], "label": c["label"], "mode": "computed", "result": result,
                           "justification": why, "evidence": None, "set_by": "system", "set_at": None})
        else:
            s = stored.get(c["key"])
            checks.append({"key": c["key"], "label": c["label"], "mode": c["mode"],
                           "result": s["result"] if s else None,
                           "justification": s["justification"] if s else None,
                           "evidence": s["evidence"] if s else None,
                           "set_by": s["set_by"] if s else None, "set_at": s["set_at"] if s else None})
    overall = gate_rules.overall({c["key"]: c["result"] for c in checks}, [c["key"] for c in checks])
    return {"overall": overall, "checks": checks, "not_checked": not_checked}


def openalex_queries(topic: dict) -> dict:
    return loads(topic.get("openalex_queries"), {}) or {}
