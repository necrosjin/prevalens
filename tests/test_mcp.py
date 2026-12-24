"""The MCP server the research chat uses: the rules as Claude meets them, and a real stdio launch."""
import asyncio
import shutil
import os
import sys
from pathlib import Path

import pytest
from mcp import Client, StdioServerParameters

from conftest import HUB_ORIGINAL, STUDIO
from thesis_studio.dataio.hub_import import import_hub
from thesis_studio.db import connect, open_database
from thesis_studio.mcp_server import build_server
from thesis_studio.services.audit import history

TOOLS = {"get_status", "get_settings", "get_framework", "get_cell", "update_framework_cell", "add_papers",
         "find_papers", "get_paper", "add_research_gap", "link_evidence", "log_search", "add_topic", "update_topic",
         "set_cost_breakdown", "get_topic", "list_topics", "set_gate_result", "propose_scores", "get_rankings",
         "add_decision", "list_decisions", "get_history",
         "run_sensitivity", "get_final_three", "refresh_gap_metrics", "get_research_guide", "frame_research_question",
         "get_research_question", "calculate_sample_size", "extract_paper", "get_evidence_map", "scan_field",
         "get_lenses", "get_lens_item", "add_lens_item", "update_lens_item", "link_lens_evidence", "add_source",
         "link_source", "suggest_topic_idea", "classify_research_gap", "list_opportunities", "add_opportunity",
         "update_opportunity", "set_outputs_plan", "search_literature", "check_novelty",
         "dispute_novelty_signal"}


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "mcp.db"
    conn = open_database(path)
    import_hub(conn, HUB_ORIGINAL)
    conn.close()
    return path


class Session:
    """Runs MCP calls against the server in-process, the way Claude would."""

    def __init__(self, db_path):
        self.server = build_server(db_path)
        self.db_path = db_path

    def call(self, name, args=None):
        async def go():
            async with Client(self.server) as c:
                return await c.call_tool(name, args or {})
        return asyncio.run(go())

    def ok(self, name, args=None) -> dict:
        r = self.call(name, args)
        assert not r.is_error, r.content[0].text
        return r.structured_content

    def error(self, name, args=None) -> str:
        r = self.call(name, args)
        assert r.is_error, f"{name} should have failed"
        return r.content[0].text

    def tools(self):
        async def go():
            async with Client(self.server) as c:
                return (await c.list_tools()).tools
        return asyncio.run(go())


@pytest.fixture
def mcp(db_path):
    return Session(db_path)


def _promote(mcp, cell="GI-I"):
    mcp.ok("update_framework_cell", {"cell": cell, "status": "promising", "reason": "Abattoir samples available"})


def _scores(papers):
    keys = [("novelty", 4), ("publishability", 3), ("supervisor_fit", 5), ("phd_fit", 2), ("edge", 4), ("impact", 3)]
    return [{"criterion": k, "value": v, "rubric_anchor": 3, "justification": f"{k} reasons", "evidence": papers}
            for k, v in keys]


def test_tool_list_and_descriptions(mcp):
    tools = mcp.tools()
    assert {t.name for t in tools} == TOOLS
    assert all(t.description and len(t.description) > 20 for t in tools)
    reads = {t.name for t in tools if t.annotations and t.annotations.read_only_hint}
    assert {"get_status", "get_settings", "find_papers", "get_topic", "get_history"} <= reads
    assert not reads & {"add_papers", "propose_scores", "set_gate_result"}


def test_no_tool_can_change_the_rules(mcp):
    names = {t.name for t in mcp.tools()}
    for forbidden in ("set_setting", "set_weights", "create_weight_set", "update_criterion", "update_gate_check",
                      "set_budget", "delete_paper", "delete_topic", "review_score", "set_score"):
        assert forbidden not in names


def test_status_and_settings(mcp):
    s = mcp.ok("get_status")
    assert s["counts"]["cells"]["to verify"] == 21 and "open_questions" not in s
    st = mcp.ok("get_settings")
    interest = next(c for c in st["criteria"] if c["key"] == "interest")
    assert interest["scored_by"] == "me" and interest["rubric"]["5"]
    assert st["budget"]["amount_pkr"] == 150_000


def test_cell_update_records_claude(mcp, db_path):
    assert "reason" in mcp.error("update_framework_cell", {"cell": "GI-I", "status": "promising", "reason": ""})
    r = mcp.ok("update_framework_cell", {"cell": "GI-I", "status": "promising", "reason": "Samples from abattoirs",
                                         "burden_note": "High in Punjab", "source": "PubMed"})
    assert r["status"] == "promising"
    conn = connect(db_path)
    h = history(conn, entity="cell", entity_id="GI-I")[0]
    conn.close()
    assert (h["actor"], h["channel"], h["tool"], h["source"]) == ("claude", "mcp", "update_framework_cell", "PubMed")
    assert h["reason"] == "Samples from abattoirs"


def test_full_research_flow(mcp):
    _promote(mcp)
    r = mcp.ok("add_papers", {"papers": [
        {"title": "Salmonella in poultry meat in Multan", "doi": "10.5555/flow.1", "year": 2023, "source_tool": "PubMed",
         "stated_gaps": ["No spatial analysis of market risk"]},
        {"title": "Salmonella in poultry meat in Multan", "doi": "https://doi.org/10.5555/FLOW.1"},
        {"title": "x"},
    ]})
    assert r["counts"] == {"created": 1, "unchanged": 1, "error": 1}
    assert mcp.ok("find_papers", {"text": "salmonella"})["count"] == 1
    assert "at least one promising anchor" in mcp.error(
        "add_topic", {"topic": {"cell": "RESP-S", "title": "Childhood asthma risk mapping"}})
    code = mcp.ok("add_topic", {"topic": {"cell": "GI-I", "title": "Spatial Salmonella risk in live-bird markets"}})["code"]
    assert code == "T-001"
    mcp.ok("link_evidence", {"papers": ["P-0001"], "role": "names_gap", "topic": code, "gap": "G-0001"})
    s = mcp.ok("log_search", {"tool": "OpenAlex", "query": "salmonella live bird market spatial", "hits": 12,
                              "relevant": 1, "topic": code, "is_disconfirmation": True, "result_papers": ["P-0001"]})
    assert s["code"] == "S-001"

    cost = mcp.ok("set_cost_breakdown", {"topic": code, "items": [
        {"category": "tests", "description": "Culture", "quantity": 200, "unit_cost_low_pkr": 300, "unit_cost_high_pkr": 450}]})
    assert cost["high_pkr"] == 90_000 and cost["budget_check"]["result"] == "pass"
    assert "computed" in mcp.error("set_gate_result", {"topic": code, "check": "budget", "result": "pass", "justification": "x"})
    for check in ("samples", "tests", "ethics", "timeline"):
        g = mcp.ok("set_gate_result", {"topic": code, "check": check, "result": "pass", "justification": "Checked"})
    assert g["overall"] == "pass"

    res = mcp.ok("propose_scores", {"topic": code, "scores": _scores(["P-0001"]) + [
        {"criterion": "interest", "value": 5, "rubric_anchor": 5, "justification": "x", "evidence": ["P-0001"]}]})["results"]
    assert [x["status"] for x in res] == ["unreviewed"] * 6 + ["error"]
    assert "the student only" in res[-1]["message"]

    ranks = mcp.ok("get_rankings")
    assert ranks["ranked"] == [] and ranks["not_ranked"] == []
    assert ranks["provisional"][0]["blocking"] == ["research question not framed yet", "not scored: Your interest"]
    final = mcp.ok("get_final_three")
    assert not final["ready"] and "at least 3" in final["reasons"][0]
    assert "no OpenAlex query" in mcp.error("refresh_gap_metrics", {"topic": code})
    topic = mcp.ok("get_topic", {"topic": code})
    assert topic["gate"]["overall"] == "pass" and topic["scores"]["missing"] == ["interest"]
    changes = mcp.ok("get_history", {"code": code, "limit": 100})["changes"]
    assert {c["entity"] for c in changes} >= {"topic", "score", "gate_result", "evidence_link", "cost_breakdown"}
    assert all(c["actor"] == "claude" for c in changes)


def test_research_design_tools(mcp):
    _promote(mcp)
    guide = mcp.ok("get_research_guide")
    assert "prevalence" in guide["framing"]["question_types"] and "proportion" in guide["sample_size_methods"]
    mcp.ok("add_papers", {"papers": [{"title": "Brucellosis in buffaloes of Exampletown", "doi": "10.5555/rd.1", "year": 2022}]})
    code = mcp.ok("add_topic", {"topic": {"cell": "GI-I", "title": "Brucella seroprevalence in Exampletown buffaloes"}})["code"]

    assert "must be one of" in mcp.error("frame_research_question", {"topic": code, "framing": {"design": "survey"}})
    out = mcp.ok("frame_research_question", {"topic": code, "framing": {
        "question_type": "prevalence", "population": "Dairy buffaloes", "outcome": "Brucella seropositivity",
        "outcome_measurement": "RBPT then iELISA", "measure": "prevalence", "design": "cross_sectional",
        "unit": "animal", "sampling": "cluster_multistage"}})
    assert out["verdict"] == "incomplete" and out["check"]["missing"] == ["sample size calculation"]

    calc = mcp.ok("calculate_sample_size", {"method": "proportion", "inputs": {"expected_p": 0.5, "precision": 0.05}})
    assert calc["calculation"]["n_total"] == 385 and calc["saved"] is False
    assert "save=true needs a topic" in mcp.error("calculate_sample_size", {"method": "proportion", "save": True})
    saved = mcp.ok("calculate_sample_size", {"method": "proportion", "topic": code, "save": True, "source": "P-0001",
                                             "inputs": {"expected_p": 0.1, "precision": 0.05, "design_effect": 2,
                                                        "cluster_size": 10}})
    assert saved["verdict"] == "fits" and saved["calculation"]["n_total"] == 277
    cost = mcp.ok("set_cost_breakdown", {"topic": code, "items": [
        {"category": "tests", "description": "iELISA", "unit_cost_low_pkr": 300, "scales_with": "samples"}]})
    assert cost["high_pkr"] == 277 * 300
    assert mcp.ok("get_research_question", {"topic": code})["sample_plan"]["clusters"] == 28

    ex = mcp.ok("extract_paper", {"paper": "P-0001"})
    assert ex["extraction"] is None and ex["appraisal_checklist"]["tool"] == "none"
    ex = mcp.ok("extract_paper", {"paper": "P-0001", "extraction": {
        "question_type": "prevalence", "design": "cross_sectional", "country": "Pakistan", "province": "Punjab",
        "host": "Buffalo", "pathogen": "Brucella abortus", "n": 300, "n_positive": 30, "measure": "prevalence",
        "estimate": 10, "extracted_from": "full_text"},
        "appraisal_answers": {str(i): "yes" for i in range(1, 10)}, "appraised_from": "full_text"})
    assert ex["derived"]["proportion_pct"] == 10.0 and ex["appraisal"]["overall"] == "low"
    assert ex["appraisal"]["appraised_by"] == "claude"
    m = mcp.ok("get_evidence_map", {"rows": "host", "cols": "province"})
    assert m["grid"][0]["cells"]["Punjab"]["n"] == 1 and m["grid"][0]["cells"]["Sindh"] == 0

    changes = mcp.ok("get_history", {"code": code, "limit": 100})["changes"]
    assert {"framing", "sample_plan"} <= {c["entity"] for c in changes}


def test_lens_tools(mcp):
    lenses = mcp.ok("get_lenses")
    assert [l["key"] for l in lenses["lenses"]][:2] == ["causes", "groups"]
    assert lenses["lenses"][0]["items"][0]["status"] == "to_verify"
    assert "reason" in mcp.error("update_lens_item", {"item": "CR-01", "status": "promising"})
    mcp.ok("add_papers", {"papers": [{"title": "Antibiotic use on dairy farms in Punjab", "doi": "10.5555/lt.1"}]})
    mcp.ok("link_lens_evidence", {"item": "CR-01", "papers": ["P-0001"], "role": "names_gap"})
    src = mcp.ok("add_source", {"kind": "policy", "title": "National action plan on AMR", "url": "https://example.org/nap"})["code"]
    assert mcp.ok("link_source", {"source": src, "role": "priority", "item": "PR-01"})["links"][0]["item"] == "PR-01"
    r = mcp.ok("update_lens_item", {"item": "CR-01", "status": "promising", "reason": "Gap named in P-0001",
                                    "evidence_note": "P-0001"})
    assert r["status"] == "promising"
    code = mcp.ok("add_lens_item", {"lens": "groups", "name": "Brick-kiln families with donkeys",
                                    "framing_hint": {"role": "population"}})["code"]
    assert code == "GR-20" and mcp.ok("get_lens_item", {"item": code})["status"] == "to_verify"
    idea = mcp.ok("suggest_topic_idea", {"items": ["CR-01", "GR-02", "ME-01"], "outcome": "ESBL E. coli", "place": "Punjab"})
    assert idea["can_create"] and idea["framing"]["design"] == "spatial_analysis"
    topic = mcp.ok("add_topic", {"topic": {"title": "Mapping antibiotic misuse in smallholder herds",
                                           "lens_items": ["CR-01", "GR-02", "ME-01"]}})["code"]
    assert mcp.ok("list_topics", {"lens_item": "ME-01"})["topics"][0]["code"] == topic
    assert [i["code"] for i in mcp.ok("get_topic", {"topic": topic})["lens_items"]] == ["CR-01", "GR-02", "ME-01"]


def test_claude_cannot_judge_risk_of_bias(mcp, db_path):
    mcp.ok("add_papers", {"papers": [{"title": "Brucellosis in goats of Sindh", "doi": "10.5555/rd.2"}]})
    from thesis_studio.services.extraction import set_appraisal
    from thesis_studio.services.common import Actor, RuleViolation
    conn = connect(db_path)
    try:
        with pytest.raises(RuleViolation, match="the student's"):
            set_appraisal(conn, Actor("claude", "mcp"), "P-0001", overall="low")
    finally:
        conn.close()


def test_claude_status_limits(mcp):
    _promote(mcp)
    code = mcp.ok("add_topic", {"topic": {"cell": "GI-I", "title": "Campylobacter mapping in broiler farms"}})["code"]
    assert "the student's call" in mcp.error("update_topic", {"topic": code, "changes": {"status": "chosen"}})
    assert "reason" in mcp.error("update_topic", {"topic": code, "changes": {"status": "dropped"}})
    r = mcp.ok("update_topic", {"topic": code, "changes": {"status": "dropped"}, "reason": "Already done in 2024"})
    assert r["status"] == "dropped"


def test_records(mcp):
    code = mcp.ok("add_decision", {"decision": "Use OpenAlex for counts", "rationale": "Free, with country filters"})["code"]
    assert code.startswith("D-")
    log = mcp.ok("list_decisions")
    assert log["decisions"][0]["code"] == code and log["decisions"][0]["rationale"] == "Free, with country filters"
    assert log["total"] == len(log["decisions"]) > 1                     # the hub's own decisions are there too
    assert mcp.ok("list_decisions", {"topic": "T-999"})["decisions"] == []
    for gone in ("list_open_questions", "add_open_question", "resolve_open_question"):
        assert gone not in TOOLS


def test_bad_arguments_are_reported_not_crashing(mcp):
    msg = mcp.error("propose_scores", {"topic": "T-999", "scores": [
        {"criterion": "novelty", "value": 3, "rubric_anchor": 3, "justification": "x", "evidence": ["P-0001"]}]})
    assert "T-999" in msg
    assert mcp.call("propose_scores", {"topic": "T-001", "scores": []}).is_error
    assert mcp.call("link_evidence", {"papers": [], "role": "method", "topic": "T-001"}).is_error


def test_one_bad_score_does_not_block_the_others(mcp):
    _promote(mcp)
    mcp.ok("add_papers", {"papers": [{"title": "Brucella in dairy herds", "doi": "10.5555/b.1"}]})
    code = mcp.ok("add_topic", {"topic": {"cell": "GI-I", "title": "Brucella risk map for dairy herds"}})["code"]
    res = mcp.ok("propose_scores", {"topic": code, "scores": [
        {"criterion": "novelty", "value": 3.3, "rubric_anchor": 3, "justification": "x", "evidence": ["P-0001"]},
        {"criterion": "edge", "value": 4, "rubric_anchor": 3, "justification": "GIS core", "evidence": ["P-0001"]},
    ]})["results"]
    assert [r["status"] for r in res] == ["error", "unreviewed"]


def test_real_stdio_launch(tmp_path):
    """Starts the launcher exactly as the Claude desktop app will, on a throwaway data folder whose database
    is filled from the hub fixture (never a real hub file), so nothing touches a real database or backups."""
    data = tmp_path / "data"
    db = data / "thesis_studio.db"
    backups = data / "backups"
    params = StdioServerParameters(command=sys.executable, args=[str(STUDIO / "thesis_studio_mcp.py")],
                                   env={"THESIS_STUDIO_DATA": str(data), "THESIS_STUDIO_HUB": str(HUB_ORIGINAL)},
                                   cwd=str(Path.home()))

    async def go():
        async with Client(params, read_timeout_seconds=60) as c:
            names = {t.name for t in (await c.list_tools()).tools}
            status = await c.call_tool("get_status", {})
            return names, status

    try:
        names, status = asyncio.run(go())
        assert names == TOOLS
        assert not status.is_error and status.structured_content["counts"]["cells"]["to verify"] == 21
    finally:
        for suffix in ("", "-wal", "-shm"):
            Path(str(db) + suffix).unlink(missing_ok=True)
        shutil.rmtree(backups, ignore_errors=True)
