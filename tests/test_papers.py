"""Papers library: de-duplication, merging, gaps, search, audit."""
import pytest

from thesis_studio.services.audit import history
from thesis_studio.services.evidence import link_evidence
from thesis_studio.services.papers import add_gap, add_papers, find_papers, get_paper, normalize_doi, update_paper
from thesis_studio.services.common import RuleViolation

P1 = {"title": "Spatial epidemiology of brucellosis in Punjab, Pakistan", "doi": "10.1234/brucella.2023.01",
      "year": 2023, "country": "Pakistan", "study_design": "Cross-sectional", "source_tool": "PubMed"}


def test_doi_normalisation():
    assert normalize_doi("https://doi.org/10.1234/ABC.def") == "10.1234/abc.def"
    assert normalize_doi("doi: 10.1234/X") == "10.1234/x"
    assert normalize_doi("http://dx.doi.org/10.1234/Y") == "10.1234/y"
    assert normalize_doi("  ") is None
    with pytest.raises(ValueError):
        normalize_doi("not-a-doi")


def test_add_and_dedupe_by_doi(db, claude):
    r1 = add_papers(db, claude, [P1])
    assert r1[0]["status"] == "created" and r1[0]["code"] == "P-0001"
    r2 = add_papers(db, claude, [{**P1, "doi": "https://doi.org/10.1234/BRUCELLA.2023.01"}])
    assert r2[0]["status"] == "unchanged" and r2[0]["code"] == "P-0001"
    assert db.execute("SELECT count(*) FROM papers").fetchone()[0] == 1


def test_merge_fills_blanks_but_never_overwrites(db, claude):
    add_papers(db, claude, [P1])
    r = add_papers(db, claude, [{**P1, "pmid": "PMID: 3456789", "country": "India", "sample_size": 384,
                                 "key_findings": "Seroprevalence 6.2%"}])
    assert r[0]["status"] == "merged"
    assert set(r[0]["filled"]) == {"pmid", "sample_size", "key_findings"}
    p = get_paper(db, "P-0001")
    assert p["country"] == "Pakistan"            # not overwritten
    assert p["pmid"] == "3456789" and p["sample_size"] == "384"


def test_dedupe_by_pmid(db, claude):
    add_papers(db, claude, [{"title": "Q fever in small ruminants", "pmid": "111"}])
    r = add_papers(db, claude, [{"title": "Q fever in small ruminants (journal version)", "pmid": "111",
                                 "doi": "10.5555/qfever"}])
    assert r[0]["status"] == "merged" and r[0]["code"] == "P-0001"
    assert get_paper(db, "P-0001")["doi"] == "10.5555/qfever"


def test_conflicting_identifiers_write_nothing(db, claude):
    add_papers(db, claude, [{"title": "Paper A on anthrax", "doi": "10.1000/a"},
                            {"title": "Paper B on rabies", "pmid": "222"}])
    r = add_papers(db, claude, [{"title": "Mixed up record", "doi": "10.1000/a", "pmid": "222"}])
    assert r[0]["status"] == "conflict"
    assert get_paper(db, "P-0001")["pmid"] is None


def test_near_duplicate_title_is_reported_not_inserted(db, claude):
    add_papers(db, claude, [P1])
    near = {"title": "Spatial epidemiology of brucellosis in Punjab Pakistan.", "year": 2024}
    r = add_papers(db, claude, [near])
    assert r[0]["status"] == "possible_duplicate" and r[0]["matches"] == "P-0001"
    assert db.execute("SELECT count(*) FROM papers").fetchone()[0] == 1
    r = add_papers(db, claude, [{**near, "force_new": True}])
    assert r[0]["status"] == "created"


def test_different_title_is_not_a_duplicate(db, claude):
    add_papers(db, claude, [P1])
    r = add_papers(db, claude, [{"title": "Brucellosis vaccination coverage in Sindh dairy herds", "year": 2023}])
    assert r[0]["status"] == "created"


def test_one_bad_paper_does_not_block_the_batch(db, claude):
    r = add_papers(db, claude, [P1, {"title": "x"}, {"title": "Bad DOI paper on CCHF", "doi": "nonsense"},
                                {"title": "Good paper on CCHF in Balochistan"}])
    assert [x["status"] for x in r] == ["created", "error", "error", "created"]
    assert db.execute("SELECT count(*) FROM papers").fetchone()[0] == 2


def test_stated_gaps_recorded_once(db, claude):
    r = add_papers(db, claude, [{**P1, "stated_gaps": ["No spatial modelling in Punjab", "No molecular typing"]}])
    assert len(r[0]["gaps_added"]) == 2
    r = add_papers(db, claude, [{**P1, "stated_gaps": ["No spatial modelling in Punjab."]}])
    assert r[0]["status"] == "unchanged"
    assert add_gap(db, claude, "P-0001", "No cost-effectiveness data") == "G-0003"
    with pytest.raises(RuleViolation):
        add_gap(db, claude, "P-0001", "no cost effectiveness data")


def test_find_papers(db, claude, me):
    add_papers(db, claude, [P1, {"title": "Rabies post-exposure prophylaxis in Multan", "year": 2021,
                                 "key_findings": "Dog bites mostly in children", "tags": ["supervisor"]}])
    assert [p["code"] for p in find_papers(db, text="brucellosis")] == ["P-0001"]
    assert [p["code"] for p in find_papers(db, text="children dog")] == ["P-0002"]
    assert [p["code"] for p in find_papers(db, tag="supervisor")] == ["P-0002"]
    assert [p["code"] for p in find_papers(db, doi="https://doi.org/10.1234/BRUCELLA.2023.01")] == ["P-0001"]
    link_evidence(db, me, ["P-0001"], "names_gap", cell="REPRO-I")
    assert [p["code"] for p in find_papers(db, cell="REPRO-I")] == ["P-0001"]


def test_update_paper_overwrites_and_logs(db, claude, me):
    add_papers(db, claude, [P1])
    update_paper(db, me, "P-0001", evidence_type="systematic_review", country="Pakistan; India")
    p = get_paper(db, "P-0001")
    assert p["evidence_type"] == "systematic_review"
    h = history(db, entity="paper", entity_id="P-0001")
    assert h[0]["actor"] == "me" and h[0]["after"]["evidence_type"] == "systematic_review"
    assert h[1]["actor"] == "claude" and h[1]["source"] == "PubMed"


def test_paper_source_defaults_to_actor_source(db, claude):
    add_papers(db, claude, [{"title": "Theileria in cattle of Khyber Pakhtunkhwa"}])
    assert get_paper(db, "P-0001")["source_tool"] == "PubMed"
