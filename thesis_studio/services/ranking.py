"""Runs the ranking engine on the database: builds the engine's inputs, adds the student's head-to-head
comparisons, and writes the report for the final three (where it stands, its strongest points, risks, cost
and samples, key papers, what would change it, questions for the supervisor)."""
from __future__ import annotations

import copy
import hashlib
import sqlite3
from dataclasses import replace
from datetime import date

from ..db.connection import write_tx
from ..ranking.engine import rank, rules_not_met
from ..ranking.model import EvidenceItem, Params, ScoreInput, TopicInput
from . import framing, gaps
from .audit import last_change_id, log_change
from .common import Actor, RuleViolation, clean, dumps, loads, now_iso
from .evidence import evidence_for
from .profile import country_name, get_profile, is_plain, money
from .searches import DISCONFIRMS
from .settings import active_weight_set, budget, get_criteria, get_setting
from .topics import gate_status, get_topic_row, topic_cost

DEFAULT_QUALITY = {"low": 1.0, "moderate": 0.8, "high": 0.5, "unappraised": 1.0}
DEFAULT_RESEARCH_RULES = {"require_framing": True}
ROLE_ORDER = ("names_gap", "supports_need", "method", "prior_work", "against", "context")
SLOT_TEXT = {"safe": "Safe", "ambitious": "Ambitious", "balanced": "Balanced",
             "first": "First", "second": "Second", "third": "Third"}


# ------------------------------------------------------------------ inputs
def params_from_settings(conn: sqlite3.Connection) -> Params:
    ws = active_weight_set(conn)
    crit = {c["key"]: c for c in get_criteria(conn)}
    sim = get_setting(conn, "simulation") or {}
    conf = get_setting(conn, "confidence") or {}
    rec = get_setting(conn, "evidence_recency") or {}
    judgement = get_setting(conn, "judgement") or {}
    kwargs = dict(
        weights=ws["weights"],
        floors={k: c["floor"] for k, c in crit.items() if c["floor"] is not None},
        budget_pkr=budget(conn)["amount_pkr"],
        current_year=date.today().year,
        recency_years=rec.get("years", 5), old_factor=rec.get("old_factor", 0.6),
        high_min_points=conf.get("high_min_points", 4.0), medium_min_points=conf.get("medium_min_points", 2.0),
        runs=int(sim.get("runs", 10_000)), weight_jitter=float(sim.get("weight_jitter", 0.30)),
        seed=int(sim.get("seed", 20261127)),
        novelty_flag_gap=float((get_setting(conn, "novelty_signal") or {}).get("flag_gap", 2.0)),
        finalists_min=int(judgement.get("finalists_min", 6)), finalists_max=int(judgement.get("finalists_max", 8)),
        model_share=float(judgement.get("model_share", 0.6)),
        labels={k: c["label"] for k, c in crit.items()}, appraisal=not is_plain(conn),
    )
    if sim.get("score_spread"):
        kwargs["spread"] = sim["score_spread"]
    if get_setting(conn, "evidence_weights"):
        kwargs["evidence_weights"] = get_setting(conn, "evidence_weights")
    kwargs["quality_factors"] = get_setting(conn, "evidence_quality") or DEFAULT_QUALITY
    kwargs["require_framing"] = bool((get_setting(conn, "research_rules") or DEFAULT_RESEARCH_RULES)["require_framing"])
    return Params(**kwargs)


def _score_inputs(conn: sqlite3.Connection, topic_id: int, me_only: set[str]) -> dict[str, ScoreInput]:
    out = {}
    for s in conn.execute(
            """SELECT id, criterion_key, value, status FROM scores
               WHERE topic_id = ? AND status IN ('unreviewed', 'reviewed')""", (topic_id,)):
        ev = tuple(EvidenceItem(r["evidence_type"], r["year"], r["overall"]) for r in conn.execute(
            """SELECT p.evidence_type, p.year, a.overall FROM score_evidence se JOIN papers p ON p.id = se.paper_id
               LEFT JOIN paper_appraisals a ON a.paper_id = p.id WHERE se.score_id = ?""", (s["id"],)))
        out[s["criterion_key"]] = ScoreInput(value=s["value"], reviewed=s["status"] == "reviewed",
                                             self_scored=s["criterion_key"] in me_only, evidence=ev)
    return out


def topic_input(conn: sqlite3.Connection, t: dict, me_only: set[str]) -> TopicInput:
    cell = conn.execute("SELECT code FROM framework_cells WHERE id = ?", (t["cell_id"],)).fetchone() if t["cell_id"] else None
    metrics = gaps.latest(conn, topic_id=t["id"])
    verdict, note = framing.verdict(conn, t)
    return TopicInput(
        code=t["code"], title=t["title"], gate=gate_status(conn, t)["overall"],
        scores=_score_inputs(conn, t["id"], me_only), cell=cell["code"] if cell else None, pathogen=t["pathogen"],
        lens_items=tuple(r[0] for r in conn.execute(
            """SELECT li.code FROM topic_lens_items tl JOIN lens_items li ON li.id = tl.item_id
               WHERE tl.topic_id = ? ORDER BY li.code""", (t["id"],))),
        disconfirmation_searches=conn.execute(
            f"SELECT count(*) FROM searches s WHERE s.topic_id = ? AND {DISCONFIRMS}", (t["id"],)).fetchone()[0],
        # A signal marked disputed (checked against other sources and found wrong) is not used.
        novelty_signal=metrics["novelty_signal"] if metrics and not metrics.get("disputed") else None,
        cost_high_pkr=_net_cost(conn, t), sample_availability=t["sample_availability"],
        external_dependency=bool(clean(t["external_dependency"])), duration_months=t["duration_months"], route=t["route"],
        framing=verdict, framing_note=note,
    )


def comparisons(conn: sqlite3.Connection) -> dict[tuple[str, str], dict]:
    """Latest judgement for each pair, keyed (a, b) with a < b and the preference for a over b."""
    out: dict[tuple[str, str], dict] = {}
    for r in conn.execute(
            """SELECT c.id, ta.code AS a, tb.code AS b, c.preference, c.note, c.created_at
               FROM comparisons c JOIN topics ta ON ta.id = c.topic_a JOIN topics tb ON tb.id = c.topic_b
               ORDER BY c.id"""):
        a, b, pref = r["a"], r["b"], r["preference"]
        if a > b:
            a, b, pref = b, a, -pref
        out[(a, b)] = {"preference": pref, "note": r["note"], "at": r["created_at"]}
    return out


# ------------------------------------------------------------------ the ranking
_CACHE: dict[tuple, dict] = {}
_CACHE_MAX = 8


def compute(conn: sqlite3.Connection, *, report: bool = True) -> dict:
    """The ranking, recomputed only when the database has changed since the last run.

    Every write goes through the change log, so (database file, latest change id, today's date)
    identifies the data exactly; the date is there because evidence recency depends on the year.
    """
    key = (conn.execute("PRAGMA database_list").fetchone()[2], last_change_id(conn), date.today().isoformat(), report)
    if key in _CACHE:
        return copy.deepcopy(_CACHE[key])
    result = _compute(conn, report=report)
    if len(_CACHE) >= _CACHE_MAX:
        _CACHE.pop(next(iter(_CACHE)))
    _CACHE[key] = result
    return copy.deepcopy(result)


def _compute(conn: sqlite3.Connection, *, report: bool) -> dict:
    params = params_from_settings(conn)
    me_only = {c["key"] for c in get_criteria(conn) if c["scored_by"] == "me"}
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM topics WHERE archived = 0 AND status != 'dropped' ORDER BY code")]
    inputs = [topic_input(conn, t, me_only) for t in rows]
    comps = comparisons(conn)
    result = rank(inputs, params, {k: v["preference"] for k, v in comps.items()})
    result["weight_set"] = {k: v for k, v in active_weight_set(conn).items() if k in ("id", "name", "status")}
    result["labels"] = {c["key"]: c["label"] for c in get_criteria(conn)}
    result["dropped"] = [{"code": r["code"], "title": r["title"]} for r in conn.execute(
        "SELECT code, title FROM topics WHERE archived = 0 AND status = 'dropped' ORDER BY code")]
    result["comparisons"] = [{"a": a, "b": b, **v} for (a, b), v in comps.items()
                             if a in result["finalists"] and b in result["finalists"]]
    params = replace(params, top_k=result["params"]["top_k"])        # the number used, so the hash stands for these results
    result["inputs_hash"] = hashlib.sha256(dumps({"inputs": [repr(i) for i in inputs], "params": repr(params),
                                                  "comparisons": sorted(comps)}).encode()).hexdigest()[:16]
    result["budget"] = budget(conn)
    if report and result["final_three"]["picks"]:
        result["final_three"]["report"] = [pick_report(conn, result, p) for p in result["final_three"]["picks"]]
    return result


# ------------------------------------------------------------------ the report for each pick
def place(result: dict) -> str:
    """What the chances and the tipping points of this ranking are about."""
    k = result["params"]["top_k"]
    return "first place" if k == 1 else f"the top {k}"


def tip_text(tip: dict, result: dict) -> str:
    name = result["labels"].get(tip["criterion"], tip["criterion"])
    effect = f"{'Drops out of' if tip['effect'] == 'leaves the top' else 'Moves into'} {place(result)}"
    if tip["kind"] == "weight":
        move = "falls to" if tip["direction"] == "down" else "rises to"
        return f"{effect} if the {name} weight {move} {tip['threshold']:g} (now {tip['current']:g})."
    move = "falls to" if tip["threshold"] < tip["current"] else "rises to"
    return f"{effect} if its {name} score {move} {tip['threshold']:g} (now {tip['current']:g})."


def _net_cost(conn: sqlite3.Connection, t: dict) -> float | None:
    """High cost estimate less any secured funding linked to the topic (for the cost risk)."""
    from .opportunities import secured_for
    high = topic_cost(conn, t)["high_pkr"]
    return None if high is None else max(0.0, high - secured_for(conn, t["id"]))


def pick_report(conn: sqlite3.Connection, result: dict, pick: dict) -> dict:
    code = pick["code"]
    p = get_profile(conn)
    plain = p["plain"]
    row = next(r for r in result["ranked"] if r["code"] == code)
    labels = result["labels"]
    b = budget(conn)
    t = get_topic_row(conn, code)
    cost = topic_cost(conn, t)
    ev = evidence_for(conn, topic_id=t["id"])
    weights = result["weights"]

    contribs = sorted(row["contributions"].items(), key=lambda kv: -kv[1])
    why = [f"{labels.get(k, k)}: {v:.1f} of {weights[k]:.0f} points" for k, v in contribs[:3]]
    standing = (f"Expected score {row['expected_score']:.1f} (weighted score {row['point_score']:.1f})."
                + (f" In {place(result)} in {row['p_top'] * 100:.0f}% of 10,000 simulated weightings."
                   if row["p_top"] is not None else ""))
    gaps_named = [e for e in ev if e["role"] == "names_gap"]
    if gaps_named:
        why.append(f"Fills a gap named by {len({e['code'] for e in gaps_named})} paper(s): "
                   + "; ".join(sorted({e['gap_text'] or e['title'] for e in gaps_named})[:2]))
    if row.get("judgement_part") is not None:
        standing += f" Your head-to-head judgements put it at {row['judgement_part'] * 100:.0f}% of your favourite."

    risks = []
    values = {r["criterion_key"]: r["value"] for r in conn.execute(
        "SELECT criterion_key, value FROM scores WHERE topic_id = ? AND status IN ('unreviewed', 'reviewed')", (t["id"],))}
    weak = [f"{labels.get(k, k)} {v:g}" for k, v in values.items() if k in weights and v <= 2]
    if weak:
        risks.append("Weak on " + ", ".join(weak) + ".")
    low = [labels.get(k, k) for k, c in row["confidence"]["by_criterion"].items() if c["level"] == "low"]
    if low:
        risks.append("Thin evidence behind " + ", ".join(low) + ".")
    if row["novelty_flag"]:
        risks.append(f"The novelty score disagrees with the OpenAlex signal ({row['novelty_signal']:g}).")
    parts = row["risk"]["parts"]
    if parts["cost"] >= 0.6:
        high = money(p, cost["high_pkr"])
        risks.append(f"Cost is close to or above the budget (high estimate {high}).")
    verdict, note = framing.verdict(conn, t)
    if verdict == "not_checked" and not plain:      # a plain field says it once, at the top of the page
        risks.append(f"Method {note}.")
    if b["applies"]:
        risks += [c["why"] for c in gate_status(conn, t)["not_checked"]]
    if parts["samples"] >= 1:
        risks.append("Sources or data are hard to get." if plain else "Samples are hard to get.")
    if parts["dependency"]:
        risks.append(f"Depends on {t['external_dependency']}.")
    prior = [e for e in ev if e["role"] == "prior_work"]
    if prior:
        risks.append(f"{len(prior)} paper(s) already do something close: " + ", ".join(sorted({e['code'] for e in prior})) + ".")
    metrics = gaps.latest(conn, topic_id=t["id"])
    if metrics and (metrics["counts"].get("preprints_recent") or 0) > 0:
        risks.append(f"{metrics['counts']['preprints_recent']} recent preprint(s) on the topic: others may be working on it.")
    if pick.get("conflict"):
        risks.append(f"Overlaps another of the three ({pick['conflict']}).")

    key_papers = sorted(ev, key=lambda e: (ROLE_ORDER.index(e["role"]) if e["role"] in ROLE_ORDER else 9, -(e["year"] or 0)))
    seen, papers = set(), []
    for e in key_papers:
        if e["code"] not in seen:
            seen.add(e["code"])
            papers.append({"code": e["code"], "title": e["title"], "year": e["year"], "role": e["role"]})
        if len(papers) == 6:
            break

    from .opportunities import list_opportunities
    from .outputs import outputs_for
    outputs = [o for o in outputs_for(conn, t["id"]) if o["status"] != "dropped"]
    opps = list_opportunities(conn, topic=code)
    if not outputs:
        risks.append("No outputs planned beyond the thesis yet.")
    questions = []
    uni = p.get("university") or "your university"
    if plain:
        questions.append("Is my method a sound way to answer this question? The app did not check it.")
    sf = row["confidence"]["by_criterion"].get("supervisor_fit")
    if sf and sf["level"] != "high":
        questions.append(f"Does this fit your current projects, data or {'sources' if plain else 'lab work'}, and would you "
                         "supervise it?")
    if cost["basis"] != "breakdown" or (cost.get("quoted_share") or 0) < 0.5:
        known = "Most of the cost is still an estimate" if cost["basis"] else "No cost is recorded yet"
        questions.append(f"Is the cost realistic? ({known}.)" if plain else
                         f"Can the tests be run at {uni}, and at what price? ({known}.)")
    if clean(t["external_dependency"]):
        questions.append(f"Can we get access to {t['external_dependency']}, and how long would it take?")
    if t["route"] in ("field", "lab", "mixed"):
        questions.append(f"What does ethics approval need for this {'work' if plain else 'sampling'}, and how long does it "
                         "take here?")
    if row["novelty_flag"] or not conn.execute(
            f"SELECT 1 FROM searches s WHERE s.topic_id = ? AND {DISCONFIRMS}", (t["id"],)).fetchone():
        questions.append(f"Do you know of ongoing or unpublished work on this in {country_name(p)}?")
    if outputs:
        questions.append("Is the outputs plan realistic (" + "; ".join(o["kind_label"].lower() for o in outputs[:4])
                         + "), and which journal or venue would you aim for?")
    if b["applies"] and b["provisional"] and b["amount_pkr"] is not None:
        questions.append(f"Is {money(p, b['amount_pkr'])} the right budget ceiling for the thesis?")
    elif b["applies"] and b["amount_pkr"] is None:
        questions.append("What budget can the thesis have?")

    return {
        "slot": pick["slot"], "slot_label": SLOT_TEXT.get(pick["slot"], pick["slot"]), "code": code, "title": t["title"],
        "research_question": framing.question(conn, t), "standing": standing, "why": why, "risks": risks or ["No major risk flagged."],
        "cost": {"low_pkr": cost["low_pkr"], "high_pkr": cost["high_pkr"], "band": cost["band"], "basis": cost["basis"]},
        "samples": {"availability": t["sample_availability"], "source": t["sample_source"], "cost_per_sample_pkr": t["sample_cost_pkr"]},
        "key_papers": papers,
        "outputs": [{k: o[k] for k in ("kind", "kind_label", "title", "target", "due", "status")} for o in outputs],
        "opportunities": [{k: o[k] for k in ("code", "title", "kind_label", "status", "deadline", "amount_pkr")}
                          for o in opps],
        "what_would_change_it": [tip_text(x, result) for x in result["tipping"].get(code, [])][:5]
                                or [f"No single change of one weight or one score moves it into or out of {place(result)}."],
        "questions_for_supervisor": questions[:5],
        "risk_index": row["risk"]["value"], "confidence": row["confidence"]["label"], "combined": row.get("combined"),
    }


# ------------------------------------------------------------------ comparisons and snapshots
def set_comparison(conn: sqlite3.Connection, actor: Actor, a: str, b: str, preference: int, note: str | None = None) -> dict:
    """The student's judgement of one pair: 2 strongly A ... -2 strongly B. The latest judgement counts."""
    if not actor.is_me:
        raise RuleViolation("Only the student makes head-to-head judgements.")
    if preference not in (-2, -1, 0, 1, 2):
        raise RuleViolation("Preference must be -2, -1, 0, 1 or 2.")
    with write_tx(conn):
        ta, tb = get_topic_row(conn, a), get_topic_row(conn, b)
        if ta["id"] == tb["id"]:
            raise RuleViolation("Compare two different topics.")
        conn.execute("INSERT INTO comparisons (topic_a, topic_b, preference, note, created_at) VALUES (?, ?, ?, ?, ?)",
                     (ta["id"], tb["id"], preference, clean(note), now_iso()))
        log_change(conn, actor, "comparison", f"{ta['code']}~{tb['code']}", "create", None,
                   {"a": ta["code"], "b": tb["code"], "preference": preference, "note": clean(note)})
    return {"a": ta["code"], "b": tb["code"], "preference": preference}


def save_snapshot(conn: sqlite3.Connection, actor: Actor, label: str | None = None) -> dict:
    result = compute(conn)
    summary = {
        "ranked": [{k: r.get(k) for k in ("code", "title", "position", "point_score", "expected_score", "p_top",
                                          "rank_p05", "rank_p95", "combined")} | {"confidence": r["confidence"]["label"]}
                   for r in result["ranked"]],
        "final_three": result["final_three"], "judgement": result["judgement"], "not_ranked": [
            {"code": r["code"], "reasons": r["reasons"]} for r in result["not_ranked"]],
        "provisional": [{k: r.get(k) for k in ("code", "title", "position", "point_score", "score_range", "blocking")}
                        for r in result.get("provisional", [])],
    }
    with write_tx(conn):
        cur = conn.execute(
            """INSERT INTO ranking_runs (run_at, weight_set_id, label, params, inputs_hash, results, created_by)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (now_iso(), result["weight_set"]["id"], clean(label), dumps(result["params"]), result["inputs_hash"],
             dumps(summary), actor.who))
        log_change(conn, actor, "ranking_run", cur.lastrowid, "create", None,
                   {"label": clean(label), "top": [r["code"] for r in result["ranked"][:3]],
                    "final_three": [p["code"] for p in result["final_three"]["picks"]]})
    return {"id": cur.lastrowid, "inputs_hash": result["inputs_hash"]}


def list_snapshots(conn: sqlite3.Connection, limit: int = 50) -> list[dict]:
    out = []
    for r in conn.execute("SELECT * FROM ranking_runs ORDER BY id DESC LIMIT ?", (limit,)):
        d = dict(r)
        res = loads(d.pop("results"))
        d["params"] = loads(d["params"])
        d["top_k"] = d["params"].get("top_k", 3)            # what the order was: chance of the top 3, or of first place
        d["top"] = [x["code"] for x in res["ranked"][:3]]
        d["final_three"] = [p["code"] for p in res["final_three"]["picks"]]
        out.append(d)
    return out


def what_blocks(conn: sqlite3.Connection, topic: dict) -> list[str]:
    """What still keeps one topic out of the ranking, by the engine's own rule; empty when nothing does."""
    return rules_not_met(topic_input(conn, topic, set()), params_from_settings(conn))


def topic_confidence_block(conn: sqlite3.Connection, code: str) -> dict:
    """Confidence of each of one topic's scores, for the topic page."""
    from ..ranking.confidence import score_confidence, signal_disagrees, topic_confidence
    t = get_topic_row(conn, code)
    p = params_from_settings(conn)
    me_only = {c["key"] for c in get_criteria(conn) if c["scored_by"] == "me"}
    ti = topic_input(conn, t, me_only)
    by = {k: score_confidence(k, s, ti, p) for k, s in ti.scores.items() if k in p.weights}
    return {**topic_confidence({k: v["level"] for k, v in by.items()}, p.weights), "by_criterion": by,
            "novelty_signal": ti.novelty_signal, "novelty_flag": signal_disagrees(ti, p)}
