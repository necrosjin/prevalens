"""The findings table: the aim, method and findings of many papers side by side, without Claude.

What the student saved comes first. Where nothing is saved, the abstract's own sentences are shown and marked as
such: picked by section headings, else by wording, never rewritten and never stored as the student's notes.
"""
from __future__ import annotations

import re
import sqlite3

from ..config import contact_email
from ..literature.http import Http, SourceError
from ..literature.sources import ABSTRACT_FINDERS, plain_abstract
from .common import Actor, RuleViolation, clean, normalize_text
from .literature import _http
from .papers import find_papers, get_paper_row, update_paper
from .profile import is_plain
from .settings import get_setting

PARTS = ("aim", "method", "findings")
MAX_LOOKUP = 60

_HEADINGS = {
    "aim": r"(?:(?:background|introduction) and )?(?:study |research |main )?(?:objectives?|aims?|purposes?|goals?|questions?)"
           r"(?: and (?:objectives?|aims?|hypothes[ie]s))?(?: of (?:the |this )?(?:study|review))?",
    "method": r"(?:(?:materials?|patients|subjects|participants|animals|data) (?:and|&) )?(?:study |research )?"
              r"(?:methods?|methodology|design)(?:(?: and |/)(?:materials?|findings|results|analysis|design|methods?|setting|methodology"
              r"|approach))?(?:/approach)?|settings?|participants|data sources?|study selection|approach",
    "findings": r"(?:main |key |principal )?(?:results?|findings)(?: and (?:discussion|conclusions?|interpretation))?",
    "": r"background|introduction|context|rationale|importance|(?:discussion and )?conclusions?(?: and [a-z]+)?|discussion"
        r"|interpretation|significance|implications|limitations|originality(?:/value)?|keywords?|(?:trial )?registration|funding",
}
_HEADING = re.compile(
    r"(?:^|(?<=[.!?:;)\]]\s))(?:" + "|".join(f"(?P<{k or 'other'}>{v})" for k, v in _HEADINGS.items())
    + r")(?:\s*:\s*|\s*\.\s+|\s+(?-i:(?=[A-Z0-9])))", re.I)
_SENTENCE = re.compile(r"(?<=[.!?])(?<!\b[A-Z]\.)(?<!\bal\.)(?<!\bvs\.)(?<!\bspp\.)(?<!\bsp\.)\s+(?=[A-Z0-9(\[])")
_CUES = {
    "aim": r"\b(?:aims?|aimed|objectives?|purpose|goal)\b|\b(?:this|present|current|our) (?:study|paper|article|review|work"
           r"|survey|research|thesis)\b(?! (?:highlight|show|demonstrat|suggest|provid|found|reveal|indicat|confirm|support))|\bwe (?:aim|sought|investigat|examin|explor|assess|evaluat|compar|propos|present"
           r"|introduc|develop|study|studied|ask|test)",
    "findings": r"\b(?:we|results?|findings|analys[ie]s|study|data) (?:also )?(?:found|finds?|show(?:s|ed|n)?|indicate[sd]?"
                r"|highlight(?:s|ed)?|suggest(?:s|ed)?|reveal(?:s|ed)?|demonstrate[sd]?|identif(?:y|ied|ies)|detected|observed)\b"
                r"|\b(?:was|were) (?:\w+ly )?(?:found|detected|isolated|associated|observed|identified|higher|lower|positive)\b"
                r"|\bsignificantly\b|\bno significant\b|\b(?:prevalence|rate) was\b|\d\s?%|\boutperform",
    "method": r"\b(?:were|was|we) (?:\w+ly )?(?:conducted|collected|recruited|surveyed|sampled|interviewed|analy[sz]ed|used"
              r"|performed|carried out|examined|tested|randomi[sz]ed|selected|included|measured|searched|extracted|estimated"
              r"|trained|applied|reviewed|obtained)\b|\b(?:cross-sectional|cohort|case-control|randomi[sz]ed|questionnaires?"
              r"|interviews?|dataset|regression)\b",
}


def split_abstract(abstract: str | None) -> dict[str, str | None]:
    """The abstract's own sentences on the aim, the method and the findings; None where it does not say.
    shortcut: word rules for English abstracts, upgrade to a small offline model if they miss too much."""
    text = plain_abstract(abstract) or ""
    out: dict[str, list[str]] = {p: [] for p in PARTS}
    heads = [m for m in _HEADING.finditer(text) if m.group(0)[0].isupper()]
    rest = [text]
    if len(heads) >= 2:                                   # one lone "heading" is more likely an ordinary word
        rest = [text[:heads[0].start()]]
        for m, end in zip(heads, [h.start() for h in heads[1:]] + [len(text)]):
            body = text[m.end():end].strip()
            (out[m.lastgroup] if m.lastgroup in out else rest).append(body)
    # Without its own heading a part is looked for in the unlabelled text: one sentence for the aim, and up to three for
    # the others. Those come after the aim; a sentence before it is background, and a blank is better than a wrong finding.
    sentences = [s for block in rest for s in _SENTENCE.split(block.strip()) if s]
    aim_at = next((i for i, s in enumerate(sentences) if re.search(_CUES["aim"], s, re.I)), 0)
    if sentences and not out["aim"] and re.search(_CUES["aim"], sentences[aim_at], re.I):
        out["aim"] = [sentences[aim_at]]
    after = sentences[aim_at + 1:]
    for part in ("findings", "method"):
        if not out[part]:
            out[part] = [s for s in after if re.search(_CUES[part], s, re.I)][:3]
            after = [s for s in after if s not in out[part]]
    return {p: " ".join(b for b in out[p] if b) or None for p in PARTS}


def findings_table(conn: sqlite3.Connection, topic: str | None = None) -> list[dict]:
    """One row per paper of a topic (read or not), or of the whole read library, newest first."""
    rows = []
    for p in find_papers(conn, topic=topic, staged=None if topic else False, limit=200):
        saved = {"aim": p["aim"], "method": p["method"], "findings": p["key_findings"]}
        quoted = split_abstract(p["abstract"])
        row = {k: p[k] for k in ("code", "title", "authors", "year", "journal")} | {"abstract": plain_abstract(p["abstract"])}
        for part in PARTS:
            row[part] = saved[part] or quoted[part]
            row[f"{part}_from"] = "saved" if saved[part] else "abstract" if quoted[part] else None
        if not row["method"] and p["study_design"]:
            row.update(method=p["study_design"], method_from="saved")
        rows.append(row)
    return rows


def _same(paper: dict, rec: dict) -> bool:
    for key in ("doi", "pmid"):
        if paper[key] and rec.get(key):
            return paper[key] == str(rec[key])
    years = (paper["year"], rec.get("year"))
    return normalize_text(rec.get("title")) == paper["title_norm"] and (None in years or abs(years[0] - years[1]) <= 1)


def get_abstracts(conn: sqlite3.Connection, actor: Actor, codes: list[str], *, http: Http | None = None,
                  finders: dict | None = None) -> dict:
    """Look up the abstracts these papers lack, by DOI, PMID or exact title. An abstract already saved is never touched."""
    if not isinstance(codes, list) or not all(isinstance(c, str) for c in codes):
        raise RuleViolation("Give the codes of the papers.")
    papers = [p for p in (get_paper_row(conn, c) for c in dict.fromkeys(codes)) if not p["abstract"]]
    wanted, later = papers[:MAX_LOOKUP], len(papers[MAX_LOOKUP:])
    email = contact_email((get_setting(conn, "openalex") or {}).get("email"))
    found: dict[str, str] = {}
    failed = []
    for key, finder in (finders or ABSTRACT_FINDERS).items():
        left = [p for p in wanted if p["code"] not in found]
        if not left or (key == "europepmc" and is_plain(conn)):       # it holds medicine and biology only
            continue
        try:
            records = finder(_http(http), left, email)
        except SourceError as e:
            failed.append(str(e))
            continue
        for p in left:
            text = next((r["abstract"] for r in records if clean(r.get("abstract")) and _same(p, r)), None)
            if text:
                found[p["code"]] = text
    for code, text in found.items():
        update_paper(conn, actor, code, abstract=text)
    return {"found": len(found), "not_found": len(wanted) - len(found), "later": later, "failed": failed}
