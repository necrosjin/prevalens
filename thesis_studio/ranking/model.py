"""Plain inputs for the ranking engine. The service layer builds these from the database; the engine
never touches the database, so every rule can be tested with hand-made topics."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping


@dataclass(frozen=True)
class EvidenceItem:
    evidence_type: str          # systematic_review, review, primary, preprint, grey
    year: int | None = None
    risk_of_bias: str | None = None     # low | moderate | high from the paper's appraisal; None = not appraised


@dataclass(frozen=True)
class ScoreInput:
    value: float
    reviewed: bool = False      # set or accepted by the student
    self_scored: bool = False   # a criterion only the student scores (their interest)
    evidence: tuple[EvidenceItem, ...] = ()


@dataclass(frozen=True)
class TopicInput:
    code: str
    title: str = ""
    gate: str = "pending"                       # pass | fail | pending
    scores: Mapping[str, ScoreInput] = field(default_factory=dict)
    cell: str | None = None
    pathogen: str | None = None
    lens_items: tuple[str, ...] = ()            # codes of the lens items the topic is built on
    disconfirmation_searches: int = 0
    novelty_signal: float | None = None
    cost_high_pkr: float | None = None
    sample_availability: str | None = None      # easy | moderate | hard
    external_dependency: bool = False
    duration_months: float | None = None
    route: str | None = None                    # data | field | lab | mixed
    framing: str | None = None                  # fits | caution | not_checked | does_not_fit | incomplete | None (not framed)
    framing_note: str | None = None


@dataclass(frozen=True)
class Params:
    weights: Mapping[str, float]
    floors: Mapping[str, float] = field(default_factory=dict)
    budget_pkr: float | None = None
    current_year: int = 2026
    evidence_weights: Mapping[str, float] = field(default_factory=lambda: {
        "systematic_review": 2.0, "review": 1.0, "primary": 1.0, "preprint": 0.5, "grey": 0.3})
    recency_years: int = 5
    quality_factors: Mapping[str, float] = field(default_factory=lambda: {
        "low": 1.0, "moderate": 0.8, "high": 0.5, "unappraised": 1.0})
    require_framing: bool = False               # the app turns this on (setting research_rules)
    old_factor: float = 0.6
    high_min_points: float = 4.0
    medium_min_points: float = 2.0
    runs: int = 10_000
    weight_jitter: float = 0.30
    spread: Mapping[str, float] = field(default_factory=lambda: {"high": 0.5, "medium": 1.0, "low": 1.5})
    seed: int = 20261127
    top_k: int = 3
    novelty_flag_gap: float = 2.0
    finalists_min: int = 6
    finalists_max: int = 8
    model_share: float = 0.6
    risk_weights: Mapping[str, float] = field(default_factory=lambda: {
        "cost": 0.30, "samples": 0.25, "dependency": 0.20, "timeline": 0.15, "route": 0.10})
    upside_criteria: tuple[str, ...] = ("novelty", "publishability", "phd_fit")
    # Words only, so they stay out of repr(), which identifies the numbers behind a saved ranking.
    labels: Mapping[str, str] = field(default_factory=dict, repr=False)      # criterion names, for the reasons
    appraisal: bool = field(default=True, repr=False)                        # whether the student can appraise papers
