import { useState, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import type { Change, CostItem, Criterion, GateCheckResult, GateResult, ScoreConfidence, ScoreRow, SettingsResponse, Status, TopicCard, TopicStatus } from "../api/types";
import { ConfidenceBadge, GapMetricsCard, NoveltyCheckCard } from "../components/gaps";
import { Badge, Dots, Empty, ErrorBox, Field, Loading, Long, Meter, Modal, Section, Tabs } from "../components/ui";
import { Icon } from "../components/Icon";
import { EvidenceList, LinkEvidenceModal } from "../components/evidence";
import { LogSearchModal } from "../components/papers";
import { FieldScanTab, FramingBadge, QuestionDesignTab, SampleSizeTab, type FramingResponse } from "../components/research";
import { LinkSourceModal } from "./Lenses";
import { OutputsFundingTab } from "../components/outputs";
import { FindingsTable } from "../components/findingsTable";
import { FindPapers } from "../components/findPapers";
import { ChangeRow } from "../components/ChangeRow";
import { GATE, GATE_RESULT, TOPIC_STATUS, currency, date, pkr, pkrRange, score, splitCodes, tierTone, titleCase } from "../lib/format";
import { useAction, useData } from "../lib/hooks";
import { METHOD_NOT_CHECKED, useProfile } from "../lib/profile";

type Tab = "overview" | "design" | "sample" | "scores" | "gate" | "cost" | "outputs" | "evidence" | "findings" | "field" | "history";

export function TopicPage() {
  const { code = "" } = useParams();
  const { data: t, isLoading, error } = useData<TopicCard>(["topic", code], `/api/topics/${code}`);
  const plain = useProfile()?.plain;
  const [tab, setTab] = useState<Tab>("overview");
  const [modal, setModal] = useState<null | "edit" | "status">(null);
  const archive = useAction((archived: boolean) => api.patch(`/api/topics/${code}`, { archived }), "Saved");
  if (isLoading) return <div className="page"><Loading /></div>;
  if (error || !t) return <div className="page"><ErrorBox error={error} /></div>;
  const s = t.scores;
  const scored = s.criteria.filter((c) => c.value !== null && c.weight > 0).length;
  const weighted = s.criteria.filter((c) => c.weight > 0).length;
  const gateOpen = t.gate.checks.filter((c) => c.result !== "pass" && c.result !== "fail").length;
  const gateFailed = t.gate.checks.filter((c) => c.result === "fail").length;
  // The ranking engine says what holds the topic back (t.blocking); this only words it.
  const chips: Record<TopicCard["blocking"][number], [string, Tab, string][]> = {
    gate: [
      ...(gateFailed ? [[`${gateFailed} feasibility ${gateFailed === 1 ? "check" : "checks"} failed`, "gate", "bad"] as [string, Tab, string]] : []),
      ...(gateOpen ? [[`${gateOpen} feasibility ${gateOpen === 1 ? "check" : "checks"} still open`, "gate", ""] as [string, Tab, string]] : []),
    ],
    framing: [["Question and design to settle", "design", ""]],
    scores: [[`${s.missing.length} ${s.missing.length === 1 ? "criterion" : "criteria"} not scored`, "scores", ""]],
    minimum: [["A score is below its minimum", "scores", "bad"]],
  };
  const todo = t.blocking.flatMap((b) => chips[b]);
  const go = (to: Tab) => { setTab(to); setTimeout(() => document.querySelector(".topic-tabs")?.scrollIntoView({ block: "start" }), 40); };
  return (
    <div className="page topic-page">
      <Link to="/topics" className="small row" style={{ gap: 4, marginBottom: 14 }}><Icon name="back" size={14} />Topics</Link>
      <header className="topic-hero">
        <div className="row wrap between" style={{ gap: 12 }}>
          <span className="kicker">{t.code} · Topic</span>
          <div className="row wrap" style={{ gap: 8 }}>
            <FindPapers key={t.code} code={t.code} linked={t.evidence.map((e) => e.code)} />
            <button className={`status-pill st-${t.status}`} onClick={() => setModal("status")} title="Change the status">{TOPIC_STATUS[t.status]}<Icon name="edit" size={12} /></button>
            <button className="btn btn-sm" onClick={() => setModal("edit")}><Icon name="edit" size={14} />Edit</button>
            <button className="btn btn-sm btn-ghost" disabled={archive.busy} onClick={() => archive.run(!t.archived).catch(() => {})}
              title={t.archived ? "Bring the topic back" : "Hide it from lists and the ranking; nothing is deleted"}>
              {t.archived ? "Restore" : "Archive"}</button>
          </div>
        </div>
        <h1 className="title">{t.title}</h1>
        {(t.cell || t.lens_items.length > 0) && (
          <div className="topic-builton">
            <span className="tiny muted">Built on</span>
            {t.cell && <Link to={`/map/${t.cell.code}`} className="builton-chip"><span className="mono">{t.cell.code}</span> {t.cell.system}
              {t.cell.tier_label && <span className="muted"> · {t.cell.tier_label}</span>}</Link>}
            {t.lens_items.map((i) => <Link key={i.code} to="/lenses" className={`builton-chip ${i.status === "promising" ? "ok" : ""}`} title={i.name}>
              <span className="mono">{i.code}</span> {i.name}</Link>)}
          </div>
        )}
        <div className="rq">
          <span className="kicker">Research question</span>
          {t.question ? <p>{t.question}</p>
            : plain ? <p className="muted">Not written yet. <button className="link-btn" onClick={() => setModal("edit")}>Write it</button></p>
            : <p className="muted">Not written yet. <button className="link-btn" onClick={() => go("design")}>Frame it on Question &amp; design</button></p>}
        </div>
      </header>
      {!!t.archived && <div className="callout warn small" style={{ marginBottom: 18 }}>This topic is archived: it is left out of the lists and the ranking. Nothing was deleted.</div>}

      {plain && <div className="callout warn small" style={{ marginBottom: 18 }}>{METHOD_NOT_CHECKED}</div>}
      <div className="topic-stats card">
        <button onClick={() => go("scores")}>
          <span className="kicker">Weighted score</span>
          <span className="stat-value">{s.point_score !== null ? score(s.point_score) : "—"}<small className="muted"> / 100</small></span>
          <Meter value={s.point_score} />
          <span className="small muted row" style={{ gap: 6 }}>{s.point_score === null ? `${scored} of ${weighted} scored` : s.unreviewed.length ? `${s.unreviewed.length} unreviewed` : "All reviewed"}
            {Object.keys(t.confidence.by_criterion).length > 0 && <ConfidenceBadge level={t.confidence.label} title="Confidence in the scores" />}</span>
        </button>
        <button onClick={() => go("gate")}>
          <span className="kicker">Feasibility gate</span>
          <span className="row wrap" style={{ gap: 6 }}><Badge tone={GATE[t.gate.overall].tone} dot>{GATE[t.gate.overall].label}</Badge>{!plain && <FramingBadge code={t.code} />}</span>
          <span className="gate-dots" aria-hidden="true">{t.gate.checks.map((c) => <i key={c.key} className={c.result ?? "none"} title={`${c.label}: ${c.result ?? "not set"}`} />)}</span>
          <span className="small muted">{t.gate.checks.filter((c) => c.result === "pass").length} of {t.gate.checks.length} checks passed{t.gate.not_checked.length > 0 && " · cost not checked"}</span>
        </button>
        <button onClick={() => go("cost")}>
          <span className="kicker">Estimated cost</span>
          <span className="stat-value small-value">{pkrRange(t.cost.low_pkr, t.cost.high_pkr)}</span>
          <span className="small muted">{t.cost.band ? `${t.cost.band} band · ` : ""}{t.cost.basis === "breakdown" ? "from the breakdown" : t.cost.basis === "estimate" ? "rough estimate" : "add a breakdown"}</span>
        </button>
        <button onClick={() => go("evidence")}>
          <span className="kicker">Evidence</span>
          <span className="stat-value">{new Set(t.evidence.map((e) => e.code)).size}<small className="muted"> papers</small></span>
          <span className="small muted">{t.searches.length} searches · {t.disconfirmation_searches} disconfirmation</span>
        </button>
      </div>

      {todo.length > 0 && (
        <div className="topic-todo">
          <span className="small strong">Before it can be ranked</span>
          {todo.map(([label, to, tone]) => <button key={label} className={`todo-chip ${tone}`} onClick={() => go(to)}>{label}<Icon name="expand" size={12} /></button>)}
        </div>
      )}
      <div className="topic-tabs">
      <Tabs value={tab} onChange={setTab} tabs={[
        { id: "overview", label: "Overview" },
        ...(plain ? [] : [{ id: "design" as const, label: "Question & design" }, { id: "sample" as const, label: "Sample size" }]),
        { id: "scores", label: "Scores", count: s.unreviewed.length + s.suggestions.length || undefined },
        { id: "gate", label: "Gate" },
        { id: "cost", label: "Cost", count: t.cost.items.length || undefined },
        { id: "outputs", label: "Outputs & funding", count: (t.outputs.length + t.opportunities.length) || undefined },
        { id: "evidence", label: "Evidence", count: t.evidence.length },
        { id: "findings", label: "Findings" },
        { id: "field", label: "Who's working on it" },
        { id: "history", label: "History" },
      ]} />
      </div>
      {tab === "overview" && <Overview t={t} />}
      {tab === "design" && <QuestionDesignTab code={t.code} />}
      {tab === "sample" && <SampleSizeTab code={t.code} />}
      {tab === "field" && <FieldScanTab code={t.code} defaultQuery={t.openalex_queries.core ?? null} />}
      {tab === "scores" && <Scores t={t} />}
      {tab === "gate" && <GateTab t={t} />}
      {tab === "cost" && <CostTab t={t} />}
      {tab === "outputs" && <OutputsFundingTab t={t} />}
      {tab === "evidence" && <EvidenceTab t={t} />}
      {tab === "findings" && <FindingsTable topic={t.code} />}
      {tab === "history" && <TopicHistory code={t.code} />}
      {modal === "edit" && <EditTopic t={t} onClose={() => setModal(null)} />}
      {modal === "status" && <StatusModal t={t} onClose={() => setModal(null)} />}
    </div>
  );
}

// ------------------------------------------------------------------ overview
function Facts({ rows }: { rows: [string, ReactNode][] }) {
  const shown = rows.filter(([, v]) => v !== null && v !== undefined && v !== "" && v !== false);
  if (!shown.length) return <div className="small muted">Nothing recorded yet.</div>;
  return <dl className="facts">{shown.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>;
}

function Overview({ t }: { t: TopicCard }) {
  const [linking, setLinking] = useState(false);
  const checked = useAction((code: string) => api.patch(`/api/sources/${code}`, { verified: true }), "Marked as checked");
  const plain = useProfile()?.plain;
  const bare = plain && !t.objectives && !t.methods_summary && !t.notes;
  return (
    <div className={`overview-grid ${bare ? "bare" : ""}`}>
      <div className="stack">
        {!plain && <div className="card stack">
          <h3 className="card-title">The study</h3>
          <Facts rows={[
            ["Pathogen or disease", t.pathogen], ["Host species", t.host_species], ["Study design", t.study_design],
            ["Route", t.route && titleCase(t.route)], ["Methods or skills", t.ai_gis_component],
            [t.cell ? (t.cell.tier_label ? "Map column" : "Tier") : "", t.cell && <Badge tone={tierTone(t.cell.tier)}>{t.cell.tier_label}</Badge>],
          ]} />
        </div>}
        {bare && (
          <Empty title="No plan written yet">Press Edit to add objectives, how you would do the work, and notes.</Empty>
        )}
        {(t.objectives || t.methods_summary) && (
          <div className="card stack">
            {t.objectives && <div><h3 className="card-title">Objectives</h3><Long className="prose reading" text={t.objectives} /></div>}
            {t.methods_summary && <div><h3 className="card-title">Methods</h3><Long className="prose reading" text={t.methods_summary} /></div>}
          </div>
        )}
        {t.notes && <div className="card"><h3 className="card-title">Notes</h3><Long className="prose reading small" text={t.notes} /></div>}
      </div>
      <div className="stack">
        <div className="card stack">
          <h3 className="card-title">{plain ? "Timing" : "Samples and timing"}</h3>
          <Facts rows={[
            ...(plain ? [] : [["Samples", t.sample_availability && titleCase(t.sample_availability)], ["Source", t.sample_source],
              ["Cost per sample", t.sample_cost_pkr !== null ? pkr(t.sample_cost_pkr) : null],
              ["Sample size", t.sample_size_needed]] as [string, ReactNode][]),
            ["Duration", t.duration_months ? `${t.duration_months} months` : null],
            ["Depends on", t.external_dependency],
          ]} />
        </div>
        <div className="card stack">
          <div className="row between"><h3 className="card-title">Other sources</h3>
            <button className="btn btn-sm" onClick={() => setLinking(true)}><Icon name="link" size={13} />Link a source</button></div>
          {t.sources.length ? t.sources.map((src) => <div key={src.code + src.role} className="small"><span className="mono">{src.code}</span> {src.title}
            {src.issuer ? <span className="muted"> · {src.issuer}</span> : null}{!src.verified && <> <Badge tone="tone-warn">not checked</Badge>
              {plain && <> <button className="link-btn" disabled={checked.busy} onClick={() => checked.run(src.code).catch(() => {})}>I have checked it</button></>}</>}</div>)
            : <div className="small muted">Plans, priority lists or datasets that support this topic.</div>}
        </div>
        <div className="card stack">
          <h3 className="card-title">Record</h3>
          <Facts rows={[
            ["Status", <>{TOPIC_STATUS[t.status]}{t.status_reason && <span className="muted"> · {t.status_reason}</span>}</>],
            ["Variant of", t.variant_of && <Link to={`/topics/${t.variant_of}`}>{t.variant_of}</Link>],
            ["OpenAlex query", t.openalex_queries.core && <span className="mono query">{t.openalex_queries.core}</span>],
            ["Created", date(t.created_at)],
          ]} />
        </div>
      </div>
      {linking && <LinkSourceModal target={{ topic: t.code }} onClose={() => setLinking(false)} />}
    </div>
  );
}

// ------------------------------------------------------------------ scores
function Scores({ t }: { t: TopicCard }) {
  const settings = useData<SettingsResponse>(["settings"], "/api/settings");
  const [editing, setEditing] = useState<ScoreRow | null>(null);
  const review = useAction((b: { criterion: string; accept: boolean }) =>
    api.post(`/api/topics/${t.code}/scores/${b.criterion}/review`, { accept: b.accept }), "Review saved");
  const totalWeight = t.scores.criteria.reduce((n, c) => n + c.weight, 0) || 1;
  const criteria = settings.data?.criteria ?? [];
  return (
    <div className="stack">
      {t.scores.missing.length > 0 && <div className="callout warn small">
        Not ranked until every weighted criterion is scored. Missing: {t.scores.missing.map((k) => t.scores.criteria.find((c) => c.key === k)?.label ?? k).join(", ")}.
      </div>}
      <div className="table-wrap">
        <table className="table">
          <thead><tr><th>Criterion</th><th>Score</th><th>Confidence</th><th>Why</th><th /></tr></thead>
          <tbody>
            {t.scores.criteria.map((c) => (
              <ScoreLine key={c.key} c={c} share={(c.weight / totalWeight) * 100} conf={t.confidence.by_criterion[c.key]}
                onEdit={() => setEditing(c)}
                onReview={(accept) => review.run({ criterion: c.key, accept }).catch(() => {})} />
            ))}
          </tbody>
        </table>
      </div>
      <div className="small muted">Weights come from the active weight set in Settings. Claude's scores count straight away but stay marked until you accept or reject them; your own scores are always reviewed.</div>
      {editing && <ScoreModal topic={t.code} row={editing} criterion={criteria.find((c) => c.key === editing.key)} onClose={() => setEditing(null)} />}
    </div>
  );
}

function ScoreLine({ c, share, conf, onEdit, onReview }: {
  c: ScoreRow; share: number; conf?: ScoreConfidence; onEdit: () => void; onReview: (accept: boolean) => void;
}) {
  const statusBadge = c.status === "reviewed" ? <Badge tone="tone-ok">Reviewed</Badge>
    : c.status === "unreviewed" ? <Badge tone="tone-intermediate">Unreviewed</Badge> : <Badge>{c.weight ? "Not scored" : "Not needed"}</Badge>;
  return (
    <>
      <tr>
        <td style={{ width: 200 }}>
          <div className="strong">{c.label}</div>
          <div className="small muted">{c.weight ? `${Math.round(share)}% of the total` : "Not weighted"}{c.scored_by_rule === "me" ? " · you only" : ""}</div>
        </td>
        <td className="nowrap" style={{ width: 130 }}>
          <div><Dots value={c.value} /> <span className="strong" style={{ marginLeft: 6 }}>{score(c.value)}</span></div>
          <div style={{ marginTop: 6 }}>{statusBadge}</div>
        </td>
        <td style={{ width: 170 }}>
          {conf ? <>
            <ConfidenceBadge level={conf.level} />
            <div className="tiny muted clamp-3" style={{ marginTop: 4 }} title={conf.reasons.join(" · ")}>{conf.reasons.join(" · ")}</div>
          </> : <span className="muted small">—</span>}
        </td>
        <td style={{ minWidth: 340 }}>
          {c.justification ? <Long className="small" text={c.justification} /> : <span className="muted small">—</span>}
          {c.evidence.length > 0 && <div className="row wrap" style={{ gap: 6, marginTop: 4 }}>
            {c.evidence.map((p) => <Link key={p} to={`/papers/${p}`} className="mono small">{p}</Link>)}
            {c.rubric_anchor !== null && <span className="small muted">rubric step {c.rubric_anchor}</span>}
          </div>}
        </td>
        <td className="nowrap" style={{ width: 1, textAlign: "right" }}>
          {c.status === "unreviewed" && !c.suggestion && <>
            <button className="btn btn-sm" onClick={() => onReview(true)} title="Accept Claude's score"><Icon name="check" size={14} /></button>{" "}
            <button className="btn btn-sm btn-danger" onClick={() => onReview(false)} title="Reject Claude's score"><Icon name="x" size={14} /></button>{" "}
          </>}
          <button className="btn btn-sm" onClick={onEdit}>{c.value === null ? "Score" : "Change"}</button>
        </td>
      </tr>
      {c.suggestion && (
        <tr>
          <td colSpan={5} style={{ background: "var(--intermediate-soft)" }}>
            <div className="row top">
              <div style={{ flex: 1 }} className="small">
                Suggested: <strong>{score(c.suggestion.value)}</strong> instead of your {score(c.value)}: {c.suggestion.justification}
                {c.suggestion.evidence.length > 0 && <> ({c.suggestion.evidence.join(", ")})</>}
              </div>
              <button className="btn btn-sm" onClick={() => onReview(true)}>Accept</button>
              <button className="btn btn-sm btn-danger" onClick={() => onReview(false)}>Keep mine</button>
            </div>
          </td>
        </tr>
      )}
    </>
  );
}

function ScoreModal({ topic, row, criterion, onClose }: { topic: string; row: ScoreRow; criterion?: Criterion; onClose: () => void }) {
  const [value, setValue] = useState<number>(row.value ?? 3);
  const [anchor, setAnchor] = useState<number | null>(row.rubric_anchor);
  const [why, setWhy] = useState(row.scored_by === "me" ? row.justification ?? "" : "");
  const [evidence, setEvidence] = useState(row.evidence.join(", "));
  const save = useAction((b: object) => api.put(`/api/topics/${topic}/scores/${row.key}`, b), `${row.label} scored`);
  const rubric = criterion?.rubric ?? {};
  return (
    <Modal title={row.label} subtitle={criterion?.description ?? undefined} onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!why.trim() || save.busy}
          onClick={() => save.run({ value, justification: why, rubric_anchor: anchor, evidence: splitCodes(evidence) }).then(onClose, () => {})}>
          Save score</button>
      </>}>
      <div className="stack">
        {Object.keys(rubric).length > 0 && (
          <div className="panel rubric">
            {Object.entries(rubric).sort(([a], [b]) => Number(a) - Number(b)).map(([step, text]) => (
              <div key={step} style={{ display: "contents", cursor: "pointer" }} onClick={() => { setValue(Number(step)); setAnchor(Number(step)); }}>
                <span className="step">{step}</span>
                <span style={{ fontWeight: anchor === Number(step) ? 600 : 400 }}>{text}</span>
              </div>
            ))}
          </div>
        )}
        <div className="form-grid">
          <Field label="Score (0–5)">
            <select value={value} onChange={(e) => setValue(Number(e.target.value))}>
              {Array.from({ length: 11 }, (_, i) => i / 2).map((v) => <option key={v} value={v}>{v}</option>)}
            </select>
          </Field>
          <Field label="Rubric step it matches">
            <select value={anchor ?? ""} onChange={(e) => setAnchor(e.target.value === "" ? null : Number(e.target.value))}>
              <option value="">—</option>
              {[0, 1, 2, 3, 4, 5].map((v) => <option key={v} value={v}>{v}</option>)}
            </select>
          </Field>
          <Field label="Why" full><textarea value={why} onChange={(e) => setWhy(e.target.value)} placeholder="The reason you would give your supervisor" /></Field>
          <Field label="Supporting papers" hint="Optional for your scores. Codes such as P-0003." full>
            <input type="text" value={evidence} onChange={(e) => setEvidence(e.target.value)} />
          </Field>
        </div>
      </div>
    </Modal>
  );
}

// ------------------------------------------------------------------ gate
function GateTab({ t }: { t: TopicCard }) {
  const [editing, setEditing] = useState<GateCheckResult | null>(null);
  return (
    <div className="stack">
      <div className={`callout ${t.gate.overall === "fail" ? "bad" : t.gate.overall === "pending" ? "warn" : ""} small`}>
        {t.gate.overall === "pass" ? `Every check ${t.gate.not_checked.length ? "that was made " : ""}passed: the gate does not hold this topic back.`
          : t.gate.overall === "fail" ? "At least one check failed. This topic is kept but not ranked."
            : "Some checks are unknown or not yet assessed. Unknown is never treated as a pass."}
      </div>
      <div className="table-wrap">
        <table className="table">
          <thead><tr><th>Check</th><th>Result</th><th>Why</th><th /></tr></thead>
          <tbody>
            {t.gate.checks.map((c) => (
              <tr key={c.key}>
                <td style={{ width: 300 }}><div className="strong">{c.label}</div>{c.mode === "computed" && <div className="small muted">Worked out from {c.key === "timeline" ? "your finish date and the topic's duration" : "the cost and the budget"}.
                  {c.result === "fail" && (c.key === "timeline" ? " To change it, press Edit and plan a shorter topic, or move your finish date in Settings." : " To change it, lower the cost on the Cost tab, or change the budget in Settings.")}</div>}</td>
                <td className="nowrap" style={{ width: 120 }}>{c.result ? <Badge tone={GATE_RESULT[c.result].tone} dot>{GATE_RESULT[c.result].label}</Badge> : <Badge>Not assessed</Badge>}</td>
                <td>
                  {c.justification ? <Long className="small" text={c.justification} /> : <span className="muted small">—</span>}
                  {c.evidence && <div className="small muted" style={{ marginTop: 4 }}>{c.evidence}</div>}
                </td>
                <td style={{ width: 90, textAlign: "right" }}>
                  {c.mode === "judged" && <button className="btn btn-sm" onClick={() => setEditing(c)}>Set</button>}
                </td>
              </tr>
            ))}
            {t.gate.not_checked.map((c) => (
              <tr key={c.key}>
                <td><div className="strong">{c.label}</div></td>
                <td className="nowrap"><Badge>Not checked</Badge></td>
                <td className="small" colSpan={2}>{c.why}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {editing && <GateModal topic={t.code} check={editing} onClose={() => setEditing(null)} />}
    </div>
  );
}

function GateModal({ topic, check, onClose }: { topic: string; check: GateCheckResult; onClose: () => void }) {
  const plain = useProfile()?.plain;
  const [result, setResult] = useState<GateResult>(check.result ?? "unknown");
  const [why, setWhy] = useState(check.justification ?? "");
  const [evidence, setEvidence] = useState(check.evidence ?? "");
  const save = useAction((b: object) => api.put(`/api/topics/${topic}/gate/${check.key}`, b), "Gate check saved");
  return (
    <Modal title={check.label} onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!why.trim() || save.busy}
          onClick={() => save.run({ result, justification: why, evidence: evidence || null }).then(onClose, () => {})}>Save</button>
      </>}>
      <div className="stack">
        <div className="row">
          {(["pass", "unknown", "fail"] as GateResult[]).map((r) => (
            <label key={r} className="check panel" style={{ flex: 1 }}>
              <input type="radio" checked={result === r} onChange={() => setResult(r)} /> {GATE_RESULT[r].label}
            </label>
          ))}
        </div>
        <Field label="Why"><textarea value={why} onChange={(e) => setWhy(e.target.value)} /></Field>
        <Field label="Evidence" hint={`A quote, a ${plain ? "" : "lab "}price list, a paper code, a conversation.`}><input type="text" value={evidence} onChange={(e) => setEvidence(e.target.value)} /></Field>
      </div>
    </Modal>
  );
}

// ------------------------------------------------------------------ cost
const CATEGORIES = ["samples", "tests", "travel", "consumables", "equipment", "software", "publication", "ethics", "other"];

function CostTab({ t }: { t: TopicCard }) {
  const status = useData<Status>(["status"], "/api/status");
  const plain = useProfile()?.plain;
  const categories = plain ? CATEGORIES.filter((c) => c !== "samples" && c !== "tests") : CATEGORIES;
  const framing = useData<FramingResponse>(["framing", t.code], plain ? null : `/api/topics/${t.code}/framing`);
  const plan = framing.data?.sample_plan ?? null;
  const unitsFor = (it: CostItem) => (it.scales_with === "samples" ? plan?.n_total : it.scales_with === "clusters" ? plan?.clusters : null) ?? null;
  const qty = (it: CostItem) => (it.scales_with ? (unitsFor(it) ?? 0) * (Number(it.per_unit) || 0) : Number(it.quantity) || 0);
  const [items, setItems] = useState<CostItem[]>(() => t.cost.items.map((i) => ({ ...i, is_quote: !!i.is_quote })));
  const [dirty, setDirty] = useState(false);
  const save = useAction((b: object) => api.put(`/api/topics/${t.code}/costs`, b), "Cost breakdown saved");
  const update = (i: number, patch: Partial<CostItem>) => { setItems(items.map((it, j) => (j === i ? { ...it, ...patch } : it))); setDirty(true); };
  const low = items.reduce((n, i) => n + qty(i) * (Number(i.unit_cost_low_pkr) || 0), 0);
  const high = items.reduce((n, i) => n + qty(i) * (Number(i.unit_cost_high_pkr) || Number(i.unit_cost_low_pkr) || 0), 0);
  const budget = status.data?.budget;
  return (
    <div className="stack">
      <div className="table-wrap">
        <table className="table">
          <thead><tr><th>Category</th><th>What, and where the price comes from</th>{!plain && <th>Charged</th>}<th className="num">Qty</th><th className="num">Unit low</th><th className="num">Unit high</th><th className="num">Line total</th><th /></tr></thead>
          <tbody>
            {items.map((it, i) => (
              <tr key={i}>
                <td style={{ width: 150 }}><select value={it.category} onChange={(e) => update(i, { category: e.target.value })}>{categories.map((c) => <option key={c} value={c}>{titleCase(c)}</option>)}</select></td>
                <td style={{ minWidth: 260 }}>
                  <input type="text" value={it.description} placeholder="What it pays for" onChange={(e) => update(i, { description: e.target.value })} />
                  <div className="row" style={{ gap: 8, marginTop: 6 }}>
                    <input type="text" className="input-sm" value={it.source ?? ""} placeholder="Source: a paper code, a quote, a price list"
                      onChange={(e) => update(i, { source: e.target.value })} />
                    <label className="check small nowrap" title="A real quote, not an estimate">
                      <input type="checkbox" checked={!!it.is_quote} onChange={(e) => update(i, { is_quote: e.target.checked })} />Quote</label>
                  </div>
                </td>
                {!plain && <td style={{ width: 145 }}>
                  <select value={it.scales_with ?? ""} onChange={(e) => update(i, { scales_with: (e.target.value || null) as CostItem["scales_with"], per_unit: it.per_unit ?? 1 })}
                    title="Per sample or per cluster: the quantity follows the saved sample size">
                    <option value="">Fixed</option>
                    <option value="samples" disabled={!plan}>Per sample</option>
                    <option value="clusters" disabled={!plan?.clusters}>Per cluster</option>
                  </select>
                </td>}
                <td style={{ width: 90 }}>
                  {it.scales_with ? <>
                    <input type="number" value={it.per_unit ?? 1} onChange={(e) => update(i, { per_unit: Number(e.target.value) })} title="Units per sample (or per cluster), e.g. 2 tests per sample" />
                    <div className="tiny muted">× {unitsFor(it) ?? "?"} = {qty(it)}</div>
                  </> : <input type="number" value={it.quantity} onChange={(e) => update(i, { quantity: Number(e.target.value) })} />}
                </td>
                <td style={{ width: 105 }}><input type="number" value={it.unit_cost_low_pkr} onChange={(e) => update(i, { unit_cost_low_pkr: Number(e.target.value) })} /></td>
                <td style={{ width: 105 }}><input type="number" value={it.unit_cost_high_pkr} onChange={(e) => update(i, { unit_cost_high_pkr: Number(e.target.value) })} /></td>
                <td className="num small">{pkrRange(qty(it) * it.unit_cost_low_pkr, qty(it) * (it.unit_cost_high_pkr || it.unit_cost_low_pkr))}</td>
                <td style={{ width: 44 }}><button className="btn btn-ghost btn-icon btn-sm" onClick={() => { setItems(items.filter((_, j) => j !== i)); setDirty(true); }} title="Remove"><Icon name="trash" size={14} /></button></td>
              </tr>
            ))}
            {!items.length && <tr><td colSpan={8} className="muted small">No breakdown yet. {t.cost.basis === "estimate" ? `The rough estimate (${pkrRange(t.cost.low_pkr, t.cost.high_pkr)}) is used until you add one.` : "Add lines below."}</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="row">
        <button className="btn btn-sm" onClick={() => { setItems([...items, { category: categories[0], description: "", quantity: 1, unit_cost_low_pkr: 0, unit_cost_high_pkr: 0, source: "", is_quote: false }]); setDirty(true); }}>
          <Icon name="plus" size={14} />Add line</button>
        <span className="spacer" />
        <span className="small muted">Total</span>
        <span className="serif" style={{ fontSize: 22 }}>{pkrRange(low, high)}</span>
        <button className="btn btn-primary" disabled={!dirty || save.busy || items.some((i) => !i.description.trim())}
          onClick={() => save.run({ items: items.map((i) => ({ category: i.category, description: i.description, quantity: Number(i.quantity), unit_cost_low_pkr: Number(i.unit_cost_low_pkr), unit_cost_high_pkr: Number(i.unit_cost_high_pkr) || Number(i.unit_cost_low_pkr), source: i.source || null, is_quote: !!i.is_quote, scales_with: i.scales_with || null, per_unit: i.scales_with ? Number(i.per_unit) || 0 : 1 })) }).then(() => setDirty(false), () => {})}>
          Save breakdown</button>
      </div>
      {t.gate.not_checked.map((c) => <div key={c.key} className="small muted">{c.why} The estimate is still recorded here.</div>)}
      {budget && !t.gate.not_checked.length && <div className="small muted">Budget ceiling {pkr(t.budget.total)}{budget.provisional ? " (provisional)" : ""}. The budget gate check passes when the high total is within it.</div>}
      {!plain && <div className="small muted">{plan ? `Lines charged per sample follow the saved sample size (${plan.n_total}${plan.clusters ? `, ${plan.clusters} clusters` : ""}), so changing the sample size changes the cost and the budget check.`
        : "Save a sample size (Sample size tab) to charge lines per sample or per cluster."}</div>}
    </div>
  );
}

// ------------------------------------------------------------------ evidence
function EvidenceTab({ t }: { t: TopicCard }) {
  const [modal, setModal] = useState<null | "link" | "search">(null);
  return (
    <div className="split">
      <div>
        <div className="row between" style={{ marginBottom: 14 }}>
          <span className="muted small">Papers for and against this topic, grouped by how they bear on it.</span>
          <button className="btn btn-sm" onClick={() => setModal("link")}><Icon name="link" size={14} />Link papers</button>
        </div>
        <EvidenceList rows={t.evidence} target={{ topic: t.code }} />
      </div>
      <div>
        <GapMetricsCard target={{ topic: t.code }} metrics={t.gap_metrics}
          noveltyScore={t.scores.criteria.find((c) => c.key === "novelty")?.value ?? null} />
        {t.novelty_check && <NoveltyCheckCard check={t.novelty_check} />}
        <Section title="Searches" actions={<button className="btn btn-sm" onClick={() => setModal("search")}><Icon name="plus" size={14} />Log search</button>}>
          {t.searches.length ? (
            <div className="stack tight">
              {t.searches.map((s) => (
                <div key={s.code} className="panel small">
                  <div className="row"><span className="mono">{s.code}</span><span className="muted">{s.tool} · {date(s.searched_on)}</span>{s.is_disconfirmation ? <Badge tone="tone-warn">Disconfirmation</Badge> : null}</div>
                  <div className="mono" style={{ marginTop: 4 }}>{s.query}</div>
                  <div className="muted">{s.hits ?? "?"} hits, {s.relevant ?? "?"} relevant</div>
                </div>
              ))}
            </div>
          ) : <Empty title="No searches yet">A disconfirmation search (looking for work that already does this) is needed before novelty can be rated with high confidence.</Empty>}
        </Section>
      </div>
      {modal === "link" && <LinkEvidenceModal target={{ topic: t.code }} onClose={() => setModal(null)} />}
      {modal === "search" && <LogSearchModal preset={{ topic: t.code }} onClose={() => setModal(null)} />}
    </div>
  );
}

function TopicHistory({ code }: { code: string }) {
  const { data, isLoading } = useData<Change[]>(["history", "topic", code], `/api/history?related_to=${code}&limit=300`);
  if (isLoading) return <Loading />;
  if (!data?.length) return <Empty title="No history yet" />;
  return <div className="stack tight">{data.map((c) => <ChangeRow key={c.id} c={c} />)}</div>;
}

// ------------------------------------------------------------------ edit and status
/** Topic fields that belong to health and biology topics; a plain field does not show or send them. */
const GUIDED_FIELDS = new Set(["pathogen", "host_species", "study_design", "ai_gis_component", "sample_source", "sample_size_needed"]);

function EditTopic({ t, onClose }: { t: TopicCard; onClose: () => void }) {
  const plain = useProfile()?.plain;
  const text = (["title", "research_question", "pathogen", "host_species", "study_design", "ai_gis_component", "objectives", "methods_summary", "sample_source", "sample_size_needed", "external_dependency", "notes"] as const)
    .filter((k) => !plain || !GUIDED_FIELDS.has(k));
  const [f, setF] = useState<Record<string, string>>(() => ({
    ...Object.fromEntries(text.map((k) => [k, (t[k] as string | null) ?? ""])),
    route: t.route ?? "", sample_availability: t.sample_availability ?? "",
    sample_cost_pkr: t.sample_cost_pkr?.toString() ?? "", duration_months: t.duration_months?.toString() ?? "",
    cost_low_pkr: t.cost.basis === "estimate" ? t.cost.low_pkr?.toString() ?? "" : "",
    cost_high_pkr: t.cost.basis === "estimate" ? t.cost.high_pkr?.toString() ?? "" : "",
    query_core: t.openalex_queries.core ?? "", query_method: t.openalex_queries.method ?? "",
    cell: t.cell?.code ?? "", lens_items: t.lens_items.map((i) => i.code).join(", "), reason: "",
  }));
  const save = useAction((b: object) => api.patch(`/api/topics/${t.code}`, b), "Topic updated");
  const num = (v: string) => (v === "" ? null : Number(v));
  const set = (k: string) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const labels: Record<string, string> = { title: "Title", research_question: "Research question", pathogen: "Pathogen or disease", host_species: "Host species", study_design: "Study design", ai_gis_component: "AI / GIS component", objectives: "Objectives", methods_summary: "Methods", sample_source: "Sample source", sample_size_needed: "Sample size needed", external_dependency: plain ? "Depends on (another person, archive or data owner)" : "Depends on (outside lab or data owner)", notes: "Notes" };
  const long = new Set(["title", "research_question", "objectives", "methods_summary", "notes", "ai_gis_component"]);
  const submit = () => save.run({
    ...Object.fromEntries(text.map((k) => [k, k === "title" ? f[k] : f[k] || null])),
    ...(plain ? {} : { route: f.route || null, sample_availability: f.sample_availability || null, sample_cost_pkr: num(f.sample_cost_pkr),
      cell: f.cell.trim() || null, lens_items: splitCodes(f.lens_items), reason: f.reason || undefined }),
    duration_months: num(f.duration_months),
    ...(t.cost.basis === "breakdown" ? {} : { cost_low_pkr: num(f.cost_low_pkr), cost_high_pkr: num(f.cost_high_pkr) }),
    openalex_queries: Object.fromEntries(Object.entries({ core: f.query_core, method: f.query_method }).filter(([, v]) => v)),
  }).then(onClose, () => {});
  return (
    <Modal wide title={`Edit ${t.code}`} onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={save.busy || f.title.trim().length < 5} onClick={submit}>Save</button>
      </>}>
      <div className="form-grid">
        {text.map((k) => (
          <Field key={k} label={labels[k]} full={long.has(k)}>
            {k === "title" || !long.has(k) ? <input type="text" value={f[k]} onChange={set(k)} /> : <textarea value={f[k]} onChange={set(k)} />}
          </Field>
        ))}
        {!plain && <>
        <Field label="Route">
          <select value={f.route} onChange={set("route")}><option value="">—</option><option value="data">Data</option><option value="field">Field</option><option value="lab">Lab</option><option value="mixed">Mixed</option></select>
        </Field>
        <Field label="Sample availability">
          <select value={f.sample_availability} onChange={set("sample_availability")}><option value="">—</option><option value="easy">Easy</option><option value="moderate">Moderate</option><option value="hard">Hard</option></select>
        </Field>
        <Field label={`Cost per sample (${currency() || "amount"})`}><input type="number" value={f.sample_cost_pkr} onChange={set("sample_cost_pkr")} /></Field>
        </>}
        <Field label="Duration (months)"><input type="number" value={f.duration_months} onChange={set("duration_months")} /></Field>
        <Field label={`Rough total, low (${currency() || "amount"})`} hint="Used only when there is no breakdown"><input type="number" value={f.cost_low_pkr} onChange={set("cost_low_pkr")} /></Field>
        <Field label={`Rough total, high (${currency() || "amount"})`}><input type="number" value={f.cost_high_pkr} onChange={set("cost_high_pkr")} /></Field>
        <Field label={plain ? "OpenAlex query" : "OpenAlex query (core)"} hint="Used to count published work close to this topic" full><input type="text" value={f.query_core} onChange={set("query_core")} /></Field>
        {!plain && <>
        <Field label="OpenAlex query (with your methods, e.g. GIS or AI)" full><input type="text" value={f.query_method} onChange={set("query_method")} /></Field>
        <Field label="Disease-map cell" hint="Optional when the topic has lens items, e.g. GI-I"><input type="text" value={f.cell} onChange={(e) => setF({ ...f, cell: e.target.value.toUpperCase() })} /></Field>
        <Field label="Lens items" hint="Codes from Topic lenses, e.g. CR-01, GR-02"><input type="text" value={f.lens_items} onChange={set("lens_items")} /></Field>
        <Field label="Reason (only to override the anchor rule)" full hint="Needed if neither the cell nor any lens item is promising; recorded in the history."><input type="text" value={f.reason} onChange={set("reason")} /></Field>
        </>}
      </div>
    </Modal>
  );
}

function StatusModal({ t, onClose }: { t: TopicCard; onClose: () => void }) {
  const [status, setStatus] = useState<TopicStatus>(t.status);
  const [reason, setReason] = useState("");
  const save = useAction((b: object) => api.patch(`/api/topics/${t.code}`, b), "Status changed");
  const needsReason = status === "dropped";
  return (
    <Modal title={`Status of ${t.code}`} onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={status === t.status || (needsReason && !reason.trim()) || save.busy}
          onClick={() => save.run({ status, reason: reason || undefined }).then(onClose, () => {})}>Save</button>
      </>}>
      <div className="stack">
        <Field label="Status">
          <select value={status} onChange={(e) => setStatus(e.target.value as TopicStatus)}>
            {Object.entries(TOPIC_STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </Field>
        <Field label={needsReason ? "Why drop it?" : "Note (optional)"}><textarea value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
      </div>
    </Modal>
  );
}
