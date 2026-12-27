// Shapes returned by the Python API (thesis_studio/api.py).

export type Who = "me" | "claude" | "import" | "system";
export type CellStatus = "to_verify" | "verified" | "promising" | "dropped";
export type GateResult = "pass" | "fail" | "unknown";
export type GateOverall = "pass" | "fail" | "pending";
export type TopicStatus = "idea" | "candidate" | "shortlisted" | "finalist" | "chosen" | "dropped";
export type ScoreStatus = "unreviewed" | "reviewed" | "suggested" | "superseded" | "rejected";
export type EvidenceType = "systematic_review" | "review" | "primary" | "preprint" | "grey";
export type Role = "supports_need" | "names_gap" | "prior_work" | "method" | "against" | "context";

export interface Budget { applies?: boolean; amount_pkr: number | null; provisional: boolean; note?: string | null }

export interface Status {
  phase: string | null;
  next_step: string | null;
  counts: {
    papers: number; papers_staged?: number; topics: number; searches: number; research_gaps: number; decisions: number;
    open_questions: number; cells: Record<string, number>; topics_by_gate: Record<GateOverall, number>;
  };
  leaders_by_point_score: { code: string; title: string; point_score: number; cell: string | null }[];
  needs_attention: { scores_awaiting_review: number; topics_missing_scores: number; topics_with_pending_gate: number };
  weights: { name: string; status: string; weights: Record<string, number> };
  budget: Budget;
  deadlines: Deadline[];
  profile: { student: string; degree: string; programme: string; university: string; supervisor: string;
             country_name: string; currency: string; field_pack: string };
  note: string;
}

export interface Phase { id: number; name: string; period: string | null; status: "todo" | "next" | "current" | "done"; work: string | null; output: string | null; sort_order: number }
export interface Plan { current_phase: string | null; next_step: string | null; phases: Phase[] }

export interface Tier { key: string; label: string; definition: string | null; cost_note: string | null; sort_order: number }
export interface BodySystem { id: number; code: string; name: string; cross_cutting: number; sort_order: number }
export interface Cell {
  id: number; code: string; tier_key: string; system_id: number; examples: string | null; status: CellStatus;
  burden_note: string | null; research_volume_note: string | null; sample_sources_note: string | null;
  test_cost_note: string | null; summary: string | null; created_at: string; updated_at: string;
  tier_label: string; system_name: string; system_code: string; topic_count?: number; paper_count?: number;
}
export interface Framework { tiers: Tier[]; systems: BodySystem[]; cells: Cell[]; status_counts: Record<CellStatus, number>; map: MapInfo }

export interface EvidenceRow {
  role: Role; note: string | null; code: string; title: string; year: number | null; country: string | null;
  study_design: string | null; evidence_type: EvidenceType; doi: string | null; pmid: string | null;
  gap: string | null; gap_text: string | null;
}
export interface SearchRow {
  id: number; code: string; searched_on: string; tool: string; query: string; filters: string | null;
  hits: number | null; relevant: number | null; purpose: string | null; notes: string | null;
  topic: string | null; cell: string | null; is_disconfirmation: number; papers_linked: number; created_by: Who;
}
export interface TopicRow {
  code: string; title: string; cell: string | null; tier: string | null; system: string | null; design: string | null;
  route: string | null; status: TopicStatus; gate: GateOverall; point_score: number | null; scored: number;
  criteria: number; awaiting_review: number; cost_low_pkr: number | null; cost_high_pkr: number | null; cost_band: string | null;
  lens_items: string[];
}
export interface CellDetail extends Cell { evidence: EvidenceRow[]; topics: TopicRow[]; searches: SearchRow[]; gap_metrics: GapMetricsView | null }

export interface Paper {
  id: number; code: string; doi: string | null; pmid: string | null; pmcid: string | null; openalex_id: string | null;
  title: string; authors: string | null; year: number | null; journal: string | null; country: string | null;
  study_design: string | null; sample_size: string | null; host_species: string | null; key_findings: string | null;
  abstract: string | null; url: string | null; pdf_path: string | null; evidence_type: EvidenceType;
  source_tool: string | null; citation_key: string | null; zotero_key: string | null; tags: string[]; staged?: number;
  archived: number; created_at: string; created_by: Who; updated_at: string;
}
export interface PaperDetail extends Paper {
  gaps: { code: string; text: string; quote: string | null; gap_type: GapType | null }[];
  links: { role: Role; note: string | null; topic: string | null; cell: string | null; gap: string | null }[];
  found_by: string[];
}
export interface AddPaperResult {
  status: "created" | "merged" | "unchanged" | "possible_duplicate" | "conflict" | "error";
  code?: string; title?: string; message?: string; matches?: string; filled?: string[]; gaps_added?: string[];
}

type FindingsSource = "saved" | "abstract" | "model" | null;
export interface FindingsRow {
  code: string; title: string; authors: string | null; year: number | null; journal: string | null; abstract: string | null;
  aim: string | null; method: string | null; findings: string | null;
  aim_from: FindingsSource; method_from: FindingsSource; findings_from: FindingsSource;
  for_model: boolean;
}
export interface OfflineModel {
  supported: boolean; choice: "download" | "manual" | null; error: string | null;
  state: "ready" | "downloading" | "absent"; done: number; total: number;
}
export interface FoundPaper {
  title: string; doi?: string; pmid?: string; openalex_id?: string; authors?: string; year?: number; journal?: string;
  abstract?: string; url?: string; evidence_type?: EvidenceType; found_in: string[]; in_library: string | null;
}
export interface FoundPapers { query: string; missing: string[]; records: FoundPaper[] }

export interface CostItem {
  id?: number; category: string; description: string; quantity: number; unit_cost_low_pkr: number;
  unit_cost_high_pkr: number; source: string | null; is_quote: number | boolean; sort_order?: number;
  scales_with?: "samples" | "clusters" | null; per_unit?: number;
}
export interface Cost { low_pkr: number | null; high_pkr: number | null; band: string | null; basis: "breakdown" | "estimate" | null; quoted_share?: number; items: CostItem[] }
export interface GateCheckResult { key: string; label: string; mode: "judged" | "computed"; result: GateResult | null; justification: string | null; evidence: string | null; set_by: string | null; set_at: string | null }
export interface Gate { overall: GateOverall; checks: GateCheckResult[]; not_checked: { key: string; label: string; why: string }[] }
export interface Suggestion { value: number; justification: string; rubric_anchor: number | null; evidence: string[]; created_at: string }
export interface ScoreRow {
  key: string; label: string; weight: number; scored_by_rule: "anyone" | "me"; value: number | null;
  status: ScoreStatus | null; scored_by: "me" | "claude" | null; justification: string | null;
  rubric_anchor: number | null; evidence: string[]; suggestion: Suggestion | null;
}
export interface ScoresBlock { criteria: ScoreRow[]; point_score: number | null; missing: string[]; unreviewed: string[]; suggestions: string[] }
export interface TopicCard {
  code: string; title: string; research_question: string | null; question: string | null; pathogen: string | null; host_species: string | null;
  study_design: string | null; route: string | null; ai_gis_component: string | null; objectives: string | null;
  methods_summary: string | null; sample_availability: string | null; sample_cost_pkr: number | null;
  sample_source: string | null; sample_size_needed: string | null; duration_months: number | null;
  external_dependency: string | null; status: TopicStatus; status_reason: string | null; notes: string | null;
  archived: number; created_at: string; created_by: Who; updated_at: string;
  openalex_queries: Record<string, string>; variant_of: string | null;
  cell: { code: string; tier: string; tier_label: string; system: string; status: CellStatus } | null;
  lens_items: { code: string; name: string; status: string; lens_key: string; lens: string }[];
  sources: { code: string; kind: string; title: string; issuer: string | null; year: number | null; url: string | null; verified: number; role: string; note: string | null }[];
  cost: Cost; gate: Gate; scores: ScoresBlock; evidence: EvidenceRow[];
  budget: TopicBudget; opportunities: Opportunity[]; outputs: TopicOutput[]; novelty_check?: NoveltyCheck | null;
  searches: { code: string; searched_on: string; tool: string; query: string; hits: number | null; relevant: number | null; is_disconfirmation: number }[];
  disconfirmation_searches: number; gap_metrics: GapMetricsView | null;
  confidence: Confidence & { novelty_signal: number | null; novelty_flag: boolean };
  blocking: ("gate" | "framing" | "scores" | "minimum")[];
}

export interface Criterion {
  key: string; label: string; description: string | null; kind: string; scored_by: "anyone" | "me";
  floor: number | null; rubric: Record<string, string>; sort_order: number; active: number;
}
export interface GateCheck { key: string; label: string; description: string | null; mode: "judged" | "computed"; sort_order: number; active: number }
export interface WeightSet { id: number; name: string; status: "proposed" | "approved" | "archived"; is_active: number; note: string | null; created_at: string; created_by: string; weights: Record<string, number> }
export interface CostBand { band: string; min_pkr: number | null; max_pkr: number | null }
export interface RankingSettings {
  simulation: { runs: number; weight_jitter: number; seed: number; score_spread: { high: number; medium: number; low: number } };
  judgement: { model_share: number; finalists_min: number; finalists_max: number };
  confidence: { high_min_points: number; medium_min_points: number };
  evidence_weights: { systematic_review: number; review: number; primary: number; preprint: number; grey: number };
  evidence_recency: { years: number; old_factor: number };
  novelty_signal: { flag_gap: number };
  evidence_quality: { low: number; moderate: number; high: number; unappraised: number };
  research_rules: { require_framing: boolean };
}
export interface SettingsResponse {
  overview: { budget: Budget; cost_bands: CostBand[]; weights: { id: number; name: string; status: string; note: string | null; weights: Record<string, number> } };
  values: {
    budget?: Budget; cost_bands?: CostBand[]; topic_rules?: { require_promising_cell: boolean };
    openalex?: { enabled: boolean; email: string | null }; ui?: { theme?: "system" | "light" | "dark"; colour?: string; menu?: string };
    meta?: Record<string, string | null>;
  } & Partial<RankingSettings>;
  defaults: RankingSettings & { cost_bands: CostBand[] };
  weight_sets: WeightSet[]; criteria: Criterion[]; gate_checks: GateCheck[];
}

export interface Decision { id: number; code: string; decided_on: string; decision: string; rationale: string | null; topic: string | null; created_at: string; created_by: Who }
export interface Question { id: number; question: string; owner: string | null; status: "open" | "later" | "done"; answer: string | null; resolved_at: string | null; created_at: string; created_by: Who }
export interface Meeting { id: number; held_on: string; title: string; attendees: string | null; notes: string | null; action_items: string | null; created_at: string; created_by: Who }
export interface Change {
  id: number; at: string; actor: Who; channel: string; tool: string | null; source: string | null; reason: string | null;
  entity: string; entity_id: string; action: string; text: string; before: Record<string, unknown> | null; after: Record<string, unknown> | null;
}
export interface Review { topic: string; title: string; criterion: string; value: number; status: ScoreStatus; justification: string; created_at: string }

// ------------------------------------------------------------------ ranking (stage 3)
export type Level = "high" | "medium" | "low";
export interface ScoreConfidence { level: Level; points: number; reasons: string[] }
export interface Confidence { label: Level; value: number; by_criterion: Record<string, ScoreConfidence> }
export interface RankRow {
  position: number; code: string; title: string; cell: string | null; pathogen: string | null;
  point_score: number; expected_score: number; score_p05: number; score_p95: number;
  p_top: number | null; p_first: number | null; mean_rank: number; rank_p05: number; rank_p95: number;
  confidence: Confidence; novelty_flag: boolean; novelty_signal: number | null; unreviewed: string[];
  risk: { value: number; parts: Record<string, number> }; upside: number; contributions: Record<string, number>;
  model_part?: number; judgement_part?: number | null; combined?: number;
}
export interface NotRankedRow { code: string; title: string; reasons: string[]; point_score: number | null; confidence: Confidence; unreviewed: string[] }
export interface ProvisionalRow {
  code: string; title: string; position: number; provisional: true; blocking: string[]; point_score: number | null;
  score_range: [number, number]; unscored: string[]; confidence: Confidence;
}
export interface Tip { criterion: string; kind: "weight" | "score"; direction?: "up" | "down"; current: number; threshold: number; effect: string }
export interface PickReport {
  slot: "safe" | "ambitious" | "balanced" | "first" | "second" | "third"; slot_label: string; code: string; title: string; research_question: string | null;
  standing: string; why: string[]; risks: string[]; cost: { low_pkr: number | null; high_pkr: number | null; band: string | null; basis: string | null };
  samples: { availability: string | null; source: string | null; cost_per_sample_pkr: number | null };
  key_papers: { code: string; title: string; year: number | null; role: Role }[];
  outputs: { kind: string; kind_label: string; title: string; target: string | null; due: string | null; status: string }[];
  opportunities: { code: string; title: string; kind_label: string; status: string; deadline: string | null; amount_pkr: number | null }[];
  what_would_change_it: string[]; questions_for_supervisor: string[]; risk_index: number; confidence: Level; combined: number | null;
}
export interface RankingResult {
  criteria: string[]; weights: Record<string, number>;
  params: { runs: number; weight_jitter: number; spread: Record<Level, number>; seed: number; top_k: number; model_share: number; finalists_max: number; budget_pkr: number | null; floors: Record<string, number> };
  ranked: RankRow[]; not_ranked: NotRankedRow[]; provisional?: ProvisionalRow[]; tipping: Record<string, Tip[]>; finalists: string[];
  judgement: { complete: boolean; missing: [string, string][]; priorities: Record<string, number>; cr: number | null; consistent: boolean | null; pairs_total: number };
  final_three: { ready: boolean; reasons: string[]; notes: string[]; uses_your_judgement: boolean;
    picks: { slot: string; code: string; conflict: string | null; combined: number }[]; report?: PickReport[] };
  weight_set: { id: number; name: string; status: string }; labels: Record<string, string>;
  dropped: { code: string; title: string }[]; comparisons: { a: string; b: string; preference: number; note: string | null; at: string }[];
  inputs_hash: string; budget: Budget;
}
export interface GapMetricsView {
  fetched_at: string; query_core: string; query_method: string | null; counts: Record<string, number | null>;
  by_year: Record<string, number>; saturation: number | null; parts: Record<string, number>; novelty_signal: number | null; no_score: string | null;
  source?: string; query_warnings?: string[]; disputed?: boolean; dispute_reason?: string | null;
  disputed_at?: string | null; disputed_by?: string | null;
}
export interface NoveltyCheck {
  code: string; created_at: string; query: string; years: string; query_warnings: string[];
  home: { country: string | null; region: string | null };
  sources: { source: string; key: string; status: string; total: number | null; home_total: number | null;
             region_total: number | null; scope: string; comparable: boolean; error: string | null }[];
  overlap: { records_compared: Record<string, number>; union: number; in_every_source: number; only_in: Record<string, number>; note: string };
  disagreement: string[]; headline: string;
  not_machine_queryable: { source: string; why: string; last_manual_sweep: string | null }[];
}
export interface Snapshot { id: number; run_at: string; label: string | null; inputs_hash: string; created_by: Who; top: string[]; top_k: number; final_three: string[] }
export interface Backup { name: string; size: number; modified: number }
export interface Paths { thesis: string; hub_html: string; has_hub?: boolean; papers: string; exports: string; backups: string }

// ---------------------------------------------------------------- second round: profile, fields, opportunities
export type GapType = "evidence" | "knowledge" | "practical" | "methodological" | "empirical" | "theoretical" | "population";
export interface MapInfo {
  field_pack: string | null; label: string | null; name: string | null; title: string | null; intro: string | null;
  rows_label: string | null; columns_label: string | null;
}
export interface Profile {
  student: string; degree: string; programme: string; university: string; department: string; supervisor: string;
  country: string; currency: string; region_label: string; regions: string[]; field_pack: string; skills: string;
  goal: string; onboarded: boolean; country_name: string; world_region: string; map?: MapInfo;
  /** The month the thesis must be finished, such as 2027-06, or "" when not known. */
  finish_by: string;
  /** The degree and its subject in words, such as "Bachelor's, History". */
  studies: string;
  /** The field has no topic map, lenses, method check, sample size, evidence map or novelty signal. */
  plain: boolean;
  field_change_blockers?: string[];
}
export interface PackSummary { key: string; label: string; covers: string; intro: string; map_title: string | null }
export interface Country { code: string; name: string; currency: string; region: string }
export interface SetupInfo {
  set_up: boolean; profile: Profile; packs: PackSummary[]; countries: Country[]; degrees: string[];
  subnational: Record<string, { label: string; regions: string[] }>;
  features?: { data_page: boolean };
}
export interface Deadline { code: string; title: string; kind_label: string; deadline: string; days_left: number; status_label: string; topics: string[]; url: string | null }
export interface Opportunity {
  id: number; code: string; kind: string; kind_label: string; title: string; provider: string | null; url: string | null;
  amount_pkr: number | null; deadline: string | null; days_left: number | null; status: string; status_label: string;
  eligibility: string | null; notes: string | null; archived: number; topics: string[]; created_by: Who;
}
export interface OpportunityList { items: Opportunity[]; kinds: Record<string, string>; statuses: Record<string, string> }
export interface TopicOutput {
  id?: number; kind: string; kind_label?: string; title: string; target: string | null; due: string | null;
  status: string; notes: string | null;
}
export interface TopicBudget { applies?: boolean; base: number | null; secured: number; total: number | null }
export interface GapSummary {
  total: number; by_type: Record<string, number>;
  items: { code: string; text: string; gap_type: GapType | null; paper: string; year: number | null }[];
}
export interface GapTypeInfo { label: string; meaning: string; example: string }

// The decision behind the Compare page and the page exported for the supervisor (services/decision.py).
export type GivenBy = "me" | "claude_accepted" | "claude_unreviewed";
export interface DecisionScore {
  key: string; label: string; weight: number; value: number | null; reason: string | null; given_by: GivenBy | null; papers: string[];
}
export interface DecisionCheck { label: string; result: "fail" | "open" | "not_checked"; why: string }
export interface DecisionTopic {
  code: string; title: string; question: string | null; status: TopicStatus; standing: "ranked" | "provisional" | "not_ranked";
  confidence: Level; risk: number; scored: number; criteria: number; total: number | null; range: [number, number] | null;
  scores: DecisionScore[]; missing: string[]; checks: DecisionCheck[]; cost: string; samples: string | null;
}
export interface WhyNotPoint { label: string; points: number; reason: string; given_by: GivenBy; text: string }
export interface WhyNot {
  code: string; title: string; verdict: string; close: boolean; behind: WhyNotPoint[]; ahead: WhyNotPoint[];
  checks: DecisionCheck[]; missing: string[];
}
export interface Decision {
  date: string; leader: string | null; summary: string; topics: DecisionTopic[]; why_not: WhyNot[];
  dropped: { code: string; title: string; reason: string | null }[];
  papers: { code: string; title: string; year: number | null; link: string | null; reference: string }[];
}
