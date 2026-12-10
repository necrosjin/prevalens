"""Structured data extraction from papers, their critical appraisal (risk of bias), and the evidence
gap map built from the extractions."""
from __future__ import annotations

import sqlite3
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from ..db.connection import write_tx
from ..research import appraisal as A
from ..research import design as D
from ..research import evidence_map as M
from .audit import diff, log_change
from .common import Actor, RuleViolation, dumps, loads, now_iso
from .papers import get_paper_row
from .profile import get_profile, region_alias
from .topics import _validation_message, get_topic_row

FIELDS = ("question_type", "design", "country", "province", "district", "setting", "host", "pathogen", "sample_type",
          "test", "sampling", "n", "n_positive", "measure", "estimate", "ci_low", "ci_high", "period_start",
          "period_end", "risk_factors", "limitations", "notes", "extracted_from")
VOCAB = {"question_type": D.QUESTION_TYPES, "design": D.DESIGNS, "sampling": D.SAMPLING, "measure": D.MEASURES,
         "setting": M.STUDY_SETTINGS}


class ExtractionIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    question_type: str | None = None
    design: str | None = None
    country: str | None = None
    province: str | None = Field(default=None, description="One or more, separated by ';'")
    district: str | None = None
    setting: str | None = None
    host: str | None = Field(default=None, description="One or more, separated by ';'")
    pathogen: str | None = Field(default=None, description="One or more, separated by ';'")
    sample_type: str | None = None
    test: str | None = None
    sampling: str | None = None
    n: int | None = Field(default=None, ge=0)
    n_positive: int | None = Field(default=None, ge=0)
    measure: str | None = None
    estimate: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    period_start: int | None = Field(default=None, ge=1900, le=2100)
    period_end: int | None = Field(default=None, ge=1900, le=2100)
    risk_factors: str | None = None
    limitations: str | None = None
    notes: str | None = None
    extracted_from: Literal["full_text", "abstract"] | None = None

    @field_validator("*", mode="before")
    @classmethod
    def _blank(cls, v):
        return None if isinstance(v, str) and not v.strip() else v

    @field_validator("question_type", "design", "sampling", "measure", "setting")
    @classmethod
    def _vocab(cls, v, info):
        if v is not None and v not in VOCAB[info.field_name]:
            raise ValueError(f"must be one of: {', '.join(VOCAB[info.field_name])}")
        return v

    @field_validator("province")
    @classmethod
    def _province(cls, v):
        if v is None:
            return v
        # Checked against the profile's regions in set_extraction, where the database is at hand.
        return "; ".join(dict.fromkeys(" ".join(part.split()) for part in M.split(v))) or None


def _check_numbers(d: dict) -> None:
    """Rules across fields, applied to the merged record (old values plus the change)."""
    if d.get("n") is not None and d.get("n_positive") is not None and d["n_positive"] > d["n"]:
        raise RuleViolation("Number positive cannot exceed the number tested.")
    if d.get("period_start") and d.get("period_end") and d["period_start"] > d["period_end"]:
        raise RuleViolation("The study period cannot end before it starts.")
    m, est = d.get("measure"), d.get("estimate")
    values = [x for x in (d.get("ci_low"), est, d.get("ci_high")) if x is not None]
    if m in M.PROPORTION_MEASURES and any(not 0 <= x <= 100 for x in values):
        raise RuleViolation("For a proportion give the estimate and interval in per cent (0 to 100).")
    if m in M.RATIO_MEASURES and any(x <= 0 for x in values):
        raise RuleViolation("Ratios and rates must be above 0.")
    if est is not None:
        if d.get("ci_low") is not None and d["ci_low"] > est:
            raise RuleViolation("The lower confidence limit is above the estimate.")
        if d.get("ci_high") is not None and d["ci_high"] < est:
            raise RuleViolation("The upper confidence limit is below the estimate.")
    home = (d.get("_home_country") or "").strip()
    if home and d.get("province") and d.get("country") and d["country"].strip().lower() != home.lower():
        raise RuleViolation(f"Regions are for studies in {home}; clear the region or set the country to {home}.")


def _derived(d: dict | None) -> tuple[dict, list[str]]:
    """The proportion and its Wilson interval from the counts, and any mismatch with the reported estimate."""
    if not d:
        return {}, []
    out, warnings = {}, []
    if d.get("n") and d.get("n_positive") is not None:
        p, lo, hi = M.wilson(d["n_positive"], d["n"])
        out = {"proportion_pct": round(p, 2), "wilson_low_pct": round(lo, 2), "wilson_high_pct": round(hi, 2)}
        if d.get("measure") in M.PROPORTION_MEASURES and d.get("estimate") is not None and abs(d["estimate"] - p) > 1:
            warnings.append(f"The reported estimate ({d['estimate']:g}%) differs from positives / tested "
                            f"({p:.1f}%). Check both numbers in the paper: it may report a subgroup or a weighted figure.")
    if d.get("design") and d.get("question_type"):
        fit = D.FIT.get(d["question_type"], {}).get(d["design"])
        if fit is None:
            warnings.append(f"A {D.DESIGNS[d['design']]['label'].lower()} cannot properly answer a "
                            f"{d['question_type'].replace('_', ' ')} question; weigh this paper's result with care.")
    if d.get("extracted_from") == "abstract":
        warnings.append("Extracted from the abstract only; check against the full text before relying on it.")
    return out, warnings


def _row(conn: sqlite3.Connection, table: str, paper_id: int) -> dict | None:
    r = conn.execute(f"SELECT * FROM {table} WHERE paper_id = ?", (paper_id,)).fetchone()
    return dict(r) if r else None


def _prefill(paper: dict) -> dict:
    return {k: v for k, v in {"country": paper.get("country"), "host": paper.get("host_species")}.items() if v}


def get_extraction(conn: sqlite3.Connection, code: str) -> dict:
    paper = get_paper_row(conn, code)
    ex = _row(conn, "paper_extractions", paper["id"])
    ap = _row(conn, "paper_appraisals", paper["id"])
    derived, warnings = _derived(ex)
    tool = ap["tool"] if ap else A.tool_for((ex or {}).get("design"), (ex or {}).get("question_type"))
    appraisal = None
    if ap:
        answers = loads(ap["answers"], {})
        appraisal = {k: ap[k] for k in ("tool", "overall", "overall_source", "reason", "appraised_from",
                                        "appraised_by", "updated_at")}
        appraisal["answers"] = answers
        appraisal["suggestion"] = A.suggest(ap["tool"], answers)
        if ap["appraised_from"] == "abstract":
            warnings.append("Appraised from the abstract only; most checklist items need the full methods section.")
    return {"paper": paper["code"], "title": paper["title"], "year": paper["year"],
            "extraction": {k: ex[k] for k in (*FIELDS, "extracted_by", "updated_at")} if ex else None,
            "prefill": _prefill(paper), "derived": derived, "warnings": warnings,
            "appraisal": appraisal, "suggested_tool": A.tool_for((ex or {}).get("design"), (ex or {}).get("question_type")),
            "tool": tool}


def set_extraction(conn: sqlite3.Connection, actor: Actor, code: str, data: dict) -> dict:
    """Add or change extraction fields (an empty string clears one)."""
    try:
        fields = ExtractionIn.model_validate(data).model_dump(exclude_unset=True)
        prof = get_profile(conn)
        if fields.get("province"):
            out = []
            for part in M.split(fields["province"]):
                r = region_alias(prof, part)
                if r is None:
                    raise RuleViolation(f"{part!r} is not one of your {prof['region_label'].lower()}s "
                                        f"({', '.join(prof['regions'])}). Several are separated by ';'; the list is "
                                        "in Settings > Profile.")
                out.append(r)
            fields["province"] = "; ".join(dict.fromkeys(out))
    except ValidationError as e:
        raise RuleViolation(_validation_message("Extraction", e)) from None
    with write_tx(conn):
        paper = get_paper_row(conn, code)
        old = _row(conn, "paper_extractions", paper["id"])
        current = {k: (old or {}).get(k) for k in FIELDS}
        merged = {**current, **fields}
        _check_numbers({**merged, "_home_country": prof.get("country_name")})
        before, after = diff(current, merged)
        if after:
            if old is None:
                cols = {**merged, "paper_id": paper["id"], "extracted_by": actor.who, "updated_at": now_iso()}
                conn.execute(f"INSERT INTO paper_extractions ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                             list(cols.values()))
            else:
                sets = ", ".join(f"{k} = ?" for k in after)
                conn.execute(f"UPDATE paper_extractions SET {sets}, extracted_by = ?, updated_at = ? WHERE paper_id = ?",
                             [*after.values(), actor.who, now_iso(), paper["id"]])
            log_change(conn, actor, "extraction", paper["code"], "update" if old else "create", before, after)
    return get_extraction(conn, code)


def set_appraisal(conn: sqlite3.Connection, actor: Actor, code: str, *, answers: dict | None = None,
                  tool: str | None = None, overall: str | None = None, reason: str | None = None,
                  appraised_from: str | None = None) -> dict:
    """Answer checklist items (merged with earlier answers) and set the overall risk of bias.

    Without your own overall judgement the suggestion from the answers is used. A judgement that differs
    from the suggestion, or one on a design without a checklist, needs a reason."""
    if overall and actor.is_claude:
        raise RuleViolation("The overall risk-of-bias judgement is the student's. Answer the checklist items; the app "
                            "suggests an overall level from them.")
    if overall not in (None, "", *A.LEVELS):
        raise RuleViolation(f"Overall risk of bias must be one of: {', '.join(A.LEVELS)}.")
    if appraised_from not in (None, "", "full_text", "abstract"):
        raise RuleViolation("appraised_from must be full_text or abstract.")
    with write_tx(conn):
        paper = get_paper_row(conn, code)
        old = _row(conn, "paper_appraisals", paper["id"])
        ex = _row(conn, "paper_extractions", paper["id"]) or {}
        tool = tool or (old["tool"] if old else A.tool_for(ex.get("design"), ex.get("question_type")))
        if tool not in A.TOOLS:
            raise RuleViolation(f"Unknown appraisal tool {tool!r}. Tools: {', '.join(A.TOOLS)}.")
        kept = loads(old["answers"], {}) if old and old["tool"] == tool else {}
        try:
            new_answers = A.validate_answers(tool, answers or {})
        except ValueError as e:
            raise RuleViolation(str(e)) from None
        merged = {**kept, **new_answers}
        suggestion = A.suggest(tool, merged)
        reason = (reason or "").strip() or (old["reason"] if old and old["tool"] == tool else None)
        if overall:
            source = "own"
            if (suggestion["level"] is None and A.TOOLS[tool]["kind"] == "judgement" or
                    suggestion["level"] not in (None, overall)) and not reason:
                raise RuleViolation("Give a reason for your overall judgement"
                                    + (f" (the answers suggest {suggestion['level']} risk)." if suggestion["level"] else "."))
        elif old and old["overall_source"] == "own" and old["tool"] == tool:
            overall, source = old["overall"], "own"
        else:
            overall, source = suggestion["level"], "suggested" if suggestion["level"] else None
        row = {"tool": tool, "answers": dumps(merged), "overall": overall, "overall_source": source, "reason": reason,
               "appraised_from": appraised_from or (old["appraised_from"] if old else None)}
        current = {k: old[k] for k in row} if old else {}
        before, after = diff(current, row)
        if after:
            conn.execute(
                """INSERT INTO paper_appraisals (paper_id, tool, answers, overall, overall_source, reason, appraised_from,
                                                appraised_by, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT (paper_id) DO UPDATE SET tool = excluded.tool, answers = excluded.answers,
                       overall = excluded.overall, overall_source = excluded.overall_source, reason = excluded.reason,
                       appraised_from = excluded.appraised_from, appraised_by = excluded.appraised_by,
                       updated_at = excluded.updated_at""",
                (paper["id"], *row.values(), actor.who, now_iso()))
            for d in (before, after):
                if "answers" in d and d["answers"] is not None:
                    d["answers"] = loads(d["answers"])
            log_change(conn, actor, "appraisal", paper["code"], "update" if old else "create", before or None, after)
    return get_extraction(conn, code)


# ------------------------------------------------------------------ the evidence gap map
def _scope_ids(conn: sqlite3.Connection, topic: str | None, cell: str | None) -> tuple[str, list]:
    if topic:
        t = get_topic_row(conn, topic)
        return ("""p.id IN (SELECT paper_id FROM evidence_links WHERE topic_id = ?
                    UNION SELECT se.paper_id FROM score_evidence se JOIN scores s ON s.id = se.score_id
                          WHERE s.topic_id = ?)""", [t["id"], t["id"]])
    if cell:
        c = conn.execute("SELECT id FROM framework_cells WHERE code = ?", (cell.strip().upper(),)).fetchone()
        if c is None:
            raise RuleViolation(f"No map cell {cell!r}.")
        return ("""p.id IN (SELECT paper_id FROM evidence_links WHERE cell_id = ?
                    UNION SELECT el.paper_id FROM evidence_links el JOIN topics t ON t.id = el.topic_id
                          WHERE t.cell_id = ?)""", [c["id"], c["id"]])
    return "1 = 1", []


def evidence_map(conn: sqlite3.Connection, rows: str = "pathogen", cols: str = "province", *, topic: str | None = None,
                 cell: str | None = None, text: str | None = None, year_from: int | None = None) -> dict:
    """``text`` keeps papers whose pathogen, host, sample type or test contains it."""
    where, args = _scope_ids(conn, topic, cell)
    where += " AND p.archived = 0 AND p.staged = 0"      # staged search results are not in the library until read
    if year_from:
        where += " AND p.year >= ?"
        args.append(int(year_from))
    in_scope = [dict(r) for r in conn.execute(
        f"""SELECT p.id, p.code, p.year, p.title, e.paper_id AS extracted, e.*, a.overall AS risk_of_bias
            FROM papers p LEFT JOIN paper_extractions e ON e.paper_id = p.id
            LEFT JOIN paper_appraisals a ON a.paper_id = p.id WHERE {where} ORDER BY p.code""", args)]
    if text:
        needle = text.strip().lower()
        in_scope = [r for r in in_scope if r["extracted"] and any(needle in (r.get(k) or "").lower()
                                                                  for k in ("pathogen", "host", "sample_type", "test"))]
    extracted = [r for r in in_scope if r["extracted"]]
    labels = {"design": {k: v["label"] for k, v in D.DESIGNS.items()},
              "question_type": {k: v["label"].split(":")[0] for k, v in D.QUESTION_TYPES.items()},
              "setting": M.STUDY_SETTINGS}
    try:
        prof = get_profile(conn)
        out = M.build(extracted, rows, cols, labels, regions=prof["regions"] or (),
                      country=prof.get("country_name") or "", region_label=prof["region_label"])
    except ValueError as e:
        raise RuleViolation(str(e)) from None
    missing = [r["code"] for r in in_scope if not r["extracted"]]
    from .papers import gap_summary
    out["gaps"] = gap_summary(conn, [r["id"] for r in in_scope] if (topic or cell or text) else None)
    appraised = sum(1 for r in extracted if r["risk_of_bias"])
    out["coverage"] = {"in_scope": len(in_scope), "extracted": len(extracted), "appraised": appraised,
                       "not_extracted": missing[:100], "abstract_only": sum(1 for r in extracted
                                                                             if r["extracted_from"] == "abstract")}
    out["caveat"] = ("An empty cell means no study in your library, not necessarily none published. "
                     f"{len(extracted)} of {len(in_scope)} papers in scope are extracted"
                     + (f"; extract the other {len(missing)} before reading gaps from this map." if missing else "."))
    out["dimensions"] = M.DIMENSIONS
    out["scope"] = {"topic": topic, "cell": cell, "text": text, "year_from": year_from}
    return out


def extraction_status(conn: sqlite3.Connection) -> dict[str, dict]:
    """For the papers list: which papers are extracted and appraised."""
    return {r["code"]: {"extracted": r["e"] is not None, "risk_of_bias": r["overall"], "from": r["extracted_from"]}
            for r in conn.execute(
                """SELECT p.code, e.paper_id AS e, e.extracted_from, a.overall FROM papers p
                   LEFT JOIN paper_extractions e ON e.paper_id = p.id LEFT JOIN paper_appraisals a ON a.paper_id = p.id
                   WHERE e.paper_id IS NOT NULL OR a.paper_id IS NOT NULL""")}
