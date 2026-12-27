"""The MCP server (connector id "thesis-studio"): lets the research chat read and write the app's database.

    python -m thesis_studio.mcp_server          (stdio; started by the Claude desktop app)

Every tool goes through the same service layer as the desktop app, so the same rules hold, and every
write is recorded as actor "claude", channel "mcp", with the tool name and the source connector.
Claude cannot change weights, rubrics, gate rules or the budget, cannot delete anything, cannot score
"Your interest", and cannot overwrite a score the student has reviewed.

Nothing may be printed to stdout: it carries the MCP protocol. Logs go to data/logs/mcp.log.
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Iterator, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from . import __version__, config
from .dataio.backup import auto_backup
from .dataio.hub_import import import_hub, is_empty
from .db import connect, open_database
from .research import appraisal as appraisal_tools
from .research import design as research_design
from .research import evidence_map as evidence_map_vocab
from .research import samplesize
from .services import (audit, cards, extraction, field, framework, framing, gaps, lenses, records, scoring, searches,
                       settings, topics)
from .services import ranking as ranking_svc
from .services import evidence as evidence_svc
from .services import literature as literature_svc
from .services import opportunities as opportunities_svc
from .services import outputs as outputs_svc
from .services import profile as profile_svc
from .research import gap_types as gap_types_vocab
from .services import papers as paper_svc
from .services.common import Actor, StudioError
from .services.extraction import ExtractionIn
from .services.extraction import get_extraction as extraction_svc_get
from .services.extraction import set_appraisal as extraction_svc_appraise
from .services.extraction import set_extraction as extraction_svc_set
from .services import framing as framing_svc
from .services.framing import FramingIn
from .services.topics import HEALTH_ONLY, CostItemIn, TopicIn

log = logging.getLogger("thesis_studio.mcp")

GapType = Literal["evidence", "knowledge", "practical", "methodological", "empirical", "theoretical", "population"]
GAP_TYPE_HELP = ("Miles (2017): evidence (findings disagree), knowledge (not studied), practical (practice differs "
                 "from research), methodological (weak methods), empirical (not tested with data here), theoretical "
                 "(theory does not explain it), population (a group, place or period left out)")
# The tool schemas are the same for every student, so what only some fields have is marked where it stands.
CELL_HELP = f"A topic-map cell code, e.g. GI-I. {HEALTH_ONLY}"

NOT_SET_UP = f"""\
{config.APP_NAME} (connector thesis-studio) helps a student choose a thesis topic. This database is not set
up yet: ask the student to open the {config.APP_NAME} desktop app and answer the questions on the setup screen (subject,
degree, country). Until then the tools have nothing to work on.
"""

INSTRUCTIONS_TEMPLATE = """\
{app} (formerly Thesis Studio; the connector is still called thesis-studio) holds {student}'s thesis topic
research ({degree}{university}; supervisor {supervisor}). Field: {field}. Country: {country}.
Its desktop app shows {student} everything you write here, live.

Start each session with get_status, and read get_settings before scoring (it has the rubrics).

Method (agreed; follow it):
1. {map_name} first ({map_title}): rows are {rows_label}, columns are {columns_label}, and cells are coded
   row code, dash, column letter (get_framework lists them). Check each cell's importance or burden in
   {country}, research volume, sample or data sources and test costs, then set the cell status (verified,
   promising or dropped) with update_framework_cell, giving the reason.
1b. Topic lenses are the other ways into a topic: {lens_list}.
   get_lenses lists their items. Check items like cells: find evidence (papers, or non-paper sources such
   as a national plan or a dataset, recorded with add_source and link_source), then set the status with
   update_lens_item and a reason. Starter items say nothing that needs a source; never treat their text
   as evidence. Add missing items with add_lens_item.
2. A topic needs at least one promising anchor: a map cell or a lens item (add_topic refuses others).
   Strong topics often combine lenses, for example a cause x a group x a method: suggest_topic_idea drafts
   the title and research-question fields from chosen items; then add_topic with lens_items and
   frame_research_question.{skills_line} Avoid routine repeats of published studies with only a new
   place or year. Check biosafety: if a topic needs a containment level the student's lab does not have,
   use a data, modelling or survey route instead.
3. Log every search you run with log_search (tool, query, hits, relevant), and link the papers it found.
4. Add papers with add_papers (up to 50 per call). Duplicates are matched by DOI and PMID automatically.
   Set evidence_type correctly, put the connector in source_tool, and record the research gaps the paper
   itself states in stated_gaps, with the gap type when it is clear. Link papers to topics or cells with
   link_evidence and a role.
5. Feasibility gate: set each judged check with set_gate_result and a justification. The budget check is
   computed from set_cost_breakdown ({budget}). Unknown is never a pass.{finish_line}
6. Scores: propose_scores with a value from 0 to 5 in steps of 0.5, the rubric step it matches, a
   justification, and at least one supporting paper code. Never score "interest": only {student} does.
   A criterion with weight 0 needs no score.
   Before rating novelty 4 or higher, run and log a disconfirmation search (is_disconfirmation=true)
   looking for work that already does the topic. {Student} reviews your scores; once reviewed, new
   proposals are kept as suggestions.
7. You cannot change weights, rubrics, gate rules, the budget or the profile, and nothing is ever deleted.

Research design (a topic cannot be ranked until this is done). Assume {student} is new to research:
explain each choice in plain words, and never fill a field with a guess you have not said is a guess.
R1. Frame the question with frame_research_question: question type, population, setting, time frame,
    outcome and how it is measured (test with cut-off, or case definition), the measure to estimate, and
    for analytic questions the exposure, comparator and a hypothesis. Then the design, unit and sampling.
    get_research_guide lists the choices and which designs and measures fit which question (it includes
    laboratory and field experiments, computational analysis and method development). The answer says
    whether the design can answer that type of question ("fits", "caution", "not_checked", "does_not_fit",
    "incomplete") and why; fix errors rather than arguing with them, and explain cautions. Only the menu
    choices are judged: "fits" never means the wording is right, so read it yourself and say what is unclear.
R2. Primary-data designs need a sample size: calculate_sample_size with a method that suits the question,
    inputs taken from published studies (cite them), and save=true to store it on the topic. Cost items
    can then be charged per sample or per cluster (scales_with in set_cost_breakdown), so the cost and the
    budget check follow the sample size.
R3. Extract each paper you rely on with extract_paper (design, place, host, organism, test, counts,
    estimate with its interval) and answer the appraisal checklist items. Say whether you read the full
    text or only the abstract (extracted_from, appraised_from). The overall risk-of-bias judgement is
    {student}'s; the app suggests one from your answers. Papers at high risk of bias count less in
    confidence.
R4. get_evidence_map shows extracted studies in a grid (for example organism x {region_label_lower}); empty
    cells are candidate gaps, but only as good as the library: say how many papers in scope are not
    extracted.
R5. scan_field shows who works on a topic (groups in {country}, researchers abroad, the newest papers from
    {country}). Use it for supervisor and career fit and to check nobody has just published the same study.

7b. Opportunities: record funding, scholarships, conferences and calls you find with add_opportunity (link
   and deadline from the provider's own page) and link them to topics. Secured funding linked to a topic
   raises its budget ceiling, but only the student marks funding secured. Draft each topic's outputs plan
   (papers, dataset, conference, policy brief) with set_outputs_plan; label gap types with
   classify_research_gap.

8. Gap metrics: give each topic an OpenAlex query with refresh_gap_metrics (title/abstract search; use
   AND/OR and quotes). The novelty signal it returns checks your novelty score; explain or fix a gap of 2+.
   A search that finds nothing gives no signal ("No score yet") and disconfirms nothing: check the spelling or
   use wider words, and never read it as a gap.
8b. Literature from several sources: search_literature searches Europe PMC, PubMed, Crossref and OpenAlex at
   once (logged automatically; add=true puts the records in the library as staged, unread). A novelty verdict
   from one source is not evidence: before rating novelty 4 or higher, run check_novelty on the topic's query
   and report every disagreement flag. If other sources contradict the OpenAlex signal, mark it with
   dispute_novelty_signal and the reason. Consensus, Elicit and Wiley cannot be queried by the app: search them
   in the chat, add what you find with add_papers (source_tool naming the source), and log the search.
9. Ranking: get_rankings (robust order: chance of staying in the top 3, or in first place when two or three
   topics are ranked, over 10,000 simulated weightings and score errors, with confidence), run_sensitivity
   (what single change would move a topic) and get_final_three (safe, ambitious, balanced, with strongest
   points, risks and questions for {the_supervisor}). With exactly three finalists nothing was chosen: they are
   first, second and third, so never call them the best three. Only topics whose scores {student} has reviewed
   can reach the final three; head-to-head judgements of the finalists are made in the app.
   get_rankings also lists 'provisional' topics: held back only by open items (gate checks undecided, question
   not framed, criteria unscored), with their score over the criteria scored so far and the range the full
   score could reach. Present them as interim; they never become finalists. Over a provisional budget the
   budget check is unknown, not fail.

Codes: topics T-001, papers P-0001, research gaps G-0001, searches S-001, decisions D-001, lens items
such as CR-03, map cells such as {example_cell}.
"""


# For a field pack with no map, lenses, method check or sample size (profile["plain"]).
PLAIN_INSTRUCTIONS = """\
{app} (formerly Thesis Studio; the connector is still called thesis-studio) holds {student}'s thesis topic
research ({degree}{university}; supervisor {supervisor}). Field: {field}. Country: {country}.
Its desktop app shows {student} everything you write here, live.

Start each session with get_status, and read get_settings before scoring (it has the rubrics).

The app does not check the research method for this subject. Whenever you talk about how a topic would be done, tell
{student}: "{method_note}" You may explain choices in plain words, but never say or suggest that the app has
approved a method. Some tools refuse for this subject: do not try them again, pass on what they say.

The subject can be anything from software to law, history or teaching. Use the words and the kinds of evidence of
{student}'s own subject, ask when you do not know them, and never assume that the work needs an experiment, a
survey or numbers. Assume {student} is new to research and explain each choice in plain words.

How to work (agreed; follow it):
1. Topics: add_topic with a title and a research question in plain words.{skills_line} Avoid routine repeats of
   published work with only a new place or year.
2. Log every search you run with log_search (tool, query, hits, relevant), and link the papers it found.
3. Add papers with add_papers (up to 50 per call). Duplicates are matched by DOI automatically. Set evidence_type
   correctly, put the connector in source_tool, and record the research gaps the paper itself states in
   stated_gaps. Link papers to topics with link_evidence and a role. Record a source that is not a paper (a data
   set, a report, an archive, a law) with add_source and link_source.
4. Feasibility checks: set each judged check with set_gate_result and a justification. The budget check is computed
   from set_cost_breakdown ({budget}). Unknown is never a pass.{finish_line}
5. Scores: propose_scores with a value from 0 to 5 in steps of 0.5, the rubric step it matches, a justification,
   and at least one supporting paper code. Never score "interest": only {student} does. A criterion with weight 0
   needs no score. Before rating novelty 4 or
   higher, run and log a disconfirmation search (is_disconfirmation=true) looking for work that already does the
   topic. {Student} reviews your scores; once reviewed, new proposals are kept as suggestions.
6. You cannot change weights, rubrics, checks, the budget or the profile, and nothing is ever deleted.
7. Literature: search_literature and check_novelty use OpenAlex and Crossref for this subject. They miss many books,
   theses and papers in some subjects, so also use the databases {student}'s library gives, log those searches, and
   never call a topic new because one search found nothing. refresh_gap_metrics gives publication counts for a
   topic's OpenAlex query (use AND/OR and quotes): counts to look at, not a score. Consensus, Elicit and Wiley cannot
   be queried by the app: search them in the chat and add what you find with add_papers.
8. scan_field shows who works on a topic (groups in {country}, researchers abroad, the newest papers from
   {country}). Use it for supervisor and career fit and to check nobody has just published the same study.
9. Opportunities: record funding, scholarships, conferences and calls you find with add_opportunity (link and
   deadline from the provider's own page) and link them to topics. Secured funding linked to a topic raises its
   budget ceiling, but only the student marks funding secured. Draft each topic's outputs plan with set_outputs_plan.
10. Ranking: get_rankings (chance of staying in the top 3, or in first place when two or three topics are ranked,
   over 10,000 simulated weightings and score errors, with confidence), run_sensitivity (what single change would
   move a topic) and get_final_three (safe, ambitious, balanced, with strongest points, risks and questions for
   {the_supervisor}). With exactly three finalists nothing was chosen: they are first, second and third, so never
   call them the best three. Only topics whose scores {student} has reviewed can reach the final three; head-to-head
   judgements of the finalists are made in the app. 'provisional' topics are held back only by open items: present
   them as interim. No ranking says that a method is sound.

Codes: topics T-001, papers P-0001, research gaps G-0001, searches S-001, decisions D-001.
"""


def instructions(db_path: str | Path) -> str:
    """The connector's instructions, worded for the student in the database's profile."""
    from .services.framework import get_framework
    from .services.lenses import list_lenses
    from .services.profile import METHOD_NOT_CHECKED, field_info, get_profile, money
    from .services.settings import budget as get_budget
    from .services.setup import is_set_up
    conn = open_database(db_path)
    try:
        if not is_set_up(conn):
            return NOT_SET_UP
        p, m, b = get_profile(conn), field_info(conn), get_budget(conn)
        lenses = list_lenses(conn)["lenses"]
        cells = get_framework(conn)["cells"]
        amount = ("no budget limit applies, so this check is left out of the gate; still record the costs"
                  if not b["applies"] else
                  f"budget {money(p, b['amount_pkr'])}{', provisional' if b['provisional'] else ''}"
                  if b["amount_pkr"] is not None else
                  "no budget is set yet, so cost is not checked and does not hold a topic back; still record the costs")
        words = {
            "app": config.APP_NAME, "student": p["student"] or "the student", "Student": p["student"] or "The student",
            "supervisor": p["supervisor"] or "not named yet", "the_supervisor": p["supervisor"] or "the supervisor",
            "finish_line": (" The time check is worked out from\n   the student's finish date and the topic's "
                            "duration_months: give duration_months for every topic." if p["finish_by"] else "")}
        if p["plain"]:
            return PLAIN_INSTRUCTIONS.format(
                **words, degree=p["studies"] or "thesis",
                university=f", {p['university']}" if p["university"] and p["university"] not in p["programme"] else "",
                field=p["programme"] or m["label"],
                country=p.get("country_name") or "not set", method_note=METHOD_NOT_CHECKED, budget=amount,
                skills_line=(f" Prefer topics that use the student's skills ({p['skills']})." if p["skills"] else ""))
        return INSTRUCTIONS_TEMPLATE.format(
            **words, degree=p["studies"] or "degree",
            university=f", {p['university']}" if p["university"] and p["university"] not in p["programme"] else "",
            field=m["label"] or "not chosen",
            country=p.get("country_name") or "not set", map_name=m["name"], map_title=m["title"] or "",
            rows_label=(m["rows_label"] or "rows").lower(), columns_label=(m["columns_label"] or "columns").lower(),
            lens_list=", ".join(f"{x['label'].lower()} ({x['prefix']})" for x in lenses) or "none yet",
            skills_line=(f" Prefer topics that use the student's skills ({p['skills']})." if p["skills"] else ""),
            budget=amount, region_label_lower=(p["region_label"] or "region").lower(),
            example_cell=cells[0]["code"] if cells else "GI-I")
    finally:
        conn.close()

class PaperArg(BaseModel):
    """Argument shape for add_papers. Deliberately loose: each paper is checked on its own by the
    service, so one bad paper is reported without rejecting the rest of the batch."""

    model_config = ConfigDict(extra="allow")
    title: str
    doi: str | None = None
    pmid: str | None = None
    pmcid: str | None = None
    openalex_id: str | None = None
    authors: str | None = None
    year: int | None = None
    journal: str | None = None
    country: str | None = Field(default=None, description="Where the study was done")
    study_design: str | None = None
    sample_size: str | int | None = Field(default=None, description="How many people, records or texts (in health and biology, samples) were studied")
    host_species: str | None = Field(default=None, description=HEALTH_ONLY)
    key_findings: str | None = None
    abstract: str | None = None
    url: str | None = None
    evidence_type: str = Field(default="primary", description="systematic_review, review, primary, preprint or grey")
    source_tool: str | None = Field(default=None, description="The connector that found it: OpenAlex, Consensus, ...")
    citation_key: str | None = None
    tags: list[str] = Field(default_factory=list)
    stated_gaps: list[str] = Field(default_factory=list, description=
        "Research gaps the paper itself names; start one with its type in brackets when clear, e.g. "
        "'[population] No data from rural areas'")
    force_new: bool = Field(default=False, description="Add even though a near-identical title exists")


class ScoreArg(BaseModel):
    """Argument shape for propose_scores; each score is validated on its own by the service."""

    model_config = ConfigDict(extra="allow")
    criterion: str = Field(description="Criterion key from get_settings, e.g. novelty")
    value: float = Field(description="0 to 5 in steps of 0.5")
    rubric_anchor: int | None = Field(default=None, description="The rubric step (0-5) the score matches")
    justification: str
    evidence: list[str] = Field(default_factory=list, description="Paper codes, at least one")


READ = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False)
ROLE = Literal["supports_need", "names_gap", "prior_work", "method", "against", "context"]
PAPER_SUMMARY_FIELDS = ("code", "title", "authors", "year", "journal", "country", "study_design", "sample_size",
                        "host_species", "evidence_type", "doi", "pmid", "source_tool", "tags", "key_findings", "staged")


def build_server(db_path: str | Path) -> MCPServer:
    server = MCPServer(name="thesis-studio", title=config.APP_NAME, version=__version__,
                       instructions=instructions(db_path))

    @contextmanager
    def session(guided: bool = False) -> Iterator[Any]:
        """guided: the tool belongs to the map, the lenses or the method check, which not every field has."""
        conn = connect(db_path)
        try:
            if guided:
                profile_svc.refuse_plain(conn)
            yield conn
        except StudioError as e:
            raise ToolError(str(e)) from None
        finally:
            conn.close()

    def claude(tool: str, source: str | None = None, reason: str | None = None) -> Actor:
        return Actor("claude", "mcp", tool=tool, source=source, reason=reason)

    # ------------------------------------------------------------------ orientation
    @server.tool(annotations=READ)
    def get_status() -> dict[str, Any]:
        """Start here. Current phase and next step, counts, topic-map progress, the leading topics,
        and what is waiting for the student (scores to review, unscored criteria, open gate checks)."""
        with session() as conn:
            return cards.get_status(conn)

    @server.tool(annotations=READ)
    def get_settings() -> dict[str, Any]:
        """The rules topics are judged by: criteria with weights and 0-5 rubrics (who may score each),
        gate checks, budget and cost bands, topic rules. Read-only for Claude."""
        with session() as conn:
            o = settings.get_settings_overview(conn)
            weights = o["weights"]["weights"]
            return {
                "weights": {"name": o["weights"]["name"], "status": o["weights"]["status"], "weights": weights},
                "criteria": [{"key": c["key"], "label": c["label"], "description": c["description"],
                              "weight": weights.get(c["key"], 0), "scored_by": c["scored_by"],
                              "minimum": c["floor"], "rubric": c["rubric"]} for c in o["criteria"]],
                "gate_checks": [{"key": g["key"], "label": g["label"], "mode": g["mode"]} for g in o["gate_checks"]],
                "budget": o["budget"], "cost_bands": o["cost_bands"], "topic_rules": o["topic_rules"],
                "evidence_roles": evidence_svc.ROLES,
            }

    # ------------------------------------------------------------------ disease map
    @server.tool(annotations=READ)
    def get_framework() -> dict[str, Any]:
        """Health and biology fields only.
        The disease map: every cell (code, tier, body system, example diseases, status, paper and topic
        counts, short notes). Use the cell codes with the other tools."""
        with session(guided=True) as conn:
            fw = framework.get_framework(conn)
            cells = [{"code": c["code"], "tier": c["tier_key"], "system": c["system_name"], "examples": c["examples"],
                      "status": c["status"], "papers": c["paper_count"], "topics": c["topic_count"],
                      "summary": c["summary"]} for c in fw["cells"]]
            return {"tiers": [{"key": t["key"], "label": t["label"], "definition": t["definition"]} for t in fw["tiers"]],
                    "cells": cells, "status_counts": fw["status_counts"]}

    @server.tool(annotations=READ)
    def get_cell(cell: str) -> dict[str, Any]:
        """Health and biology fields only.
        One map cell in full: evidence notes, linked papers, topics and searches."""
        with session(guided=True) as conn:
            c = framework.get_cell(conn, cell)
            c["evidence"] = evidence_svc.evidence_for(conn, cell_id=c["id"])
            c["topics"] = cards.list_topics(conn, cell=c["code"])
            c["searches"] = searches.list_searches(conn, cell=c["code"], limit=50)
            return c

    @server.tool(annotations=WRITE)
    def update_framework_cell(
        cell: str,
        reason: str = Field(description="Why: what the evidence showed. Required when the status changes."),
        status: Literal["to_verify", "verified", "promising", "dropped"] | None = None,
        examples: str | None = None,
        burden_note: str | None = Field(default=None, description="Importance or burden in the student's country"),
        research_volume_note: str | None = Field(default=None, description="How much is published, globally and from the student's country"),
        sample_sources_note: str | None = Field(default=None, description="Where samples or data come from"),
        test_cost_note: str | None = Field(default=None, description="Which tests, where, at what cost"),
        summary: str | None = None,
        source: str | None = Field(default=None, description="Connector or source behind the change"),
    ) -> dict[str, Any]:
        """Health and biology fields only.
        Set a cell's status (verified = checked; promising = checked and chosen for topics; dropped =
        rejected) and/or its evidence notes. Only the fields you pass change."""
        with session(guided=True) as conn:
            fields = {k: v for k, v in {"status": status, "examples": examples, "burden_note": burden_note,
                                        "research_volume_note": research_volume_note,
                                        "sample_sources_note": sample_sources_note, "test_cost_note": test_cost_note,
                                        "summary": summary}.items() if v is not None}
            c = framework.update_cell(conn, claude("update_framework_cell", source, reason), cell, **fields)
            return {"code": c["code"], "status": c["status"], "updated": sorted(fields)}

    # ------------------------------------------------------------------ papers and evidence
    @server.tool(annotations=WRITE)
    def add_papers(papers: list[PaperArg] = Field(min_length=1, max_length=50, description="1 to 50 papers")) -> dict[str, Any]:
        """Add papers to the library. Each result says created, merged (filled in blanks of an existing
        paper), unchanged, possible_duplicate (near-identical title: not added; resend with force_new=true
        if it really is different), conflict or error. stated_gaps records the research gaps the paper names."""
        with session() as conn:
            results = paper_svc.add_papers(conn, claude("add_papers"), [p.model_dump(exclude_unset=True) for p in papers])
            counts: dict[str, int] = {}
            for r in results:
                counts[r["status"]] = counts.get(r["status"], 0) + 1
            return {"counts": counts, "results": results}

    @server.tool(annotations=READ)
    def find_papers(
        text: str | None = Field(default=None, description="Words to find in title, abstract, findings, authors, journal"),
        doi: str | None = None,
        pmid: str | None = None,
        topic: str | None = Field(default=None, description="Papers linked to this topic code"),
        cell: str | None = Field(default=None, description=f"Papers linked to this cell. {CELL_HELP}"),
        tag: str | None = None,
        year_from: int | None = None,
        limit: int = Field(default=20, ge=1, le=100),
        include_abstract: bool = False,
        staged: Literal["read", "staged", "both"] = Field(default="both", description=
            "'read': the library proper; 'staged': records a bulk search added that nobody has read yet; 'both'"),
    ) -> dict[str, Any]:
        """Search the library. Check here before adding a paper you are unsure about."""
        with session() as conn:
            rows = paper_svc.find_papers(conn, text=text, doi=doi, pmid=pmid, topic=topic, cell=cell, tag=tag,
                                      year_from=year_from, limit=limit,
                                      staged={"read": False, "staged": True, "both": None}[staged])
            fields = PAPER_SUMMARY_FIELDS + (("abstract",) if include_abstract else ())
            return {"count": len(rows), "papers": [{k: r.get(k) for k in fields} for r in rows]}

    @server.tool(annotations=READ)
    def get_paper(paper: str) -> dict[str, Any]:
        """One paper in full: fields, the gaps it names, what it is linked to, and the searches that found it."""
        with session() as conn:
            p = paper_svc.get_paper(conn, paper)
            p.pop("id", None)
            return p

    @server.tool(annotations=WRITE)
    def add_research_gap(paper: str, gap: str, quote: str | None = Field(
            default=None, description="The paper's own words, if available"),
            gap_type: GapType | None = Field(default=None, description=GAP_TYPE_HELP)) -> dict[str, Any]:
        """Record a research gap that a paper itself states. Returns the gap code (G-0001) for link_evidence."""
        with session() as conn:
            return {"code": paper_svc.add_gap(conn, claude("add_research_gap"), paper, gap, quote, gap_type)}

    @server.tool(annotations=WRITE)
    def classify_research_gap(gap: str = Field(description="Gap code, e.g. G-0003"),
                              gap_type: GapType | None = Field(default=None, description=GAP_TYPE_HELP)) -> dict[str, Any]:
        """Label (or clear, with null) the type of a stated research gap."""
        with session() as conn:
            return paper_svc.set_gap_type(conn, claude("classify_research_gap"), gap, gap_type)

    @server.tool(annotations=READ)
    def list_opportunities(topic: str | None = None, include_archived: bool = False) -> list[dict[str, Any]]:
        """Funding, scholarships, conferences, calls for papers, training and collaborations in the register,
        soonest deadline first, with days left and linked topics. Amounts are in the profile's currency."""
        with session() as conn:
            return [{k: o[k] for k in ("code", "kind", "title", "provider", "url", "amount_pkr", "deadline", "days_left",
                                       "status", "eligibility", "notes", "topics")}
                    for o in opportunities_svc.list_opportunities(conn, topic=topic, include_archived=include_archived)]

    @server.tool(annotations=WRITE)
    def add_opportunity(
            title: str, url: str = Field(description="Where the student can check it (required)"),
            kind: Literal["funding", "scholarship", "conference", "call_for_papers", "training", "collaboration",
                          "equipment_access", "other"] = "funding",
            provider: str | None = None,
            amount: float | None = Field(default=None, description="Amount in the profile's currency, if stated"),
            deadline: str | None = Field(default=None, description="YYYY-MM-DD"),
            eligibility: str | None = None, notes: str | None = None,
            topics: list[str] = Field(default_factory=list, description="Topic codes it could support"),
            source: str | None = None) -> dict[str, Any]:
        """Add an opportunity you found (status 'watching'). Give the link and check the deadline and eligibility
        on the provider's own page; never guess an amount or a date. Only the student marks one secured."""
        with session() as conn:
            code = opportunities_svc.add_opportunity(
                conn, claude("add_opportunity", source=source),
                {"title": title, "url": url, "kind": kind, "provider": provider, "amount_pkr": amount,
                 "deadline": deadline, "eligibility": eligibility, "notes": notes}, topics=topics)
            return {"code": code}

    @server.tool(annotations=WRITE)
    def update_opportunity(code: str, changes: dict[str, Any] = Field(description=
                               "Any of: kind, title, provider, url, amount_pkr, deadline (YYYY-MM-DD), status "
                               "(watching, preparing, submitted), eligibility, notes"),
                           link_topics: list[str] = Field(default_factory=list,
                                                          description="Topic codes to link it to")) -> dict[str, Any]:
        """Change an opportunity or link it to more topics. Secured, unsuccessful and closed are the student's call."""
        with session() as conn:
            actor = claude("update_opportunity")
            out = opportunities_svc.update_opportunity(conn, actor, code, changes) if changes else None
            for t in link_topics:
                out = opportunities_svc.link_topic(conn, actor, code, t)
            return out or opportunities_svc.update_opportunity(conn, actor, code, {})

    @server.tool(annotations=WRITE)
    def set_outputs_plan(topic: str, outputs: list[dict[str, Any]] = Field(description=
                             "Each: kind (paper, review, conference, poster, dataset, code, protocol, policy_brief, "
                             "thesis_chapter, other), title, target (journal, venue or audience), due, status "
                             "(planned, drafting, submitted, accepted, published, dropped), notes")) -> list[dict[str, Any]]:
        """Replace a topic's outputs plan: what it should produce beyond the thesis. Keep it realistic for one
        student; it appears in the final-three report."""
        with session() as conn:
            return outputs_svc.set_outputs(conn, claude("set_outputs_plan"), topic, outputs)

    @server.tool(annotations=WRITE)
    def link_evidence(
        papers: list[str] = Field(min_length=1, description="Paper codes, e.g. ['P-0001']"),
        role: ROLE = Field(description="supports_need: shows the problem matters; names_gap: the paper names the gap "
                                       "the topic fills; prior_work: already does something close (threatens "
                                       "novelty); method: method precedent; against: evidence against importance "
                                       "or feasibility; context: background"),
        topic: str | None = None,
        cell: str | None = Field(default=None, description=CELL_HELP),
        gap: str | None = Field(default=None, description="Gap code (G-0001) when role is names_gap"),
        note: str | None = None,
    ) -> dict[str, Any]:
        """Link papers to one topic (or, in health and biology fields, one map cell), saying how they bear on it."""
        with session() as conn:
            return {"results": evidence_svc.link_evidence(conn, claude("link_evidence"), list(papers), role,
                                                      topic=topic, cell=cell, gap=gap, note=note)}

    # ------------------------------------------------------------------ searches
    @server.tool(annotations=WRITE)
    def log_search(
        tool: str = Field(description="Where you searched: OpenAlex, Crossref, Consensus, Elicit, Wiley, "
                                      "Perplexity...; in health and biology also PubMed, medRxiv, Clinical Trials"),
        query: str = Field(description="The exact query"),
        hits: int | None = Field(default=None, ge=0),
        relevant: int | None = Field(default=None, ge=0),
        purpose: str | None = Field(default=None, description="What the search was for"),
        filters: str | None = None,
        notes: str | None = None,
        topic: str | None = None,
        cell: str | None = Field(default=None, description=CELL_HELP),
        is_disconfirmation: bool = Field(default=False, description="True when looking for work that would kill the topic's novelty "
                                         "(not counted when hits is 0)"),
        result_papers: list[str] = Field(default_factory=list, description="Codes of library papers this search found"),
        searched_on: str | None = Field(default=None, description="YYYY-MM-DD; defaults to today"),
    ) -> dict[str, Any]:
        """Record a search you ran. Every search gets logged, with hits and how many were relevant."""
        with session() as conn:
            code = searches.log_search(conn, claude("log_search", source=tool), {
                "tool": tool, "query": query, "hits": hits, "relevant": relevant, "purpose": purpose,
                "filters": filters, "notes": notes, "topic": topic, "cell": cell,
                "is_disconfirmation": is_disconfirmation, "result_papers": result_papers, "searched_on": searched_on})
            return {"code": code}

    # ------------------------------------------------------------------ topics
    @server.tool(annotations=WRITE)
    def add_topic(topic: TopicIn, source: str | None = None) -> dict[str, Any]:
        """Create a topic. In health and biology fields it needs a promising map cell or lens item. Costs are in the
        profile's currency. Returns the topic code."""
        with session() as conn:
            code = topics.add_topic(conn, claude("add_topic", source), topic)
            return {"code": code}

    @server.tool(annotations=WRITE)
    def update_topic(
        topic: str,
        changes: dict[str, Any] = Field(description=(
            "Fields to change: title, research_question, objectives, methods_summary, duration_months, "
            "external_dependency, cost_low_pkr, cost_high_pkr, openalex_queries ({core, method}), notes, "
            "variant_of, status (idea|candidate|dropped), route (data|field|mixed, or lab in health and biology), "
            "sample_availability (easy|moderate|hard: how easy the data or sources are to get), sample_source (where "
            "they come from). Health and biology fields only: pathogen, host_species, study_design, "
            "ai_gis_component, sample_cost_pkr, sample_size_needed, cell")),
        reason: str | None = Field(default=None, description="Required when dropping a topic (in health and biology "
                                                               "fields also when changing its cell)"),
    ) -> dict[str, Any]:
        """Edit a topic. Claude may set status to idea, candidate or dropped only."""
        with session() as conn:
            t = topics.update_topic(conn, claude("update_topic", reason=reason), topic, changes)
            return {"code": t["code"], "status": t["status"], "changed": sorted(changes)}

    @server.tool(annotations=WRITE)
    def set_cost_breakdown(topic: str, items: list[CostItemIn], source: str | None = None) -> dict[str, Any]:
        """Replace the topic's cost breakdown (in the profile's currency). Each item: category (travel, consumables,
        equipment, software, publication, ethics, other; in health and biology also samples, tests), description,
        quantity, unit_cost_low_pkr,
        unit_cost_high_pkr, source, is_quote. The budget gate check is computed from the total; it is null
        when there is no budget to check against."""
        with session() as conn:
            t = topics.get_topic_row(conn, topic)
            cost = topics.set_cost_breakdown(conn, claude("set_cost_breakdown", source), t["code"], list(items))
            gate = topics.gate_status(conn, topics.get_topic_row(conn, topic))
            budget_check = next((c for c in gate["checks"] if c["key"] == "budget"), None)
            return {"low_pkr": cost["low_pkr"], "high_pkr": cost["high_pkr"], "band": cost["band"],
                    "budget_check": budget_check and {"result": budget_check["result"],
                                                      "why": budget_check["justification"]}}

    @server.tool(annotations=READ)
    def get_topic(topic: str) -> dict[str, Any]:
        """One topic in full: the card, cost, gate checks, scores (with who scored, status and any pending
        suggestion), linked evidence, searches."""
        with session() as conn:
            return cards.get_topic(conn, topic)

    @server.tool(annotations=READ)
    def list_topics(
        status: Literal["idea", "candidate", "shortlisted", "finalist", "chosen", "dropped"] | None = None,
        cell: str | None = Field(default=None, description=CELL_HELP),
        tier: Literal["severe", "intermediate", "low"] | None = Field(default=None, description=f"A map column. {HEALTH_ONLY}"),
        gate: Literal["pass", "pending", "fail"] | None = None,
        text: str | None = None,
        lens_item: str | None = Field(default=None, description=f"Only topics using this lens item, e.g. CR-01. {HEALTH_ONLY}"),
    ) -> dict[str, Any]:
        """Topics in compact form, sorted by weighted score (unscored last)."""
        with session() as conn:
            rows = cards.list_topics(conn, status=status, cell=cell, tier=tier, gate=gate, text=text, lens_item=lens_item)
            return {"count": len(rows), "topics": rows}

    @server.tool(annotations=WRITE)
    def set_gate_result(
        topic: str,
        check: str = Field(description="Gate check key from get_settings, e.g. ethics, timeline"),
        result: Literal["pass", "fail", "unknown"] = Field(description="Unknown is never treated as a pass"),
        justification: str = Field(min_length=1),
        evidence: str | None = Field(default=None, description="A paper code, a price list, a source"),
    ) -> dict[str, Any]:
        """Record one feasibility gate check for a topic. The budget check is computed and cannot be set."""
        with session() as conn:
            g = topics.set_gate_result(conn, claude("set_gate_result"), topic, check, result, justification, evidence)
            return {"overall": g["overall"], "checks": {c["key"]: c["result"] for c in g["checks"]}}

    @server.tool(annotations=WRITE)
    def propose_scores(topic: str, scores: list[ScoreArg] = Field(min_length=1)) -> dict[str, Any]:
        """Propose scores for one topic. Each: criterion key, value 0-5 in steps of 0.5, rubric_anchor (the
        rubric step it matches), justification, evidence (at least one paper code). Not for "interest".
        Results say unreviewed (counts now), suggested (The student's reviewed score stands) or error."""
        with session() as conn:
            return {"results": scoring.propose_scores(conn, claude("propose_scores"), topic,
                                                      [s.model_dump(exclude_unset=True) for s in scores])}

    @server.tool(annotations=READ)
    def get_rankings() -> dict[str, Any]:
        """The robust ranking: for each rankable topic its weighted score, expected score, its chance over 10,000
        simulated weightings and score errors, its likely rank range, and its confidence. 'chance_of' says what the
        chance is of: staying in the top 3, or in first place when two or three topics are ranked (all of them are
        always in the top 3). With one ranked topic there is no chance to give.
        'provisional' lists topics held back only by open items (gate checks undecided,
        criteria unscored, or in health and biology fields the question not framed): their score over the criteria
        scored so far, renormalised,
        and the range the full score could reach, with what still blocks them. They are an interim view and
        never reach the finalists or the final three. 'not_ranked' lists topics with a real failure."""
        with session() as conn:
            r = ranking_svc.compute(conn, report=False)
            return {
                "weights": r["weight_set"],
                "chance_of": ranking_svc.place(r) if len(r["ranked"]) > 1 else None,
                "ranked": [{"position": x["position"], "code": x["code"], "title": x["title"],
                            "point_score": round(x["point_score"], 1), "expected_score": round(x["expected_score"], 1),
                            "chance": None if x["p_top"] is None else round(x["p_top"], 3),
                            "likely_rank": f"{x['rank_p05']}-{x['rank_p95']}",
                            "confidence": x["confidence"]["label"], "unreviewed": x["unreviewed"],
                            "novelty_flag": x["novelty_flag"]} for x in r["ranked"]],
                "provisional": [{"position": x["position"], "code": x["code"], "title": x["title"], "provisional": True,
                                 "blocking": x["blocking"],
                                 "point_score": None if x["point_score"] is None else round(x["point_score"], 1),
                                 "score_range": [round(v, 1) for v in x["score_range"]],
                                 "out_of_5": None if x["point_score"] is None else round(x["point_score"] / 20, 2),
                                 "range_out_of_5": [round(v / 20, 2) for v in x["score_range"]],
                                 "unscored": x["unscored"], "confidence": x["confidence"]["label"]}
                                for x in r.get("provisional", [])],
                "not_ranked": [{"code": x["code"], "title": x["title"], "why": x["reasons"]} for x in r["not_ranked"]],
                "finalists": r["finalists"],
            }

    @server.tool(annotations=READ)
    def run_sensitivity(topic: str | None = Field(default=None, description="Limit to one topic code")) -> dict[str, Any]:
        """What would change the ranking: for each rankable topic, the single weight or score change that
        would move it into or out of the top 3, or of first place when two or three topics are ranked ('chance_of'
        says which), with the simulation settings and confidence behind it."""
        with session() as conn:
            r = ranking_svc.compute(conn, report=False)
            rows = [x for x in r["ranked"] if topic is None or x["code"] == topic.strip().upper()]
            return {
                "settings": r["params"],
                "chance_of": ranking_svc.place(r) if len(r["ranked"]) > 1 else None,
                "topics": [{"code": x["code"], "chance": None if x["p_top"] is None else round(x["p_top"], 3),
                            "chance_first": None if x["p_first"] is None else round(x["p_first"], 3),
                            "score_range_90": [round(x["score_p05"], 1), round(x["score_p95"], 1)],
                            "confidence": {k: {"level": v["level"], "why": v["reasons"]}
                                           for k, v in x["confidence"]["by_criterion"].items()},
                            "what_would_change_it": [ranking_svc.tip_text(t, r) for t in r["tipping"].get(x["code"], [])]}
                           for x in rows],
            }

    @server.tool(annotations=READ)
    def get_final_three() -> dict[str, Any]:
        """The final three topics, highest combined score first, each with where it stands, its strongest points ('why'),
        risks, cost, key papers, what would change it, and questions for the supervisor. With four or more finalists
        they are a choice: safe, ambitious, balanced. With exactly three finalists nothing was chosen: they are first,
        second and third, so do not call them the best three or recommended. If not ready, says what is missing
        (e.g. fewer than 3 rankable topics, or scores the student has not reviewed)."""
        with session() as conn:
            r = ranking_svc.compute(conn)
            f = r["final_three"]
            return {"ready": f["ready"], "reasons": f["reasons"], "notes": f["notes"],
                    "uses_student_judgement": f["uses_your_judgement"], "report": f.get("report", []),
                    "finalists": r["finalists"]}

    @server.tool(annotations=WRITE)
    def refresh_gap_metrics(
        topic: str | None = None,
        cell: str | None = Field(default=None, description=CELL_HELP),
        core_query: str | None = Field(default=None, description="OpenAlex title/abstract query, e.g. "
                                       "'homework AND reading AND (secondary OR adolescent)'. Saved on the topic."),
        method_query: str | None = Field(default=None, description="The same topic with the student's own methods, e.g. "
                                         "'homework AND reading AND (\"machine learning\" OR interview)'"),
    ) -> dict[str, Any]:
        """Fetch OpenAlex publication counts for a topic (total, home country, home region, growth, recent reviews
        and preprints, work with the student's methods) and, in health and biology fields, the novelty signal they
        imply. The signal
        is a check on the novelty score, not the score itself; a gap of 2 or more is flagged."""
        with session() as conn:
            return gaps.refresh(conn, claude("refresh_gap_metrics", source="OpenAlex"), topic=topic, cell=cell,
                                core=core_query, method=method_query)

    # ------------------------------------------------------------------ topic lenses and sources
    @server.tool(annotations=READ)
    def get_lenses() -> dict[str, Any]:
        """Health and biology fields only.
        The topic lenses (causes and risks, groups at risk, health system, data sources, methods, cost,
        priorities), each with its question and its items: code, name, status and how many papers, sources and
        topics use it."""
        with session(guided=True) as conn:
            out = lenses.list_lenses(conn)
            return {"status_counts": out["status_counts"], "lenses": [
                {"key": x["key"], "label": x["label"], "question": x["question"],
                 "items": [{k: i[k] for k in ("code", "name", "status", "paper_count", "source_count", "topic_count")}
                           for i in x["items"]]} for x in out["lenses"]]}

    @server.tool(annotations=READ)
    def get_lens_item(item: str) -> dict[str, Any]:
        """Health and biology fields only.
        One lens item with its description, why it matters, example topics, evidence note, research-question
        hint, linked papers, sources and topics."""
        with session(guided=True) as conn:
            return lenses.get_lens_item(conn, item)

    @server.tool(annotations=WRITE)
    def add_lens_item(lens: Literal["causes", "groups", "health_system", "data", "methods", "cost", "priorities"],
                      name: str, description: str | None = None, why_it_matters: str | None = None,
                      examples: str | None = None,
                      framing_hint: dict[str, str] | None = Field(default=None, description=
                          "role (exposure, population, setting, data, method, economic, context) and optionally "
                          "question_type, design, measure, unit keys from get_research_guide"),
                      source: str | None = None) -> dict[str, Any]:
        """Health and biology fields only.
        Add an item to a lens. It starts as 'to verify'."""
        with session(guided=True) as conn:
            code = lenses.add_lens_item(conn, claude("add_lens_item", source=source), lens, name, description=description,
                                        why_it_matters=why_it_matters, examples=examples, framing_hint=framing_hint)
            return {"code": code}

    @server.tool(annotations=WRITE)
    def update_lens_item(item: str,
                         status: Literal["to_verify", "verified", "promising", "dropped"] | None = None,
                         reason: str | None = Field(default=None, description="Required when the status changes: what the evidence showed"),
                         evidence_note: str | None = None, description: str | None = None,
                         why_it_matters: str | None = None, examples: str | None = None,
                         source: str | None = None) -> dict[str, Any]:
        """Health and biology fields only.
        Change a lens item's status (with a reason) or its notes."""
        with session(guided=True) as conn:
            it = lenses.update_lens_item(conn, claude("update_lens_item", source=source, reason=reason), item,
                                         status=status, evidence_note=evidence_note, description=description,
                                         why_it_matters=why_it_matters, examples=examples)
            return {k: it[k] for k in ("code", "name", "status", "evidence_note")}

    @server.tool(annotations=WRITE)
    def link_lens_evidence(item: str, papers: list[str] = Field(min_length=1), role: ROLE = "supports_need",
                           note: str | None = None) -> dict[str, Any]:
        """Health and biology fields only.
        Link library papers to a lens item with a role."""
        with session(guided=True) as conn:
            it = lenses.link_item_papers(conn, claude("link_lens_evidence"), item, papers, role, note)
            return {"item": it["code"], "papers": it["papers"]}

    @server.tool(annotations=WRITE)
    def add_source(kind: Literal["policy", "priority_list", "dataset", "report", "supervisor", "expert", "news", "other"],
                   title: str, issuer: str | None = None, year: int | None = None, url: str | None = None,
                   access: str | None = Field(default=None, description="For datasets: who holds it and how to get it"),
                   note: str | None = None) -> dict[str, Any]:
        """Record a source that is not a paper: a national plan, a priority list, a dataset, a report, the
        supervisor's work. Give the link where it can be checked. Only the student marks a source as checked."""
        with session() as conn:
            return {"code": lenses.add_source(conn, claude("add_source", source=title), kind, title, issuer=issuer,
                                              year=year, url=url, access=access, note=note)}

    @server.tool(annotations=WRITE)
    def link_source(source: str,
                    role: Literal["supports_need", "names_gap", "priority", "data_access", "method", "context"],
                    item: str | None = Field(default=None, description=f"A lens item code, e.g. CR-01. {HEALTH_ONLY}"),
                    topic: str | None = None, note: str | None = None) -> dict[str, Any]:
        """Link a source to one topic (or, in health and biology fields, one lens item)."""
        with session() as conn:
            s = lenses.link_source(conn, claude("link_source"), source, role, item=item, topic=topic, note=note)
            return {"source": s["code"], "links": s["links"]}

    @server.tool(annotations=READ)
    def suggest_topic_idea(items: list[str] = Field(min_length=1, description="Lens item codes, e.g. CR-01, GR-02, ME-01"),
                           outcome: str | None = Field(default=None, description="The disease, infection or result to measure"),
                           place: str | None = None, cell: str | None = None) -> dict[str, Any]:
        """Health and biology fields only.
        Draft a topic from lens items: a title, research-question fields filled from the items (exposure,
        population, design ...), why each item matters, topics that already use the same items, whether a topic
        can be created (needs a promising anchor), and what is still missing. Nothing is saved."""
        with session(guided=True) as conn:
            return lenses.suggest_idea(conn, items, outcome=outcome, place=place, cell=cell)

    # ------------------------------------------------------------------ research design
    @server.tool(annotations=READ)
    def get_research_guide() -> dict[str, Any]:
        """Health and biology fields only.
        The choices for framing a question (question types with examples, designs, measures, sampling,
        units), which designs and measures fit which question type, the help text for each field, the
        sample-size methods with their inputs and references, the appraisal tools, the student's regions,
        evidence-map dimensions and the seven research gap types."""
        d = research_design.vocabulary()
        with session(guided=True) as conn:
            prof = profile_svc.get_profile(conn)
        return {"framing": d,
                "sample_size_methods": {k: {"label": v["label"], "use": v["use"], "reference": v["reference"],
                                            "inputs": {i["key"]: {"label": i["label"], "default": i["default"],
                                                                  "help": i["help"]} for i in v["inputs"]}}
                                        for k, v in samplesize.methods_catalogue().items()},
                "appraisal_tools": {k: {"name": v["name"], "items": v["items"], "answers": v["answers"]}
                                    for k, v in appraisal_tools.catalogue().items()},
                "regions": {"label": prof["region_label"], "list": prof["regions"],
                            "note": "Sub-national regions from the student's profile (the 'province' field)."},
                "study_settings": evidence_map_vocab.STUDY_SETTINGS,
                "evidence_map_dimensions": {**evidence_map_vocab.DIMENSIONS, "province": prof["region_label"]},
                "gap_types": gap_types_vocab.GAP_TYPES}

    @server.tool(annotations=WRITE)
    def frame_research_question(topic: str, framing: FramingIn, source: str | None = None) -> dict[str, Any]:
        """Health and biology fields only.
        Set some or all of a topic's research-question fields (an empty string clears one). Vocabulary
        fields: question_type, measure, design, unit, sampling (keys from get_research_guide). Returns the
        question as a sentence, the verdict (fits, caution, not_checked, does_not_fit, incomplete), each issue with
        why and what to do, the reporting guideline, and the sample-size methods that suit the question. The
        verdict judges the menu choices only, not the wording."""
        with session(guided=True) as conn:
            out = framing_svc.set_framing(conn, claude("frame_research_question", source=source), topic,
                                      framing.model_dump(exclude_unset=True))
            return {k: out[k] for k in ("topic", "fields", "check", "verdict", "suggested_methods", "needs_sample_size",
                                        "sample_plan")}

    @server.tool(annotations=READ)
    def get_research_question(topic: str) -> dict[str, Any]:
        """Health and biology fields only.
        A topic's framed question, design check, sample plan and how its cost follows the sample size."""
        with session(guided=True) as conn:
            return framing.get_framing(conn, topic)

    @server.tool(annotations=WRITE)
    def calculate_sample_size(
        method: str = Field(description="proportion, proportion_imperfect_test, detect_presence, mean, two_proportions, "
                                        "case_control, cohort_rr, two_means, diagnostic_accuracy or prediction_epv"),
        inputs: dict[str, Any] = Field(default_factory=dict, description="Input keys from get_research_guide; "
                                       "proportions as fractions (0.05 for 5%)"),
        topic: str | None = None,
        save: bool = Field(default=False, description="Store it as the topic's sample plan (needs topic)"),
        source: str | None = Field(default=None, description="Where the input values come from (paper codes)"),
    ) -> dict[str, Any]:
        """Health and biology fields only.
        Calculate a sample size with the formula, the working, the reference and a sentence for the
        synopsis. With save=true and a topic, it becomes the topic's sample plan and cost items charged per
        sample or per cluster are updated."""
        with session(guided=True) as conn:
            if save:
                if not topic:
                    raise ToolError("save=true needs a topic code.")
                out = framing.set_sample_plan(conn, claude("calculate_sample_size", source=source), topic, method, inputs)
                return {"calculation": out["calculation"], "verdict": out["verdict"], "cost_link": out["cost_link"]}
            unit = framing.get_framing(conn, topic)["fields"]["unit"] if topic else None
            return {"calculation": framing.calculate(method, inputs, unit), "saved": False}

    @server.tool(annotations=WRITE)
    def extract_paper(
        paper: str,
        extraction: ExtractionIn | None = None,
        appraisal_answers: dict[str, str] | None = Field(default=None, description="Checklist item number -> "
                                                         "yes, no, unclear or na (QUADAS-2: low, high, unclear; "
                                                         "RoB 2: low, some_concerns, high)"),
        appraisal_tool: str | None = Field(default=None, description="Only to override the tool chosen from the design"),
        appraised_from: Literal["full_text", "abstract"] | None = None,
        source: str | None = None,
    ) -> dict[str, Any]:
        """Health and biology fields only.
        Record a paper's study details (design, country, province, host, pathogen, sample type, test,
        n tested and n positive, measure, estimate in per cent for proportions with its interval, study
        period) and answer its critical-appraisal checklist. Several hosts, pathogens or provinces are
        separated by ';'. Returns the record, the proportion with its Wilson interval, warnings, and the
        suggested risk of bias. Call with only the paper code to read what is stored."""
        with session(guided=True) as conn:
            actor = claude("extract_paper", source=source)
            out = extraction_svc_get(conn, paper)
            if extraction_data := (extraction.model_dump(exclude_unset=True) if extraction else None):
                out = extraction_svc_set(conn, actor, paper, extraction_data)
            if appraisal_answers or appraisal_tool or appraised_from:
                out = extraction_svc_appraise(conn, actor, paper, answers=appraisal_answers, tool=appraisal_tool,
                                               appraised_from=appraised_from)
            if out.get("appraisal") is None:
                tool = appraisal_tools.TOOLS[out["tool"]]
                out["appraisal_checklist"] = {"tool": out["tool"], "name": tool["name"],
                                              "items": {str(i + 1): q for i, q in enumerate(tool["items"])}}
            return out

    @server.tool(annotations=READ)
    def get_evidence_map(
        rows: str = Field(default="pathogen", description="pathogen, host, province, country, design, question_type, "
                                                          "sample_type, test, setting, period or risk_of_bias"),
        cols: str = Field(default="province", description="Same choices as rows, but different"),
        topic: str | None = None, cell: str | None = None,
        text: str | None = Field(default=None, description="Keep papers whose pathogen, host, sample type or test "
                                                           "contains this"),
        year_from: int | None = None,
    ) -> dict[str, Any]:
        """Health and biology fields only.
        Extracted studies counted in a grid, with risk of bias and estimate ranges per cell. Empty cells are
        candidate gaps. Coverage says how many papers in scope still need extracting."""
        with session(guided=True) as conn:
            m = extraction.evidence_map(conn, rows, cols, topic=topic, cell=cell, text=text, year_from=year_from)
            cols_ = [c["label"] for c in m["columns"]]
            return {"rows": m["row_label"], "columns": cols_,
                    "grid": [{"row": g["label"], "total": g["total"],
                              "cells": {cols_[i]: ({"n": c["count"], "papers": c["papers"], "risk_of_bias": c["rob"],
                                                    "estimate_range_pct": c["estimate_range"]} if c else 0)
                                        for i, c in enumerate(g["cells"])}} for g in m["grid"]],
                    "empty_cells": m["empty_cells"], "coverage": m["coverage"], "caveat": m["caveat"]}

    @server.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False,
                                             open_world_hint=True))
    def search_literature(
        query: str = Field(description="Boolean query, e.g. "
                           "'(\"social media\" OR smartphone) AND (insomnia OR sleep)'"),
        sources: list[Literal["europepmc", "pubmed", "crossref", "openalex"]] | None = Field(
            default=None, description="Default: every source used for the student's field"),
        limit: int = Field(default=25, ge=0, le=100, description="Records per source"),
        from_year: int | None = None, to_year: int | None = None,
        topic: str | None = None, cell: str | None = Field(default=None, description=CELL_HELP), purpose: str | None = None,
        add: bool = Field(default=False, description="Add the records to the library (de-duplicated by DOI and PMID)"),
        staged: bool = Field(default=True, description="With add: mark new records staged (unread) so they stay out "
                             "of the library proper until someone reads them"),
        with_abstracts: bool = False,
    ) -> dict[str, Any]:
        """Search Europe PMC, PubMed, Crossref and OpenAlex at once (OpenAlex and Crossref only, for a subject outside
        health and biology). Records are merged on DOI, then PMID, then
        title, each with found_in (every source that returned it) and in_library (its paper code, if any). A
        record found by one source only is worth a look. Every source's search is logged automatically; a source
        that fails is named in 'missing' and the others still answer. Consensus, Elicit and Wiley cannot be
        queried here; search them in the chat and use add_papers. Do not fill key_findings from abstracts."""
        with session() as conn:
            return literature_svc.search_literature(
                conn, claude("search_literature"), query, sources=sources, limit=limit, from_year=from_year,
                to_year=to_year, topic=topic, cell=cell, purpose=purpose, add=add, staged=staged,
                with_abstracts=with_abstracts)

    @server.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False,
                                             open_world_hint=True))
    def check_novelty(
        query: str = Field(description="The query whose novelty you are judging"),
        topic: str | None = None, cell: str | None = Field(default=None, description=CELL_HELP),
        from_year: int | None = None, to_year: int | None = None,
    ) -> dict[str, Any]:
        """Run one query on every machine-queryable source and compare: per-source totals, home-country and
        home-region counts where the source can filter by country, overlap of the records returned, and
        disagreement flags (a source returning under half of another). Disagreement is the headline: never
        call a topic new on one source's count, or because nothing was found. Searches that found something are
        logged as disconfirmation searches; the comparison is kept as a novelty check.
        Also says when Consensus, Elicit and Wiley were last searched by hand."""
        with session() as conn:
            return literature_svc.check_novelty(conn, claude("check_novelty"), query, topic=topic, cell=cell,
                                                from_year=from_year, to_year=to_year)

    @server.tool(annotations=WRITE)
    def dispute_novelty_signal(
        reason: str = Field(description="What the other sources showed, e.g. 'Europe PMC finds 3 local studies "
                            "the OpenAlex query missed (N-002)'"),
        topic: str | None = None, cell: str | None = None,
        disputed: bool = Field(default=True, description="False clears the mark"),
    ) -> dict[str, Any]:
        """Health and biology fields only.
        Mark the latest OpenAlex novelty signal of a topic or cell as disputed, with the reason. The counts stay;
        the ranking stops using a disputed signal, and the app shows it as disputed."""
        with session(guided=True) as conn:
            return gaps.dispute(conn, claude("dispute_novelty_signal"), topic=topic, cell=cell, reason=reason,
                                disputed=disputed)

    @server.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False,
                                             open_world_hint=True))
    def scan_field(topic: str, query: str | None = Field(default=None, description="OpenAlex title/abstract query; "
                                                         "defaults to the topic's core query"),
                   years: int = Field(default=5, ge=1, le=30)) -> dict[str, Any]:
        """Who is working on the topic, from OpenAlex: countries, institutions and researchers in the student's country,
        researchers abroad (possible PhD supervisors), and the newest papers from that country (the scoop check).
        Stored on the topic."""
        with session() as conn:
            return field.run_scan(conn, claude("scan_field", source="OpenAlex"), topic, query=query, years=years)

    # ------------------------------------------------------------------ records
    @server.tool(annotations=WRITE)
    def add_decision(decision: str, rationale: str | None = None, topic: str | None = None,
                     decided_on: str | None = Field(default=None, description="YYYY-MM-DD; defaults to today")) -> dict[str, Any]:
        """Record a decision the student has made (not one you would like them to make), with why. It appears
        on the Decisions page at once; the student can correct it there (the history keeps the old wording)."""
        with session() as conn:
            return {"code": records.add_decision(conn, claude("add_decision"), decision, rationale, decided_on, topic)}

    @server.tool(annotations=READ)
    def list_decisions(topic: str | None = Field(default=None, description="Only decisions about this topic, e.g. T-004"),
                       limit: int = Field(default=50, ge=1, le=500)) -> dict[str, Any]:
        """The student's decision log, newest first: code, date, decision, why, and the topic it is about.
        Read it before suggesting something already settled, and before recording a decision twice."""
        with session() as conn:
            rows = records.list_decisions(conn)
            if topic:
                rows = [d for d in rows if (d.get("topic") or "").upper() == topic.strip().upper()]
            rows = list(reversed(rows))[:limit]
            return {"decisions": [{k: d.get(k) for k in ("code", "decided_on", "decision", "rationale", "topic")}
                                  for d in rows], "total": len(rows)}

    @server.tool(annotations=READ)
    def get_history(code: str | None = Field(default=None, description="A topic, paper or other code; "
                                                                        "empty for everything"),
                    limit: int = Field(default=30, ge=1, le=200)) -> dict[str, Any]:
        """Recent changes (who, when, what, before and after). For a topic code, includes its scores,
        gate results and evidence links."""
        with session() as conn:
            rows = audit.history(conn, related_to=code.strip().upper() if code else None, limit=limit)
            return {"changes": [{k: r[k] for k in ("at", "actor", "channel", "tool", "source", "reason", "entity",
                                                   "entity_id", "action", "before", "after")} for r in rows]}

    return server


def _setup_logging() -> None:
    log_dir = config.LOG_DIR
    log_dir.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(log_dir / "mcp.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)


def prepare_database() -> None:
    for p in (config.DB_PATH, config.BACKUP_DIR):
        config.assert_writable(p)
    conn = open_database(config.DB_PATH, backup_dir=config.BACKUP_DIR)
    try:
        if is_empty(conn) and config.HUB_JSON.exists():
            log.info("First run: importing hub_data.json %s", import_hub(conn, config.HUB_JSON))
        auto_backup(conn, config.BACKUP_DIR, keep=config.AUTO_BACKUPS_TO_KEEP)
    finally:
        conn.close()


def main() -> None:
    _setup_logging()
    try:
        prepare_database()
    except Exception:
        log.exception("Database preparation failed")
        raise
    log.info("%s MCP server %s starting on stdio (database %s)", config.APP_NAME, __version__, config.DB_PATH)
    build_server(config.DB_PATH).run("stdio")


if __name__ == "__main__":
    main()
