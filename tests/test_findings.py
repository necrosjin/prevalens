"""The findings table: what it reads out of an abstract, what the student saved, and looking up missing abstracts."""
from test_api import client  # noqa: F401  (fixture)

from thesis_studio.literature.http import SourceError
from thesis_studio.literature.sources import plain_abstract
from thesis_studio.services import findings

HEADED = ("<h4>Background</h4>Salmonella is common.<h4>Aims</h4>To measure resistance in S. Typhi isolates."
          "<h4>Methods</h4>We tested 200 samples. Discs were used.<h4>Results</h4>Resistance was 40%.<h4>Conclusions</h4>Act now.")
PLAIN = ("Homework is a significant part of school life. In this study we asked how teachers choose problems. "
         "We interviewed 20 teachers in Lagos. We found that most teachers used the textbook.")


def test_headings_are_followed():
    out = findings.split_abstract(HEADED)
    assert out == {"aim": "To measure resistance in S. Typhi isolates.", "method": "We tested 200 samples. Discs were used.",
                   "findings": "Resistance was 40%."}
    assert findings.split_abstract(plain_abstract(HEADED)) == out
    no_colons = "Background Salmonella is common. Methods We tested 200 samples. Results Resistance was 40%."
    assert findings.split_abstract(no_colons) == {"aim": None, "method": "We tested 200 samples.", "findings": "Resistance was 40%."}


def test_a_long_run_of_spaces_does_not_hang():
    assert plain_abstract("<h4>Aims :  </h4>To count." + " " * 100_000 + "End.") == "Aims: To count. End."


def test_without_headings_wording_decides_and_background_is_never_a_finding():
    out = findings.split_abstract(PLAIN)
    assert out == {"aim": "In this study we asked how teachers choose problems.", "method": "We interviewed 20 teachers in Lagos.",
                   "findings": "We found that most teachers used the textbook."}
    assert findings.split_abstract("Homework is common. Many schools set it.") == dict.fromkeys(findings.PARTS)
    assert findings.split_abstract(None) == dict.fromkeys(findings.PARTS)


def test_saved_words_win_and_clearing_them_brings_the_abstract_back(client):  # noqa: F811
    code = client.post("/api/papers", json={"title": "Homework choices", "abstract": PLAIN}).get_json()["code"]
    row = client.get("/api/findings-table").get_json()[0]
    assert row["code"] == code and row["aim_from"] == row["findings_from"] == "abstract"
    client.patch(f"/api/papers/{code}", json={"aim": "How teachers pick problems", "key_findings": "The textbook wins"})
    row = client.get("/api/findings-table").get_json()[0]
    assert (row["aim"], row["aim_from"]) == ("How teachers pick problems", "saved")
    assert (row["findings"], row["findings_from"], row["method_from"]) == ("The textbook wins", "saved", "abstract")
    client.patch(f"/api/papers/{code}", json={"aim": None})
    assert client.get("/api/findings-table").get_json()[0]["aim_from"] == "abstract"


def test_missing_abstracts_are_matched_strictly_and_a_failing_source_is_named(empty_db, me):
    conn = empty_db
    from thesis_studio.services.papers import add_papers, get_paper_row
    codes = [r["code"] for r in add_papers(conn, me, [
        {"title": "Typhoid in wastewater of one city", "doi": "10.1000/a"},
        {"title": "Homework choices of new teachers", "year": 2020},
        {"title": "A paper nobody has indexed", "year": 2020},
        {"title": "Vitamin D in shift workers", "abstract": "Mine."}])]
    asked = []

    def down(http, papers, email):
        raise SourceError("Europe PMC", "timed out")

    def finder(http, papers, email):
        asked.extend(p["code"] for p in papers)
        return [{"title": "Another title", "doi": "10.1000/a", "abstract": "By DOI."},
                {"title": "Homework choices of new teachers", "year": 2011, "abstract": "Wrong year."},
                {"title": "Homework Choices of New Teachers.", "year": 2021, "abstract": "By title."},
                {"title": "A paper nobody has indexed but nearly", "year": 2020, "abstract": "Other paper."}]

    out = findings.get_abstracts(conn, me, codes, http=object(), finders={"europepmc": down, "openalex": finder})
    assert out == {"found": 2, "not_found": 1, "later": 0, "failed": ["Europe PMC: timed out"]}
    assert asked == codes[:3], "a paper that has an abstract is not looked up"
    assert [get_paper_row(conn, c)["abstract"] for c in codes] == ["By DOI.", "By title.", None, "Mine."]


def test_a_paper_offers_its_own_sentences_for_its_boxes(client):  # noqa: F811
    text = ("Typhoid is common in the city. This study aims to measure typhoid in sewage. We collected 40 samples from drains. "
            "The results show that 12 samples were positive. Little is known about the role of drains in the suburbs. "
            "Further research should follow the catchments over a year.")
    code = client.post("/api/papers", json={"title": "Typhoid in sewage: a test paper", "abstract": text}).get_json()["code"]
    offer = client.get(f"/api/papers/{code}/suggestions").get_json()
    assert offer["aim"] == "This study aims to measure typhoid in sewage."
    assert offer["key_findings"] == "The results show that 12 samples were positive."
    assert offer["gaps"] == ["Little is known about the role of drains in the suburbs.", "Further research should follow the catchments over a year."]
    assert all(part in text for part in [offer["aim"], offer["method"], offer["key_findings"], *offer["gaps"]]), "only the paper's own words"
    bare = client.post("/api/papers", json={"title": "A paper with no abstract at all"}).get_json()["code"]
    assert client.get(f"/api/papers/{bare}/suggestions").get_json() == {"aim": None, "method": None, "key_findings": None, "gaps": []}
