"""JSON API for the desktop app. Every route calls the service layer; nothing here writes SQL.

Security (the API listens on 127.0.0.1 only):
- every /api request must carry the per-launch token in the X-Studio-Token header, so a web page
  open in a browser on this PC cannot read or change your data;
- the Host header must be 127.0.0.1 or localhost (blocks DNS-rebinding tricks).
All writes made through the app are recorded as actor "me", channel "app".
"""
from __future__ import annotations

import logging
import mimetypes
import secrets
import sqlite3
from pathlib import Path
from typing import Any, Callable

from flask import Flask, Response, g, jsonify, request, send_from_directory
from pydantic import ValidationError

from . import __version__, claude_link, projects
from .dataio import decision_page, routine
from .dataio.backup import backup_database
from .dataio.export import export_csv, export_json
from .dataio.hub_export import export_hub
from .db import connect
from .research import appraisal as appraisal_tools
from .research import design as research_design
from .research import samplesize
from .services import (audit, cards, decision, evidence, extraction, field, findings, framework, framing, gaps, lenses,
                       literature, offline_model, papers, plan, ranking, records, references, scoring, searches,
                       settings, topics)
from .services.common import Actor, NotFound, RuleViolation, StudioError

log = logging.getLogger("thesis_studio.api")

EDITABLE_SETTINGS = ("budget", "cost_bands", "topic_rules", "openalex", "ui", "meta", "simulation", "judgement",
                     "confidence", "evidence_weights", "evidence_recency", "novelty_signal", "evidence_quality",
                     "research_rules")
RANKING_SETTINGS = ("simulation", "judgement", "confidence", "evidence_weights", "evidence_recency", "novelty_signal",
                    "evidence_quality", "research_rules")

# Windows' registry often maps .js to text/plain, which browsers refuse to run as a module.
for _type, _ext in (("text/javascript", ".js"), ("text/javascript", ".mjs"), ("text/css", ".css"),
                    ("image/svg+xml", ".svg"), ("image/x-icon", ".ico"), ("image/png", ".png"),
                    ("application/json", ".json"), ("font/woff2", ".woff2")):
    mimetypes.add_type(_type, _ext)

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       "connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")


def create_app(db_path: str | Path, *, token: str, thesis_dir: str | Path, backup_dir: str | Path,
               export_dir: str | Path, static_dir: str | Path | None = None,
               library_dir: str | Path | None = None, papers_dir: str | Path | None = None) -> Flask:
    """thesis_dir: where the (legacy) Thesis Hub lives; library_dir: the folder attached PDFs are stored
    relative to; papers_dir: where they are copied. Both default to the legacy layout under thesis_dir."""
    app = Flask(__name__, static_folder=None)
    app.config.update(DB_PATH=str(db_path), TOKEN=token, THESIS_DIR=Path(thesis_dir),
                      LIBRARY_DIR=Path(library_dir) if library_dir else Path(thesis_dir),
                      PAPERS_DIR=Path(papers_dir) if papers_dir else Path(thesis_dir) / "03 Papers",
                      BACKUP_DIR=Path(backup_dir), EXPORT_DIR=Path(export_dir),
                      STATIC_DIR=Path(static_dir) if static_dir else None, ALLOWED_HOSTS=None,
                      ON_SHUTDOWN=None, JSON_SORT_KEYS=False)
    app.json.sort_keys = False

    # ------------------------------------------------------------------ plumbing
    def db() -> sqlite3.Connection:
        if "db" not in g:
            g.db = connect(app.config["DB_PATH"])
        return g.db

    @app.teardown_appcontext
    def _close(_exc):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    def me() -> Actor:
        reason = (body().get("reason") or None) if request.method != "GET" else None
        return Actor("me", "app", tool=f"{request.method} {request.path}", reason=reason)

    def body() -> dict:
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    def without(d: dict, *keys: str) -> dict:
        return {k: v for k, v in d.items() if k not in keys}

    @app.before_request
    def _guard():
        allowed = app.config["ALLOWED_HOSTS"]
        if allowed is not None and request.host not in allowed:
            return jsonify(error="Unexpected host."), 403
        if request.path.startswith("/api/"):
            sent = request.headers.get("X-Studio-Token", "")
            if not secrets.compare_digest(sent, app.config["TOKEN"]):
                return jsonify(error="Missing or wrong app token."), 401
        return None

    @app.after_request
    def _headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Frame-Options"] = "DENY"
        if resp.mimetype == "text/html":
            resp.headers["Content-Security-Policy"] = CSP
        return resp

    @app.errorhandler(StudioError)
    def _studio_error(e: StudioError):
        status = 404 if isinstance(e, NotFound) else 422 if isinstance(e, RuleViolation) else 400
        return jsonify(error=str(e)), status

    @app.errorhandler(ValidationError)
    def _validation(e: ValidationError):
        return jsonify(error="; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())), 422

    @app.errorhandler(Exception)
    def _unexpected(e: Exception):
        from werkzeug.exceptions import HTTPException
        if isinstance(e, HTTPException):
            return jsonify(error=e.description), e.code
        log.exception("Unexpected error on %s %s", request.method, request.path)
        return jsonify(error=f"Unexpected error: {e}"), 500

    route = app.route

    # ------------------------------------------------------------------ overview
    @route("/api/health")
    def health():
        return jsonify(ok=True, version=__version__)

    @route("/api/status")
    def status():
        return jsonify(cards.get_status(db()))

    @route("/api/changes/latest")
    def latest_change():
        return jsonify(id=audit.last_change_id(db()))

    @route("/api/history")
    def history():
        a = request.args
        rows = audit.history(db(), entity=a.get("entity") or None, entity_id=a.get("entity_id") or None,
                             actor=a.get("actor") or None, limit=int(a.get("limit", 200)),
                             related_to=a.get("related_to") or None)
        # The History tab prints field names as they are. Amounts are in the student's own currency, so the old
        # internal ending goes.
        return Response(app.json.dumps(rows).replace('_pkr":', '":'), mimetype="application/json")

    # ------------------------------------------------------------------ plan
    @route("/api/plan")
    def get_plan():
        return jsonify(plan.get_plan(db()))

    @route("/api/plan", methods=["PUT"])
    def put_plan():
        b = body()
        return jsonify(plan.set_plan(db(), me(), b.get("current_phase"), b.get("next_step")))

    @route("/api/phases/<int:phase_id>", methods=["PATCH"])
    def patch_phase(phase_id: int):
        return jsonify(plan.update_phase(db(), me(), phase_id, **without(body(), "reason")))

    # ------------------------------------------------------------------ disease map
    @route("/api/framework")
    def get_framework():
        return jsonify(framework.get_framework(db()))

    @route("/api/cells/<code>")
    def get_cell(code: str):
        conn = db()
        cell = framework.get_cell(conn, code)
        cell["evidence"] = evidence.evidence_for(conn, cell_id=cell["id"])
        cell["topics"] = cards.list_topics(conn, cell=cell["code"])
        cell["searches"] = searches.list_searches(conn, cell=cell["code"])
        cell["gap_metrics"] = gaps.latest(conn, cell_id=cell["id"])
        return jsonify(cell)

    @route("/api/cells/<code>", methods=["PATCH"])
    def patch_cell(code: str):
        return jsonify(framework.update_cell(db(), me(), code, **without(body(), "reason")))

    # ------------------------------------------------------------------ papers and evidence
    @route("/api/papers")
    def list_papers():
        a = request.args
        return jsonify(papers.find_papers(
            db(), text=a.get("text") or None, tag=a.get("tag") or None, topic=a.get("topic") or None,
            cell=a.get("cell") or None, year_from=int(a["year_from"]) if a.get("year_from") else None,
            include_archived=a.get("archived") == "1", limit=int(a.get("limit", 100)),
            staged=a.get("staged") == "1"))

    @route("/api/topics/<code>/gap-metrics/dispute", methods=["POST"])
    def dispute_topic_signal(code: str):
        b = body()
        return jsonify(gaps.dispute(db(), me(), topic=code, reason=b.get("reason"), disputed=b.get("disputed", True)))

    @route("/api/cells/<code>/gap-metrics/dispute", methods=["POST"])
    def dispute_cell_signal(code: str):
        b = body()
        return jsonify(gaps.dispute(db(), me(), cell=code, reason=b.get("reason"), disputed=b.get("disputed", True)))

    @route("/api/literature/manual-sources")
    def manual_sources():
        from .services.literature import manual_sweeps
        return jsonify(manual_sweeps(db()))

    @route("/api/findings-table")
    def findings_table():
        return jsonify(findings.findings_table(db(), request.args.get("topic")))

    @route("/api/findings-table/pick", methods=["POST"])
    def pick_with_model():
        return jsonify(findings.pick_with_model(db(), body().get("code") or ""))

    @route("/api/offline-model")
    def offline_status():
        return jsonify(offline_model.status())

    @route("/api/offline-model", methods=["POST"])
    def offline_action():
        return jsonify(offline_model.act(body().get("action") or ""))

    @route("/api/projects")
    def list_projects():
        return jsonify(projects.listing())

    @route("/api/projects", methods=["POST"])
    def change_projects():
        b = body()
        if b.get("action") == "create":
            return jsonify(projects.create(b.get("name")))
        if b.get("action") == "rename":
            return jsonify(projects.rename(b.get("id"), b.get("name")))
        if b.get("action") == "open":
            return jsonify(projects.open_next(b.get("id")))
        raise RuleViolation("Unknown action.")

    @route("/api/claude", methods=["POST"])
    def connect_claude():
        return jsonify(message=claude_link.connect())

    @route("/api/offline-model/explain", methods=["POST"])
    def explain_page():
        b = body()
        return jsonify(answer=offline_model.explain(b.get("page"), b.get("text"), b.get("question"), b.get("screen")))

    @route("/api/findings-table/abstracts", methods=["POST"])
    def get_missing_abstracts():
        return jsonify(findings.get_abstracts(db(), me(), body().get("codes")))

    @route("/api/papers/<code>/suggestions")
    def paper_suggestions(code: str):
        return jsonify(findings.suggestions(db(), code))

    @route("/api/papers/lookup", methods=["POST"])
    def lookup_paper():
        return jsonify(literature.lookup_doi(db(), body().get("doi") or ""))

    @route("/api/papers", methods=["POST"])
    def add_paper():
        b = without(body(), "reason")
        actor = me().with_(source=b.get("source_tool") or "manual entry")
        return jsonify(papers.add_papers(db(), actor, [b])[0])

    @route("/api/papers/import", methods=["POST"])
    def import_papers():
        b = body()
        tags = [t.strip() for t in (b.get("tags") or []) if isinstance(t, str) and t.strip()]
        return jsonify(references.import_references(db(), me(), b.get("text", ""), source_tool=b.get("source_tool") or None,
                                                    tags=tags))

    @route("/api/papers/export", methods=["POST"])
    def export_papers():
        b = body()
        return jsonify(references.export_references(db(), me(), app.config["EXPORT_DIR"], b.get("format", "bibtex"),
                                                    tag=b.get("tag"), topic=b.get("topic")))

    @route("/api/papers/<code>")
    def get_paper(code: str):
        return jsonify(papers.get_paper(db(), code))

    @route("/api/papers/<code>", methods=["PATCH"])
    def patch_paper(code: str):
        papers.update_paper(db(), me(), code, **without(body(), "reason"))
        return jsonify(papers.get_paper(db(), code))

    @route("/api/papers/<code>/gaps", methods=["POST"])
    def add_gap(code: str):
        b = body()
        return jsonify(code=papers.add_gap(db(), me(), code, b.get("text", ""), b.get("quote"), b.get("gap_type") or None))

    @route("/api/gaps")
    def list_gaps():
        return jsonify(papers.gap_summary(db()))

    @route("/api/gaps/<code>", methods=["PATCH"])
    def patch_gap(code: str):
        return jsonify(papers.set_gap_type(db(), me(), code, body().get("gap_type") or None))

    # ------------------------------------------------------------------ opportunities and outputs
    @route("/api/opportunities")
    def list_opps():
        from .services import opportunities as O
        include = request.args.get("archived") == "1"
        return jsonify(items=O.list_opportunities(db(), include_archived=include, topic=request.args.get("topic") or None),
                       kinds=O.kinds(db()), statuses=O.STATUSES)

    @route("/api/opportunities", methods=["POST"])
    def add_opp():
        from .services import opportunities as O
        b = body()
        topics_ = b.pop("topics", None) or []
        return jsonify(code=O.add_opportunity(db(), me(), without(b, "reason"), topics=topics_))

    @route("/api/opportunities/<code>", methods=["PATCH"])
    def patch_opp(code: str):
        from .services import opportunities as O
        b = without(body(), "reason")
        if "archived" in b:
            return jsonify(O.archive_opportunity(db(), me(), code, bool(b["archived"])))
        return jsonify(O.update_opportunity(db(), me(), code, b))

    @route("/api/opportunities/<code>/topics", methods=["POST"])
    def link_opp(code: str):
        from .services import opportunities as O
        b = body()
        return jsonify(O.link_topic(db(), me(), code, b.get("topic", ""), b.get("note"), unlink=bool(b.get("unlink"))))

    @route("/api/topics/<code>/outputs", methods=["PUT"])
    def put_outputs(code: str):
        from .services import outputs as OUT
        return jsonify(OUT.set_outputs(db(), me(), code, body().get("outputs") or []))

    @route("/api/evidence-roles")
    def evidence_roles():
        return jsonify(evidence.ROLES)

    @route("/api/evidence", methods=["POST"])
    def link():
        b = body()
        return jsonify(evidence.link_evidence(db(), me(), b.get("papers") or [], b.get("role", ""),
                                              topic=b.get("topic"), cell=b.get("cell"), gap=b.get("gap"),
                                              note=b.get("note")))

    @route("/api/evidence", methods=["DELETE"])
    def unlink():
        b = body()
        n = evidence.unlink_evidence(db(), me(), b.get("paper", ""), b.get("role", ""),
                                     topic=b.get("topic"), cell=b.get("cell"))
        return jsonify(removed=n)

    # ------------------------------------------------------------------ searches
    @route("/api/searches")
    def list_searches():
        a = request.args
        return jsonify(searches.list_searches(db(), topic=a.get("topic") or None, cell=a.get("cell") or None,
                                              limit=int(a.get("limit", 500))))

    @route("/api/searches", methods=["POST"])
    def add_search():
        b = without(body(), "reason")
        return jsonify(code=searches.log_search(db(), me().with_(source=b.get("tool")), b))

    # ------------------------------------------------------------------ topics
    @route("/api/topics")
    def list_topics():
        a = request.args
        return jsonify(cards.list_topics(
            db(), status=a.get("status") or None, cell=a.get("cell") or None, tier=a.get("tier") or None,
            system=a.get("system") or None, gate=a.get("gate") or None, text=a.get("text") or None,
            include_archived=a.get("archived") == "1", lens_item=a.get("lens_item") or None, lens=a.get("lens") or None))

    @route("/api/topics", methods=["POST"])
    def add_topic():
        code = topics.add_topic(db(), me(), without(body(), "reason"))
        return jsonify(cards.get_topic(db(), code))

    @route("/api/topics/<code>")
    def get_topic(code: str):
        return jsonify(cards.get_topic(db(), code))

    @route("/api/topics/<code>", methods=["PATCH"])
    def patch_topic(code: str):
        topics.update_topic(db(), me(), code, without(body(), "reason"))
        return jsonify(cards.get_topic(db(), code))

    @route("/api/topics/<code>/find-papers", methods=["POST"])
    def find_topic_papers(code: str):
        b = body()
        return jsonify(literature.find_for_topic(db(), me(), code, query=b.get("query"), sources=b.get("sources")))

    @route("/api/topics/<code>/found-papers", methods=["POST"])
    def add_found_papers(code: str):
        return jsonify(literature.add_to_topic(db(), me(), code, body().get("records")))

    @route("/api/topics/<code>/costs", methods=["PUT"])
    def put_costs(code: str):
        topics.set_cost_breakdown(db(), me(), code, body().get("items") or [])
        return jsonify(cards.get_topic(db(), code))

    @route("/api/topics/<code>/gate/<check>", methods=["PUT"])
    def put_gate(code: str, check: str):
        b = body()
        topics.set_gate_result(db(), me(), code, check, b.get("result", ""), b.get("justification", ""),
                               b.get("evidence"))
        return jsonify(cards.get_topic(db(), code))

    @route("/api/topics/<code>/scores/<criterion>", methods=["PUT"])
    def put_score(code: str, criterion: str):
        scoring.set_score(db(), me(), code, {**without(body(), "reason"), "criterion": criterion})
        return jsonify(cards.get_topic(db(), code))

    @route("/api/topics/<code>/scores/<criterion>/review", methods=["POST"])
    def review(code: str, criterion: str):
        scoring.review_score(db(), me(), code, criterion, bool(body().get("accept")))
        return jsonify(cards.get_topic(db(), code))

    @route("/api/reviews")
    def reviews():
        return jsonify(scoring.pending_reviews(db()))

    # ------------------------------------------------------------------ ranking, judgements, gap metrics
    @route("/api/rankings")
    def rankings():
        return jsonify(ranking.compute(db(), report=request.args.get("report") != "0"))

    def _decision() -> dict:
        return decision.decision(db(), (request.args.get("codes") or "").split(","))

    @route("/api/decision")
    def get_decision():
        return jsonify(_decision())

    @route("/api/decision/export")
    def export_decision():
        return Response(decision_page.render(_decision()), mimetype="text/html")

    @route("/api/rankings/snapshots")
    def snapshots():
        return jsonify(ranking.list_snapshots(db()))

    @route("/api/rankings/snapshots", methods=["POST"])
    def save_snapshot():
        return jsonify(ranking.save_snapshot(db(), me(), body().get("label")))

    @route("/api/comparisons", methods=["PUT"])
    def put_comparison():
        b = body()
        return jsonify(ranking.set_comparison(db(), me(), b.get("a", ""), b.get("b", ""), int(b.get("preference", 0)),
                                              b.get("note")))

    @route("/api/topics/<code>/gap-metrics", methods=["POST"])
    def topic_gap_metrics(code: str):
        b = body()
        return jsonify(gaps.refresh(db(), me(), topic=code, core=b.get("core"), method=b.get("method")))

    @route("/api/cells/<code>/gap-metrics", methods=["POST"])
    def cell_gap_metrics(code: str):
        b = body()
        return jsonify(gaps.refresh(db(), me(), cell=code, core=b.get("core"), method=b.get("method")))

    # ------------------------------------------------------------------ topic lenses and sources
    @route("/api/lenses")
    def get_lenses():
        return jsonify(lenses.list_lenses(db(), include_archived=request.args.get("archived") == "1"))

    @route("/api/lenses/<key>/items", methods=["POST"])
    def add_lens_item(key: str):
        b = body()
        code = lenses.add_lens_item(db(), me(), key, b.get("name", ""), description=b.get("description"),
                                    why_it_matters=b.get("why_it_matters"), examples=b.get("examples"),
                                    framing_hint=b.get("framing_hint"))
        return jsonify(lenses.get_lens_item(db(), code))

    @route("/api/lens-items/<code>")
    def get_lens_item(code: str):
        return jsonify(lenses.get_lens_item(db(), code))

    @route("/api/lens-items/<code>", methods=["PATCH"])
    def patch_lens_item(code: str):
        return jsonify(lenses.update_lens_item(db(), me(), code, **without(body(), "reason")))

    @route("/api/lens-items/<code>/papers", methods=["POST"])
    def link_lens_papers(code: str):
        b = body()
        return jsonify(lenses.link_item_papers(db(), me(), code, b.get("papers") or [], b.get("role", ""), b.get("note")))

    @route("/api/lens-items/<code>/papers", methods=["DELETE"])
    def unlink_lens_paper(code: str):
        b = body()
        return jsonify(lenses.unlink_item_paper(db(), me(), code, b.get("paper", ""), b.get("role", "")))

    @route("/api/sources")
    def get_sources():
        return jsonify(lenses.list_sources(db()))

    @route("/api/sources", methods=["POST"])
    def add_source():
        b = without(body(), "reason")
        code = lenses.add_source(db(), me(), b.get("kind", ""), b.get("title", ""), issuer=b.get("issuer"),
                                 year=int(b["year"]) if b.get("year") else None, url=b.get("url"), access=b.get("access"),
                                 note=b.get("note"))
        return jsonify(lenses.get_source(db(), code))

    @route("/api/sources/<code>")
    def get_source(code: str):
        return jsonify(lenses.get_source(db(), code))

    @route("/api/sources/<code>", methods=["PATCH"])
    def patch_source(code: str):
        return jsonify(lenses.update_source(db(), me(), code, **without(body(), "reason")))

    @route("/api/sources/<code>/links", methods=["POST"])
    def link_source(code: str):
        b = body()
        return jsonify(lenses.link_source(db(), me(), code, b.get("role", ""), item=b.get("item") or None,
                                          topic=b.get("topic") or None, note=b.get("note")))

    @route("/api/ideas/preview", methods=["POST"])
    def idea_preview():
        b = body()
        return jsonify(lenses.suggest_idea(db(), b.get("items") or [], outcome=b.get("outcome"), place=b.get("place"),
                                           cell=b.get("cell") or None))

    @route("/api/ideas/create", methods=["POST"])
    def idea_create():
        b = body()
        return jsonify(lenses.create_topic_from_idea(db(), me(), b.get("items") or [], b.get("title", ""),
                                                     outcome=b.get("outcome"), place=b.get("place"),
                                                     cell=b.get("cell") or None, pathogen=b.get("pathogen")))

    # ------------------------------------------------------------------ research design
    @route("/api/research/vocabulary")
    def research_vocabulary():
        from .research import evidence_map
        from .research import gap_types
        from .services import opportunities as O
        from .services import outputs as OUT
        from .services.profile import get_profile
        prof = get_profile(db())
        return jsonify(design=research_design.vocabulary(), sample_size=samplesize.methods_catalogue(),
                       appraisal=appraisal_tools.catalogue(), provinces=prof["regions"], region_label=prof["region_label"],
                       study_settings=evidence_map.STUDY_SETTINGS,
                       map_dimensions={**evidence_map.DIMENSIONS, "province": prof["region_label"]},
                       gap_types=gap_types.GAP_TYPES, output_kinds=OUT.KINDS, output_statuses=list(OUT.STATUSES),
                       opportunity_kinds=O.KINDS, opportunity_statuses=O.STATUSES)

    @route("/api/topics/<code>/framing")
    def get_framing(code: str):
        return jsonify(framing.get_framing(db(), code))

    @route("/api/topics/<code>/framing", methods=["PUT"])
    def put_framing(code: str):
        return jsonify(framing.set_framing(db(), me(), code, without(body(), "reason")))

    @route("/api/research/sample-size", methods=["POST"])
    def calc_sample_size():
        b = body()
        return jsonify(framing.calculate(b.get("method", ""), b.get("inputs") or {}, b.get("unit")))

    @route("/api/topics/<code>/sample-plan", methods=["PUT"])
    def put_sample_plan(code: str):
        b = body()
        return jsonify(framing.set_sample_plan(db(), me(), code, b.get("method", ""), b.get("inputs") or {}))

    @route("/api/topics/<code>/sample-plan", methods=["DELETE"])
    def delete_sample_plan(code: str):
        return jsonify(framing.clear_sample_plan(db(), me(), code))

    @route("/api/topics/<code>/field-scan")
    def get_field_scan(code: str):
        return jsonify(field.latest_scan(db(), code))

    @route("/api/topics/<code>/field-scan", methods=["POST"])
    def post_field_scan(code: str):
        b = body()
        return jsonify(field.run_scan(db(), me(), code, query=b.get("query"), years=int(b.get("years") or 5)))

    @route("/api/papers/<code>/extraction")
    def get_extraction(code: str):
        return jsonify(extraction.get_extraction(db(), code))

    @route("/api/papers/<code>/extraction", methods=["PUT"])
    def put_extraction(code: str):
        return jsonify(extraction.set_extraction(db(), me(), code, without(body(), "reason")))

    @route("/api/papers/<code>/appraisal", methods=["PUT"])
    def put_appraisal(code: str):
        b = body()
        return jsonify(extraction.set_appraisal(db(), me(), code, answers=b.get("answers"), tool=b.get("tool"),
                                                overall=b.get("overall") or None, reason=b.get("reason"),
                                                appraised_from=b.get("appraised_from") or None))

    @route("/api/extraction-status")
    def extraction_status():
        return jsonify(extraction.extraction_status(db()))

    @route("/api/evidence-map")
    def get_evidence_map():
        a = request.args
        return jsonify(extraction.evidence_map(db(), a.get("rows", "pathogen"), a.get("cols", "province"),
                                               topic=a.get("topic") or None, cell=a.get("cell") or None,
                                               text=a.get("text") or None,
                                               year_from=int(a["year_from"]) if a.get("year_from") else None))

    # ------------------------------------------------------------------ records
    @route("/api/decisions")
    def list_decisions():
        return jsonify(records.list_decisions(db()))

    @route("/api/decisions", methods=["POST"])
    def add_decision():
        b = body()
        code = records.add_decision(db(), me(), b.get("decision", ""), b.get("rationale"), b.get("decided_on"),
                                    b.get("topic"))
        return jsonify(code=code)

    @route("/api/decisions/<code>", methods=["PATCH"])
    def patch_decision(code: str):
        b = body()
        return jsonify(records.update_decision(db(), me(), code, decision=b.get("decision"), rationale=b.get("rationale"),
                                               decided_on=b.get("decided_on")))

    @route("/api/meetings/<int:meeting_id>", methods=["PATCH"])
    def patch_meeting(meeting_id: int):
        return jsonify(records.update_meeting(db(), me(), meeting_id, **without(body(), "reason")))

    @route("/api/questions")
    def list_questions():
        return jsonify(records.list_open_questions(db(), request.args.get("status") or None))

    @route("/api/questions", methods=["POST"])
    def add_question():
        b = body()
        return jsonify(id=records.add_open_question(db(), me(), b.get("question", ""), b.get("owner"),
                                                    b.get("status") or "open"))

    @route("/api/questions/<int:qid>", methods=["PATCH"])
    def patch_question(qid: int):
        b = body()
        return jsonify(records.update_open_question(db(), me(), qid, status=b.get("status"), owner=b.get("owner"),
                                                    question=b.get("question")))

    @route("/api/questions/<int:qid>/resolve", methods=["POST"])
    def resolve_question(qid: int):
        return jsonify(records.resolve_open_question(db(), me(), qid, body().get("answer", "")))

    @route("/api/meetings")
    def list_meetings():
        return jsonify(records.list_meetings(db()))

    @route("/api/meetings", methods=["POST"])
    def add_meeting():
        b = body()
        return jsonify(id=records.add_meeting(db(), me(), b.get("held_on", ""), b.get("title", ""), b.get("notes"),
                                              b.get("attendees"), b.get("action_items")))

    # ------------------------------------------------------------------ setup and profile
    @route("/api/setup")
    def get_setup():
        from .research import countries, packs
        from .services import profile as prof
        from .services import setup as setup_service
        conn = db()
        from . import config as cfg
        return jsonify(set_up=setup_service.is_set_up(conn), profile=prof.get_profile(conn), packs=packs.available(),
                       features={"data_page": cfg.PRIVATE_EDITION},
                       countries=countries.listing(), degrees=list(prof.DEGREES),
                       subnational={k: {"label": v["label"], "regions": v["regions"]}
                                    for k, v in countries.SUBNATIONAL.items()})

    @route("/api/setup", methods=["POST"])
    def post_setup():
        from .services import setup as setup_service
        b = body()
        budget = b.get("budget")
        try:
            budget = None if budget in (None, "") else float(budget)
        except (TypeError, ValueError):
            raise RuleViolation("The budget needs a number.") from None
        return jsonify(setup_service.set_up(db(), me(), profile=b.get("profile") or {}, budget=budget,
                                            openalex_email=b.get("openalex_email")))

    @route("/api/profile")
    def get_profile():
        from .services import profile as prof
        from .services import setup as setup_service
        return jsonify({**prof.get_profile(db()), "map": prof.field_info(db()),
                        "field_change_blockers": setup_service.field_change_blockers(db())})

    @route("/api/profile/field", methods=["POST"])
    def change_field():
        from .services import setup as setup_service
        return jsonify(setup_service.change_field(db(), me(), body().get("field_pack") or ""))

    @route("/api/profile", methods=["PUT"])
    def put_profile():
        from .services import profile as prof
        out = prof.save_profile(db(), me(), body().get("value") or {})
        return jsonify({**out, "map": prof.field_info(db())})

    # ------------------------------------------------------------------ settings
    @route("/api/settings")
    def get_settings():
        conn = db()
        from .services.seed import DEFAULT_SETTINGS
        return jsonify(overview=settings.get_settings_overview(conn),
                       values={**{k: DEFAULT_SETTINGS[k] for k in ("evidence_quality", "research_rules")},
                               **{k: v for k, v in settings.all_settings(conn).items() if k in EDITABLE_SETTINGS}},
                       defaults={k: DEFAULT_SETTINGS[k] for k in RANKING_SETTINGS + ("cost_bands",) if k in DEFAULT_SETTINGS},
                       weight_sets=settings.list_weight_sets(conn),
                       criteria=settings.get_criteria(conn, active_only=False),
                       gate_checks=settings.get_gate_checks(conn, active_only=False))

    @route("/api/settings/<key>", methods=["PUT"])
    def put_setting(key: str):
        if key not in EDITABLE_SETTINGS:
            raise RuleViolation(f"Setting {key!r} cannot be edited here.")
        settings.set_setting(db(), me(), key, body().get("value"))
        return jsonify(ok=True)

    @route("/api/weight-sets", methods=["POST"])
    def add_weight_set():
        b = body()
        ws_id = settings.create_weight_set(db(), me(), b.get("name") or "Weights", b.get("weights") or {},
                                           status=b.get("status") or "proposed", activate=True, note=b.get("note"))
        return jsonify(id=ws_id)

    @route("/api/criteria/<key>", methods=["PATCH"])
    def patch_criterion(key: str):
        return jsonify(settings.update_criterion(db(), me(), key, **without(body(), "reason")))

    @route("/api/gate-checks/<key>", methods=["PATCH"])
    def patch_gate_check(key: str):
        return jsonify(settings.update_gate_check(db(), me(), key, **without(body(), "reason")))

    # ------------------------------------------------------------------ data
    @route("/api/data/paths")
    def paths():
        t = app.config["THESIS_DIR"]
        hub_json = t / "data" / "hub_data.json"
        return jsonify(thesis=str(app.config["LIBRARY_DIR"]), hub_html=str(t / "Thesis Hub.html"), has_hub=hub_json.exists(),
                       papers=str(app.config["PAPERS_DIR"]),
                       exports=str(app.config["EXPORT_DIR"]), backups=str(app.config["BACKUP_DIR"]))

    @route("/api/data/backups")
    def list_backups():
        folder = app.config["BACKUP_DIR"]
        files = sorted(folder.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True) if folder.exists() else []
        return jsonify([{"name": p.name, "size": p.stat().st_size, "modified": p.stat().st_mtime} for p in files])

    @route("/api/data/backup", methods=["POST"])
    def make_backup():
        return jsonify(path=str(backup_database(db(), app.config["BACKUP_DIR"], body().get("label") or "manual")))

    @route("/api/data/export", methods=["POST"])
    def make_export():
        fmt = body().get("format", "json")
        fn: Callable[..., Any] = export_csv if fmt == "csv" else export_json
        return jsonify(path=str(fn(db(), app.config["EXPORT_DIR"])))

    @route("/api/data/backup-status")
    def backup_status():
        from . import config
        clone = app.config["BACKUP_DIR"] / "offsite"
        ready = (clone / ".git").exists()
        url = config.OFFSITE_URL or (routine.remote_url(clone) if ready else None)
        return jsonify(last=routine.last_status(app.config["BACKUP_DIR"]), task=config.BACKUP_TASK_NAME,
                       time=config.BACKUP_TIME, offsite_url=url, offsite_ready=ready)

    @route("/api/data/backup-routine", methods=["POST"])
    def run_backup_routine():
        backup_dir = app.config["BACKUP_DIR"]
        return jsonify(routine.run(app.config["DB_PATH"], backup_dir, backup_dir / "offsite"))

    @route("/api/data/hub", methods=["POST"])
    def rewrite_hub():
        return jsonify(export_hub(db(), app.config["THESIS_DIR"]))

    @route("/api/shutdown", methods=["POST"])
    def shutdown():
        callback = app.config.get("ON_SHUTDOWN")
        if callback:
            callback()
        return jsonify(ok=True)

    # ------------------------------------------------------------------ the built React app
    @route("/")
    @route("/<path:path>")
    def spa(path: str = ""):
        static = app.config["STATIC_DIR"]
        if static is None or path.startswith("api/"):
            return jsonify(error="Not found"), 404
        target = static / path
        if path and target.is_file() and static.resolve() in target.resolve().parents:
            return send_from_directory(static, path)
        return send_from_directory(static, "index.html")

    return app
