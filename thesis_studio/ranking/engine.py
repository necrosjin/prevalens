"""The ranking pipeline, end to end. Pure: plain inputs in, a plain result out.

1. Eligibility: every gate check passed, every weighted criterion scored, minimum scores met, and the
   research question framed with a design that can answer it. A topic held back only by open items (gate
   checks undecided, question not framed, criteria not scored) is listed as provisional, with its score over
   the criteria scored so far and the range it could reach; a real failure keeps it out entirely.
2. Confidence of each score and of each topic (confidence.py).
3. Weighted score out of 100 (score.py).
4. Robustness: simulation over uncertain weights and scores (simulate.py).
5. Tipping points: what single change would move a topic in or out of the top 3 (tipping.py).
   With three ranked topics or fewer, all are always in the top 3, so steps 4 to 6 look at first place instead
   (params.top_k in the result says which).
6. Finalists: eligible topics whose scores the student has all reviewed, best chance of the top 3 first.
7. The student's head-to-head judgements of the finalists (ahp.py), blended 60/40 with the model.
8. The final three: safe, ambitious, balanced, never from the same area: cell, pathogen, or the same lens items (portfolio.py).
   Exactly three finalists are no choice: they are shown as first, second and third.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Mapping

import numpy as np

from .ahp import judge, pairs
from .confidence import score_confidence, signal_disagrees, topic_confidence
from .model import Params, TopicInput
from .portfolio import Candidate, pick_three, risk_index, upside
from .score import contributions, missing_criteria, normalized_weights, partial_score, point_score
from .simulate import simulate
from .tipping import score_tipping, weight_tipping


def _reasons(t: TopicInput, p: Params) -> list[tuple[str, bool, str]]:
    """(reason, excludes, rule): excludes is True for a real failure, False for an item still open. rule is the one
    not met: gate, framing, scores or minimum."""
    reasons = []
    if t.gate != "pass":
        reasons.append(("failed the feasibility gate", True, "gate") if t.gate == "fail" else
                       ("gate checks still open", False, "gate"))
    if p.require_framing and t.framing not in ("fits", "caution", "not_checked"):
        reasons.append((t.framing_note or "research question not framed yet", t.framing == "does_not_fit", "framing"))
    values = {k: s.value for k, s in t.scores.items()}
    missing = missing_criteria(values, p.weights)
    if missing:
        reasons.append(("not scored: " + ", ".join(p.labels.get(k, k) for k in missing), False, "scores"))
    for k, floor in p.floors.items():
        if p.weights.get(k, 0) > 0 and values.get(k) is not None and values[k] < floor:
            reasons.append((f"{p.labels.get(k, k)} {values[k]:g} is below the minimum {floor:g}", True, "minimum"))
    return reasons


def eligibility(t: TopicInput, p: Params) -> list[str]:
    """Reasons a topic cannot be ranked; empty when it can."""
    return [r for r, _, _ in _reasons(t, p)]


def rules_not_met(t: TopicInput, p: Params) -> list[str]:
    """The same as eligibility(), by rule (gate, framing, scores, minimum), each one once."""
    return list(dict.fromkeys(rule for _, _, rule in _reasons(t, p)))


def blocking_and_excluding(t: TopicInput, p: Params) -> tuple[list[str], list[str]]:
    """Open items (gate checks not yet decided, question not framed, criteria not scored) and real failures
    (a gate check failed, the design cannot answer the question, a score below its minimum). A topic with only
    open items is ranked provisionally; one with any real failure is not ranked."""
    rs = _reasons(t, p)
    return [r for r, x, _ in rs if not x], [r for r, x, _ in rs if x]


def rank(topics: list[TopicInput], p: Params, comparisons: Mapping[tuple[str, str], int] | None = None) -> dict:
    comparisons = comparisons or {}
    weights = {k: v for k, v in normalized_weights(p.weights).items()}
    criteria = list(weights)
    topics = sorted(topics, key=lambda t: t.code)

    rows: dict[str, dict] = {}
    not_ranked = []
    provisional = []
    for t in topics:
        conf = {k: score_confidence(k, s, t, p) for k, s in t.scores.items() if k in weights}
        reasons = eligibility(t, p)
        values = {k: s.value for k, s in t.scores.items()}
        base = {
            "code": t.code, "title": t.title, "cell": t.cell, "pathogen": t.pathogen, "lens_items": list(t.lens_items),
            "confidence": {**topic_confidence({k: c["level"] for k, c in conf.items()}, weights), "by_criterion": conf},
            "novelty_flag": signal_disagrees(t, p), "novelty_signal": t.novelty_signal,
            "unreviewed": sorted(k for k, s in t.scores.items() if k in weights and not s.reviewed and not s.self_scored),
            "risk": risk_index(t, p), "upside": upside(values, p),
        }
        blocking, excluding = blocking_and_excluding(t, p)
        if reasons and not excluding:
            part = partial_score(values, weights)
            provisional.append({**base, "provisional": True, "blocking": blocking,
                                "point_score": part["point_score"] if part else None,
                                "score_range": part["score_range"] if part else [0.0, 100.0],
                                "unscored": part["unscored"] if part else list(weights)})
        elif reasons:
            not_ranked.append({**base, "reasons": reasons, "point_score": point_score(values, weights) if not
                               missing_criteria(values, weights) else None})
        else:
            rows[t.code] = {**base, "point_score": point_score(values, weights),
                            "contributions": contributions(values, weights)}

    codes = sorted(rows)
    if len(codes) <= p.top_k:       # every topic is always in the top 3, which says nothing: look at first place
        p = replace(p, top_k=1)
    by_code = {t.code: t for t in topics}
    # The interim view: topics held back only by open items, best current score first. They never enter the
    # simulation, the finalists or the final three, which still need every check passed and every score in.
    provisional.sort(key=lambda r: (r["point_score"] is None, -(r["point_score"] or 0), r["code"]))
    for i, r in enumerate(provisional, 1):
        r["position"] = i
    result = {"criteria": criteria, "weights": weights, "params": _params_summary(p), "ranked": [], "not_ranked": not_ranked,
              "provisional": provisional,
              "tipping": {}, "finalists": [], "judgement": None, "final_three": None}
    if codes:
        values = np.array([[by_code[c].scores[k].value for k in criteria] for c in codes], dtype=float)
        spreads = np.array([[p.spread[rows[c]["confidence"]["by_criterion"][k]["level"]] for k in criteria] for c in codes])
        w = np.array([weights[k] for k in criteria])
        sim = simulate(codes, values, spreads, w, runs=p.runs, jitter=p.weight_jitter, seed=p.seed, top_k=p.top_k)
        for c in codes:
            rows[c].update(sim[c])
        if len(codes) == 1:         # a topic on its own always comes first: no chance to show
            rows[codes[0]].update(p_top=None, p_first=None)
        tips_w = weight_tipping(codes, criteria, values, w, p.top_k)
        tips_s = score_tipping(codes, criteria, values, w, p.top_k)
        result["tipping"] = {c: tips_w.get(c, []) + tips_s.get(c, []) for c in codes}

    ranked = sorted(rows.values(), key=lambda r: (-round(r["p_top"] or 0, 6), -r["expected_score"], r["code"]))
    for i, r in enumerate(ranked, 1):
        r["position"] = i
    result["ranked"] = ranked

    # Finalists: only topics whose scores are all reviewed may reach the final three.
    ready = [r for r in ranked if not r["unreviewed"]]
    finalists = ready[:p.finalists_max]
    result["finalists"] = [r["code"] for r in finalists]
    fin_codes = [r["code"] for r in finalists]
    judgement = judge(fin_codes, comparisons) if len(fin_codes) >= 2 else \
        {"complete": False, "missing": [], "priorities": {}, "cr": None, "consistent": None}
    judgement["pairs_total"] = len(pairs(fin_codes))
    result["judgement"] = judgement

    pr = judgement["priorities"]
    top_pr = max(pr.values()) if pr else 0.0
    for r in finalists:
        model = r["expected_score"] / 100.0
        mine = (pr[r["code"]] / top_pr) if pr and top_pr else None
        r["model_part"] = round(model, 4)
        r["judgement_part"] = None if mine is None else round(mine, 4)
        r["combined"] = round(model if mine is None else p.model_share * model + (1 - p.model_share) * mine, 4)

    reasons = []
    if len(ranked) < 3:
        reasons.append(f"{f'Only {len(ranked)}' if ranked else 'None'} of your topics can be ranked, and at least 3 are "
                       "needed. Finish the checks and scores of your topics, or add another topic.")
    waiting = [r["code"] for r in ranked if r["unreviewed"]]
    if len(finalists) < 3 and waiting:
        reasons.append("Scores are waiting for your review on " + ", ".join(waiting) + ".")
    picks = []
    if len(finalists) >= 3:
        cands = [Candidate(r["code"], r["combined"], r["risk"]["value"], r["upside"], r["cell"], r["pathogen"],
                           tuple(r.get("lens_items") or ())) for r in finalists]
        picks = pick_three(cands)
        for pk in picks:
            pk["combined"] = rows[pk["code"]]["combined"]
        picks.sort(key=lambda pk: (-pk["combined"], pk["code"]))
    no_choice = []
    if len(finalists) == 3:
        no_choice = ["You have three ranked topics, so all three are shown, highest combined score first. Add more topics to "
                     "compare." if len(ranked) == 3 else
                     "Only three topics are finalists, so all three are shown, highest combined score first."
                     + (f" Review the scores of {', '.join(waiting)} to compare more." if waiting else "")]
    result["final_three"] = {
        "ready": len(picks) == 3, "reasons": reasons, "picks": picks,
        "uses_your_judgement": bool(pr),
        "notes": no_choice + ([] if pr or len(finalists) < 2 else
                  [f"Compare the finalists head to head to add your judgement ({len(judgement['missing'])} "
                   f"pair{'' if len(judgement['missing']) == 1 else 's'} left)."])
                 + ([] if judgement.get("consistent") in (None, True) else
                    [f"Your comparisons contradict each other (consistency ratio {judgement['cr']:.2f}, above 0.10)."]),
    }
    return result


def _params_summary(p: Params) -> dict:
    return {"runs": p.runs, "weight_jitter": p.weight_jitter, "spread": dict(p.spread), "seed": p.seed,
            "top_k": p.top_k, "model_share": p.model_share, "finalists_max": p.finalists_max,
            "budget_pkr": p.budget_pkr, "floors": dict(p.floors)}
