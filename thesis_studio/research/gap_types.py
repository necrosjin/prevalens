"""The seven types of research gap (Miles, 2017), used to label the gaps papers state.

Miles DA. A taxonomy of research gaps: identifying and defining the seven research gaps. Doctoral Student
Workshop: Finding Research Gaps, Research Methods and Strategies. Dallas, Texas, 2017.

Naming the type helps a student say exactly what their thesis adds: a gap is not just "little is known".
"""
from __future__ import annotations

GAP_TYPES: dict[str, dict[str, str]] = {
    "evidence": {
        "label": "Evidence gap",
        "meaning": "Published findings disagree, or a result is accepted without enough evidence behind it.",
        "example": "Studies report very different resistance rates for the same organism and setting."},
    "knowledge": {
        "label": "Knowledge gap",
        "meaning": "Something has simply not been studied, or the expected results were never reported.",
        "example": "No study has described the microbiome of this fish species."},
    "practical": {
        "label": "Practical-knowledge gap",
        "meaning": "What practitioners do differs from what research recommends, or practice has never been studied.",
        "example": "Guidelines advise culture before treatment, but clinics prescribe without it."},
    "methodological": {
        "label": "Methodological gap",
        "meaning": "The question has been studied with weak or limited methods; a better method could change the answer.",
        "example": "All prevalence estimates rely on one test with poor sensitivity."},
    "empirical": {
        "label": "Empirical gap",
        "meaning": "A claim or model has not been tested with data, or not in this place or setting.",
        "example": "A risk model built elsewhere has never been checked against local data."},
    "theoretical": {
        "label": "Theoretical gap",
        "meaning": "Theory does not explain an observed result, or a theory has not been applied to this problem.",
        "example": "No model explains why the pathogen persists through the dry season."},
    "population": {
        "label": "Population gap",
        "meaning": "A group, species, host or region is missing or under-represented in the research.",
        "example": "Studies cover cattle but not buffalo, or cities but not rural areas."},
}


def check(value: str | None) -> str | None:
    """A gap type key, from a key or a label; None for blank. Unknown values raise ValueError."""
    v = (value or "").strip().lower().replace("-", " ").replace("_", " ")
    if not v:
        return None
    for key, d in GAP_TYPES.items():
        if v in (key, d["label"].lower().replace("-", " "), d["label"].lower().replace("-", " ").replace(" gap", "")):
            return key
    raise ValueError(f"Gap type must be one of: {', '.join(GAP_TYPES)} (got {value!r}).")
