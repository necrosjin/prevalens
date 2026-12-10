"""BibTeX, RIS and PubMed MEDLINE import; BibTeX and RIS export for Zotero."""
import pytest

from thesis_studio.dataio.references import (detect_format, make_citation_key, parse_bibtex, parse_medline,
                                             parse_references, parse_ris, to_bibtex)
from thesis_studio.services.common import RuleViolation
from thesis_studio.services.papers import get_paper
from thesis_studio.services.references import export_references, import_references

BIBTEX = r"""
% exported from Zotero
@article{khan2023brucellosis,
  title = {Spatial Epidemiology of {Brucella} Infection in Dairy Buffaloes of {Punjab}, {Pakistan}},
  author = {Khan, Muhammad Asif and Ali, Sara and M{\"u}ller, Jens},
  year = {2023},
  journal = {Preventive Veterinary Medicine},
  volume = {212},
  doi = {10.5555/bib.2023.001},
  note = {PMID: 36912345},
  keywords = {brucellosis; GIS; buffalo},
  abstract = {We mapped seroprevalence \& risk factors using kernel density.}
}
@comment{ignore me}
@misc{rahman2025salmonella,
  title = "A systematic review of Salmonella in South Asian poultry",
  author = "Rahman, T.",
  year = 2025,
  howpublished = {medRxiv},
  url = {https://doi.org/10.5555/bib.2025.002}
}
@article{notitle2020,
  author = {Nobody, A},
  year = {2020}
}
"""

RIS = """TY  - JOUR
TI  - Ticks and tick-borne pathogens of cattle in Khyber Pakhtunkhwa
AU  - Ullah, Hamid
AU  - Shah, Z.
PY  - 2022
JO  - Ticks and Tick-borne Diseases
DO  - 10.5555/ris.2022.003
AB  - Theileria and Anaplasma were common.
KW  - Theileria
ER  -

TY  - UNPB
TI  - Lumpy skin disease spread after 2022: a preprint
AU  - Iqbal, M.
PY  - 2024
ER  -
"""

MEDLINE = """PMID- 38811111
OWN - NLM
TI  - Rabies post-exposure prophylaxis uptake in Multan: a cross-sectional
      survey of dog-bite victims.
LID - 10.5555/med.2024.004 [doi]
AB  - Dog bites were common in children.
AU  - Akhtar N
AU  - Malik FA
DP  - 2024 Mar
JT  - PLoS neglected tropical diseases
PT  - Journal Article

PMID- 38822222
TI  - Antimicrobial resistance in E. coli from milk: a systematic review and
      meta-analysis.
AU  - Hussain S
DP  - 2025
JT  - One Health
PT  - Journal Article
PT  - Systematic Review
AID - 10.5555/med.2025.005 [doi]
"""


def test_detect_format():
    assert detect_format(BIBTEX) == "bibtex"
    assert detect_format(RIS) == "ris"
    assert detect_format(MEDLINE) == "medline"
    assert detect_format("just some text") is None


def test_parse_bibtex():
    papers, problems = parse_bibtex(BIBTEX)
    assert len(papers) == 2 and problems == ["Entry notitle2020 has no title; skipped."]
    p = papers[0]
    assert p["title"] == "Spatial Epidemiology of Brucella Infection in Dairy Buffaloes of Punjab, Pakistan"
    assert p["authors"] == "Khan MA, Ali S, Muller J"
    assert (p["year"], p["doi"], p["pmid"], p["citation_key"]) == (2023, "10.5555/bib.2023.001", "36912345", "khan2023brucellosis")
    assert p["tags"] == ["brucellosis", "GIS", "buffalo"] and "& risk" in p["abstract"]
    assert p["evidence_type"] == "primary"
    q = papers[1]
    assert q["doi"] == "10.5555/bib.2025.002" and q["evidence_type"] == "systematic_review"


def test_parse_ris():
    papers, _ = parse_ris(RIS)
    assert [p["title"] for p in papers] == ["Ticks and tick-borne pathogens of cattle in Khyber Pakhtunkhwa",
                                            "Lumpy skin disease spread after 2022: a preprint"]
    assert papers[0]["authors"] == "Ullah H, Shah Z" and papers[0]["doi"] == "10.5555/ris.2022.003"
    assert papers[1]["evidence_type"] == "preprint"


def test_parse_medline_wrapped_lines_and_types():
    papers, _ = parse_medline(MEDLINE)
    assert len(papers) == 2
    a, b = papers
    assert a["title"].startswith("Rabies post-exposure prophylaxis") and a["title"].endswith("dog-bite victims.")
    assert (a["pmid"], a["doi"], a["year"], a["authors"]) == ("38811111", "10.5555/med.2024.004", 2024, "Akhtar N, Malik FA")
    assert b["evidence_type"] == "systematic_review" and b["doi"] == "10.5555/med.2025.005"


def test_citation_keys_are_unique():
    taken = set()
    p = {"authors": "Müller J, Khan A", "year": 2023, "title": "The spatial risk of brucellosis"}
    assert make_citation_key(p, taken) == "muller2023spatial"
    assert make_citation_key(p, taken) == "muller2023spatiala"
    assert make_citation_key({"title": "x"}, taken) == "anonndx"


def test_import_dedupes_and_tags(db, me):
    r = import_references(db, me, BIBTEX, source_tool="Zotero", tags=["thesis"])
    assert r["format"] == "bibtex" and r["counts"] == {"created": 2} and r["problems"]
    p = get_paper(db, "P-0001")
    assert p["source_tool"] == "Zotero" and "thesis" in p["tags"] and p["citation_key"] == "khan2023brucellosis"
    again = import_references(db, me, BIBTEX)
    assert again["counts"] == {"unchanged": 2}
    r = import_references(db, me, MEDLINE)
    assert r["counts"] == {"created": 2}
    assert get_paper(db, "P-0004")["evidence_type"] == "systematic_review"
    with pytest.raises(RuleViolation):
        import_references(db, me, "nothing useful here")


def test_export_round_trip(db, me, tmp_path):
    import_references(db, me, RIS)
    import_references(db, me, MEDLINE)
    out = export_references(db, me, tmp_path, "bibtex")
    assert out["papers"] == 4
    text = (tmp_path / out["path"].split("\\")[-1].split("/")[-1]).read_text(encoding="utf-8")
    back, problems = parse_bibtex(text)
    assert not problems and len(back) == 4
    # the RIS preprint has no DOI
    assert {p.get("doi") for p in back} == {"10.5555/ris.2022.003", "10.5555/med.2024.004", "10.5555/med.2025.005", None}
    assert any(p.get("pmid") == "38811111" for p in back)
    assert len({p["citation_key"] for p in back}) == 4
    ris = export_references(db, me, tmp_path, "ris")
    assert ris["papers"] == 4 and ris["keys_assigned"] == 0      # keys were assigned by the first export


@pytest.mark.parametrize("stored, expected", [
    ("Khan MA, van der Berg J", ["Khan MA", "van der Berg J"]),
    ("Khan MA, Ali S, al-Hassan R", ["Khan MA", "Ali S", "al-Hassan R"]),
    ("Khan, Muhammad Asif, Ali, Sara", ["Khan, Muhammad Asif", "Ali, Sara"]),
    ("Khan, M.A.; Ali, S.", ["Khan, M.A.", "Ali, S."]),
    ("Khan, M.A., Ali, S.", ["Khan, M.A.", "Ali, S."]),
    ("World Health Organization", ["World Health Organization"]),
])
def test_split_authors(stored, expected):
    from thesis_studio.dataio.references import split_authors
    assert split_authors(stored) == expected


def test_to_bibtex_authors():
    text = to_bibtex([{"citation_key": "k1", "title": "T", "authors": "Khan MA, van der Berg J", "year": 2020}])
    assert "author = {Khan, M A and van der Berg, J}" in text


def test_parse_references_wrapper():
    assert parse_references(RIS)["format"] == "ris"
    assert parse_references("hello")["format"] is None
