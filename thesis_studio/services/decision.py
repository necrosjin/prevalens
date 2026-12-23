"""The decision in one read: up to three topics side by side, who gave each score, and why not the others.

The Compare page and the page exported for the supervisor both show exactly this, so they cannot disagree.
Every sentence is worked out from the stored scores, checks and reasons. Nothing here writes to the database.
"""
from __future__ import annotations

import sqlite3
import textwrap
from urllib.parse import quote

from ..ranking.model import Params
from ..ranking.score import MAX_SCORE, normalized_weights, partial_score
from . import framing
from .cards import _scores_block
from .common import RuleViolation, clean, today_iso
from .profile import METHOD_NOT_CHECKED, get_profile, money
from .ranking import compute, params_from_settings
from .settings import active_weight_set
from .topics import gate_status, get_topic_row, topic_cost

MAX_TOPICS = 3
WORST = 3                      # how many lost criteria "why not" names; the table shows them all


def decision(conn: sqlite3.Connection, codes: list[str] | None = None) -> dict:
    """codes: the topics to show, in that order. None starts with the top three: ranked, then provisional, then
    topics that failed a check."""
    rk = compute(conn, report=False)
    order = [r["code"] for r in rk["ranked"] + rk["provisional"] + rk["not_ranked"]]
    codes = list(dict.fromkeys(c.strip().upper() for c in codes or [] if c.strip())) or order[:MAX_TOPICS]
    if len(codes) > MAX_TOPICS:
        raise RuleViolation("Compare up to three topics at a time.")
    ranking = {r["code"]: {**r, "standing": s} for s in ("ranked", "provisional", "not_ranked") for r in rk[s]}
    params = params_from_settings(conn)
    weights = normalized_weights(active_weight_set(conn)["weights"])
    rows = [get_topic_row(conn, c) for c in codes]
    # Dropped and archived topics are not in the ranking; they are never a column here.
    topics = [_topic(conn, t, ranking[t["code"]], weights, params) for t in rows if t["code"] in ranking]
    lead = min((t for t in topics if t["standing"] != "not_ranked" and t["scored"]),
               key=lambda t: order.index(t["code"]), default=None)
    why_not = [_why_not(t, lead, weights) for t in topics if t is not lead] if lead else []
    p = get_profile(conn)
    return {
        "date": today_iso(),
        "prepared_by": {k: p[k] for k in ("student", "degree", "programme", "university", "supervisor")},
        "leader": lead and lead["code"], "summary": _summary(topics, lead, why_not), "topics": topics, "why_not": why_not,
        "dropped": [{"code": r["code"], "title": r["title"], "reason": clean(r["status_reason"])} for r in conn.execute(
            "SELECT code, title, status_reason FROM topics WHERE archived = 0 AND status = 'dropped' ORDER BY code")],
        "papers": _papers(conn, {c for t in topics for s in t["scores"] for c in s["papers"]}),
    }


# ------------------------------------------------------------------ one topic
def _given_by(score: dict) -> str | None:
    """Accepting Claude's score keeps scored_by = claude and marks it reviewed; replacing it makes a new score by me."""
    if score["value"] is None:
        return None
    if score["scored_by"] == "me":
        return "me"
    return "claude_accepted" if score["status"] == "reviewed" else "claude_unreviewed"


def _topic(conn: sqlite3.Connection, t: dict, ranked: dict, weights: dict[str, float], params: Params) -> dict:
    scores = [{"key": s["key"], "label": s["label"], "weight": round(weights.get(s["key"], 0), 1), "value": s["value"],
               "reason": s["justification"], "given_by": _given_by(s), "papers": s["evidence"]}
              for s in _scores_block(conn, t["id"], weights)["criteria"]]
    weighted = [s for s in scores if s["key"] in weights]
    part = partial_score({s["key"]: s["value"] for s in weighted}, weights)
    cost = topic_cost(conn, t)
    prof = get_profile(conn)
    low, high = cost["low_pkr"], cost["high_pkr"]
    return {
        "code": t["code"], "title": t["title"], "question": clean(t["research_question"]), "status": t["status"],
        "standing": ranked["standing"], "confidence": ranked["confidence"]["label"], "risk": ranked["risk"]["value"],
        "scored": sum(s["value"] is not None for s in weighted), "criteria": len(weighted),
        "total": part and part["point_score"], "range": part and part["score_range"], "scores": scores,
        "missing": [s["label"] for s in weighted if s["value"] is None],
        "checks": _open_checks(conn, t, weighted, params),
        "cost": "No estimate" if low is None else money(prof, low) + (f" to {high:,.0f}" if high != low else ""),
        "samples": ", ".join(x for x in ((t["sample_availability"] or "").capitalize(), clean(t["sample_source"])) if x) or None,
    }


_CHECK_ORDER = ("fail", "open", "not_checked")


def _open_checks(conn: sqlite3.Connection, t: dict, scores: list[dict], params: Params) -> list[dict]:
    """Every check that was not passed: {label, result: fail | open | not_checked, why}, failed ones first.
    not_checked is one nobody can settle now (no budget to compare with), so it is neither open nor passed."""
    gate = gate_status(conn, t)
    out = [{"label": c["label"], "result": "fail" if c["result"] == "fail" else "open",
            "why": c["justification"] or "Not checked yet."} for c in gate["checks"] if c["result"] != "pass"]
    out += [{"label": c["label"], "result": "not_checked", "why": c["why"]} for c in gate["not_checked"]]
    verdict, note = framing.verdict(conn, t)
    if params.require_framing or note == METHOD_NOT_CHECKED:
        if verdict not in ("fits", "caution"):
            out.append({"label": "The method can answer the question",
                        "result": {"does_not_fit": "fail", "not_checked": "not_checked"}.get(verdict, "open"), "why": note})
    for s in scores:
        floor = params.floors.get(s["key"])
        if floor is not None and s["value"] is not None and s["value"] < floor:
            out.append({"label": s["label"], "result": "fail",
                        "why": f"The score of {s['value']:g} is below the minimum of {floor:g} set for it."})
    return sorted(out, key=lambda c: _CHECK_ORDER.index(c["result"]))


def _papers(conn: sqlite3.Connection, codes: set[str]) -> list[dict]:
    out = []
    for r in conn.execute(f"""SELECT code, title, authors, year, journal, doi, pmid, url FROM papers
                              WHERE code IN ({', '.join('?' * len(codes))}) ORDER BY code""", sorted(codes)):
        url = r["url"] or ""
        link = (f"https://doi.org/{quote(r['doi'], safe='/:;().,-_')}" if r["doi"] else
                f"https://pubmed.ncbi.nlm.nih.gov/{r['pmid']}/" if r["pmid"] else
                url if url.startswith(("https://", "http://")) else None)
        ref = f"{r['authors'] or 'Authors not recorded'} ({r['year'] or 'no year'}). {r['title'].rstrip('.')}."
        out.append({"code": r["code"], "title": textwrap.shorten(r["title"], 70, placeholder="…"), "year": r["year"],
                    "link": link, "reference": ref + (f" {r['journal']}." if r["journal"] else "")})
    return out


# ------------------------------------------------------------------ why not the others
def _span(t: dict) -> str:
    low, high = t["range"]
    return f"{low:.1f}" if not t["missing"] else f"{low:.1f} to {high:.1f}"


def _why_not(t: dict, lead: dict, weights: dict[str, float]) -> dict:
    mine, theirs = ({s["key"]: s for s in x["scores"] if s["value"] is not None} for x in (t, lead))
    behind, ahead = [], []
    for k in (k for k in weights if k in mine and k in theirs):
        points = round(weights[k] * (theirs[k]["value"] - mine[k]["value"]) / MAX_SCORE, 1)
        if points:
            s = mine[k]
            (behind if points > 0 else ahead).append({
                "label": s["label"], "points": abs(points), "reason": s["reason"], "given_by": s["given_by"],
                "text": f"{s['value']:g} out of 5, against {theirs[k]['value']:g} for {lead['code']}. "
                        f"That {'costs' if points > 0 else 'gives'} it {abs(points):.1f} of 100 points."})
    for side in (behind, ahead):
        side.sort(key=lambda x: -x["points"])
    verdict, close = _verdict(t, lead, mine, theirs, weights)
    return {"code": t["code"], "title": t["title"], "verdict": verdict, "close": close, "behind": behind[:WORST],
            "ahead": ahead, "missing": t["missing"],
            # A check nobody made says nothing against this topic; the table shows it.
            "checks": [c for c in t["checks"] if c["result"] != "not_checked"]}


def _verdict(t: dict, lead: dict, mine: dict, theirs: dict, weights: dict[str, float]) -> tuple[str, bool]:
    """(one or two plain sentences, whether it is close)."""
    name = lead["code"]
    if not t["scored"]:
        return f"Nothing is scored yet, so there is not enough to compare it with {name}.", False
    failed = t["standing"] == "not_ranked"
    waits = t["standing"] == "provisional" and lead["standing"] == "ranked"
    still = f" {name} still leads because this topic " + (
        "failed a check." if failed else "has items still open." if waits else
        "holds its place less well when the weights and scores are shifted a little.")
    if t["missing"] or lead["missing"]:
        text = f"Some scores are missing. The full score could be {_span(t)} out of 100, against {_span(lead)} for {name}"
        if t["range"][1] < lead["range"][0]:
            return text + ", so it stays behind whatever the missing scores turn out to be.", False
        if t["range"][0] > lead["range"][1]:
            return text + ", so it is ahead whatever the missing scores turn out to be." + still, False
        return text + ", so it is too early to say which is better." + (still if failed else ""), False
    gap = round(lead["total"] - t["total"], 1)
    pair = f"{t['total']:.1f} out of 100, against {lead['total']:.1f} for {name}"
    if gap == 0:
        return (f"It is level with {name}: both have {t['total']:.1f} out of 100."
                + (still if failed or waits else " The scores alone do not separate them.")), not failed
    # Close: one score moving by one point, on either topic, would be enough to turn the order round.
    close = not failed and any(w / MAX_SCORE >= abs(gap) for k, w in weights.items()
                               if theirs[k]["value"] >= 1 or mine[k]["value"] <= 4)
    end = " It is close: one score moving by one point could turn it round." if close else ""
    if gap < 0:
        return f"It has the higher weighted score: {pair}.{still}{end}", close
    return f"It is {gap:.1f} points behind: {pair}.{end}" + (" It also failed a check." if failed else ""), close


def _summary(topics: list[dict], lead: dict | None, why_not: list[dict]) -> str:
    if not topics:
        return "No topics to compare yet."
    if lead is None:
        return "None of these topics can lead yet. A topic needs at least one score and no failed check."
    n, m = lead["scored"], lead["criteria"]
    out = [f"{lead['code']} leads with {lead['total']:.1f} out of 100." if n == m else
           f"{lead['code']} leads on what is scored so far ({n} of {m} criteria)."]
    if not why_not:
        out.append("It is the only topic here, so there is nothing to compare it with yet.")
    close = [w["code"] for w in why_not if w["close"]]
    if close:
        out.append(f"It is close: one score changed by one point could put {' or '.join(close)} level or ahead on the "
                   "weighted score.")
    waiting = sum(s["given_by"] == "claude_unreviewed" for s in lead["scores"])
    if waiting:
        out.append(f"{waiting} of its scores came from Claude and {'has' if waiting == 1 else 'have'} not been reviewed.")
    n_open = sum(c["result"] == "open" for c in lead["checks"])
    if n_open:
        out.append(f"{n_open} of its checks {'is' if n_open == 1 else 'are'} still open.")
    return " ".join(out)
