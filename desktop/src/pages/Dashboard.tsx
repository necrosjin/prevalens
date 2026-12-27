import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { Change, Framework, RankingResult, Status, TopicRow } from "../api/types";
import { Badge, ErrorBox, Field, Loading, Modal } from "../components/ui";
import { Icon } from "../components/Icon";
import { GATE, TOPIC_STATUS, ago, chanceOf, date, pkr, score, tierTone, titleCase } from "../lib/format";
import { useAction, useData } from "../lib/hooks";
import { useProfile } from "../lib/profile";

const CELL_STATES = [
  { key: "verified", label: "Verified", cls: "verified" },
  { key: "promising", label: "Promising", cls: "promising" },
  { key: "dropped", label: "Dropped", cls: "dropped" },
  { key: "to verify", label: "To verify", cls: "to-verify" },
] as const;

export function Dashboard() {
  const status = useData<Status>(["status"], "/api/status");
  const fw = useData<Framework>(["framework"], "/api/framework");
  const recent = useData<Change[]>(["history", "recent"], "/api/history?limit=7");
  const rk = useData<RankingResult>(["rankings", "light"], "/api/rankings?report=0");
  const topics = useData<TopicRow[]>(["topics", {}], "/api/topics");
  const [editPlan, setEditPlan] = useState(false);
  const plain = useProfile()?.plain;

  if (status.isLoading) return <div className="page"><Loading /></div>;
  if (status.error) return <div className="page"><ErrorBox error={status.error} /></div>;
  const s = status.data!;
  const cells = s.counts.cells;
  const total = Object.values(cells).reduce((a, b) => a + b, 0);
  const checked = total - (cells["to verify"] ?? 0);
  const level = total ? checked / total : 0;
  const mapLabel = fw.data?.map.name ?? "Topic map";
  const needs = [
    { n: s.needs_attention.scores_awaiting_review, label: "scores from Claude waiting for your review", to: "/topics", tone: "accent" },
    { n: s.needs_attention.topics_missing_scores, label: "topics with criteria still unscored", to: "/topics", tone: "" },
    { n: s.needs_attention.topics_with_pending_gate, label: "topics with feasibility checks still open", to: "/topics", tone: "" },
  ].filter((x) => x.n > 0);
  const live = (topics.data ?? []).filter((t) => t.status !== "dropped");
  const shown = [...live].sort((a, b) => (b.point_score ?? -1) - (a.point_score ?? -1) || b.scored - a.scored).slice(0, 5);
  const dropped = (topics.data ?? []).length - live.length;

  return (
    <div className="page dash">
      {/* The next step, with the map's water level beside it */}
      <section className="dash-hero card">
        <div className="dash-hero-text">
          <div className="kicker">{s.phase ?? "Overview"}</div>
          <h1 className="title">{s.next_step ?? "Where the thesis stands"}</h1>
          <p className="subtitle">Your next step. Everything here is live, including what Claude adds.</p>
          <div className="row" style={{ marginTop: 18 }}>
            {plain && s.counts.topics > 0 && !needs.length ? <Link className="btn btn-primary" to="/compare"><Icon name="compare" size={15} />Compare your topics</Link>
              : plain ? <Link className="btn btn-primary" to="/topics"><Icon name="topics" size={15} />Open your topics</Link>
              : <Link className="btn btn-primary" to="/map"><Icon name="map" size={15} />Open the {mapName(mapLabel)}</Link>}
            <button className="btn btn-ghost" onClick={() => setEditPlan(true)}><Icon name="edit" size={15} />Edit next step</button>
          </div>
        </div>
        {!plain && <WaterLevel level={level} label={`${checked} of ${total} cells checked`} />}
      </section>

      {/* What is waiting for the student */}
      <div className="dash-needs">
        {needs.length ? needs.map((x) => (
          <Link key={x.label} to={x.to} className={`need ${x.tone}`}>
            <span className="need-n">{x.n}</span><span>{x.label}</span><Icon name="expand" size={14} />
          </Link>
        )) : <div className="need calm"><Icon name="check" size={15} /><span>Nothing is waiting for you.</span></div>}
      </div>

      {/* Counts */}
      <div className="dash-stats card">
        <Stat label="Papers" value={s.counts.papers} note={`${s.counts.research_gaps} stated gaps`} to="/papers" />
        <Stat label="Searches" value={s.counts.searches} note="logged with tool and query" to="/searches" />
        <Stat label="Topics" value={s.counts.topics} note={`${s.counts.topics_by_gate.pass} passed the gate`} to="/topics" />
        <Stat label="Decisions" value={s.counts.decisions} note="recorded by you or Claude" to="/decisions" />
      </div>

      <div className="dash-grid">
        <div className="stack loose">
          <div className="card stack">
            <div className="row between">
              <h2 className="card-title">Your topics</h2>
              <Link className="btn btn-sm" to="/topics">All topics</Link>
            </div>
            {!topics.data ? <Loading what="Topics" /> : !shown.length ? (
              <div className="small muted">No topics yet. {plain ? "Start one with a title and a research question." : "A topic starts from a promising map cell or topic-lens item."}</div>
            ) : (
              <div className="dash-topics">
                {shown.map((t) => <TopicLine key={t.code} t={t} />)}
              </div>
            )}
            {dropped > 0 && <div className="tiny muted">{dropped} dropped {dropped === 1 ? "topic is" : "topics are"} not shown.</div>}
          </div>

          <div className="card stack">
            <div className="row between">
              <h2 className="card-title">Ranking</h2>
              <Link className="btn btn-sm" to="/ranking">Open the ranking</Link>
            </div>
            {!rk.data ? <Loading what="Ranking" /> : (
              <>
                <div className="dash-rank-counts">
                  <span><strong>{rk.data.ranked.length}</strong> ranked</span>
                  <span><strong>{(rk.data.provisional ?? []).length}</strong> provisional</span>
                  <span><strong>{rk.data.not_ranked.length}</strong> not ranked yet</span>
                </div>
                {rk.data.ranked.length === 0 ? (
                  <div className="small muted">A topic is ranked once it passes every feasibility check{plain ? " and" : ","} every weighted criterion is
                    scored{plain ? "" : " and its research question is framed"}.</div>
                ) : (
                  <>
                    {rk.data.final_three.ready ? (
                      <div className="callout small">{rk.data.finalists.length > 3 ? "Final three" : "Your three finalists, by combined score"}: {rk.data.final_three.picks.map((p, i) => (
                        <span key={p.code}>{i > 0 && " · "}<strong>{titleCase(p.slot)}</strong> <Link to={`/topics/${p.code}`}>{p.code}</Link></span>
                      ))}{!rk.data.final_three.uses_your_judgement && " (your head-to-head comparisons still to do)"}</div>
                    ) : (
                      <div className="callout warn small">Final three not ready. {rk.data.final_three.reasons.join(" ") || "Fewer than three finalists."}</div>
                    )}
                    <div className="dash-topics">
                      {rk.data.ranked.slice(0, 5).map((t) => (
                        <Link key={t.code} to={`/topics/${t.code}`} className="dash-topic">
                          <span className="dash-pos">{t.position}</span>
                          <span className="dash-topic-main">
                            <span className="dash-topic-title">{t.title}</span>
                            <span className="tiny muted">{t.code}{t.cell ? ` · ${t.cell}` : ""} · weighted {score(t.point_score)}</span>
                          </span>
                          {t.p_top !== null && <span className="dash-topic-side"><strong>{Math.round(t.p_top * 100)}%</strong>
                            <span className="tiny muted">{chanceOf(rk.data.params.top_k)}</span></span>}
                        </Link>
                      ))}
                    </div>
                  </>
                )}
              </>
            )}
          </div>
        </div>

        <div className="stack loose">
          {!plain && <div className="card stack">
            <div className="row between">
              <h2 className="card-title">{mapLabel}</h2>
              <span className="small muted">{cells["promising"] ?? 0} promising</span>
            </div>
            <div className="row" style={{ gap: 18, alignItems: "center" }}>
              {fw.data && <MiniMap fw={fw.data} />}
              <div className="stack tight" style={{ flex: 1 }}>
                <div className="seg">
                  {CELL_STATES.map((c) => (cells[c.key] ?? 0) > 0 && (
                    <span key={c.key} className={c.cls} style={{ flex: cells[c.key] }} title={`${c.label}: ${cells[c.key]}`} />
                  ))}
                </div>
                <div className="seg-legend">
                  {CELL_STATES.map((c) => (
                    <span key={c.key}><i className={c.cls} />{c.label} <strong>{cells[c.key] ?? 0}</strong></span>
                  ))}
                </div>
              </div>
            </div>
          </div>}

          {s.deadlines.length > 0 && (
            <div className="card stack tight">
              <div className="row between">
                <h2 className="card-title">Deadlines</h2>
                <Link className="btn btn-sm" to="/opportunities">Opportunities</Link>
              </div>
              {s.deadlines.map((d) => (
                <div key={d.code} className="row small top">
                  <span className={`nowrap ${d.days_left <= 14 ? "deadline-soon" : "strong"}`} style={{ width: 92 }}>{date(d.deadline)}</span>
                  <span style={{ flex: 1 }}>{d.title}<span className="muted"> · {d.kind_label}</span></span>
                  <span className="muted tiny nowrap">{d.days_left < 0 ? "passed" : `${d.days_left} d`}</span>
                </div>
              ))}
            </div>
          )}

          <div className="card stack tight">
            <h2 className="card-title">Rules in force</h2>
            <div className="row between small">
              <span className="ink-2">Weights</span>
              <Badge tone={s.weights.status === "approved" ? "tone-ok" : "tone-warn"}>
                {s.weights.status === "approved" ? "Approved" : "Proposal, not approved"}
              </Badge>
            </div>
            <div className="row between small">
              <span className="ink-2">Budget ceiling</span>
              <span className="strong">{s.budget.applies === false ? "No limit" : s.budget.amount_pkr != null ? pkr(s.budget.amount_pkr) : "not set"}
                {s.budget.applies !== false && s.budget.provisional && <span className="muted"> · provisional</span>}</span>
            </div>
            <Link to="/settings" className="small">Review in Settings</Link>
          </div>

          <div className="card stack tight">
            <h2 className="card-title">Recent activity</h2>
            {recent.data?.length ? (
              <div className="ripples">
                {recent.data.map((c) => (
                  <div key={c.id} className="ripple-row">
                    <span className="small" style={{ flex: 1 }}>{c.text}</span>
                    <span className="muted tiny nowrap">{ago(c.at)}</span>
                  </div>
                ))}
              </div>
            ) : <span className="muted small">Nothing yet.</span>}
          </div>
        </div>
      </div>
      {editPlan && <EditPlan current={s.phase} next={s.next_step} onClose={() => setEditPlan(false)} />}
    </div>
  );
}

function mapName(label: string): string {
  return label.charAt(0).toLowerCase() + label.slice(1);
}

/** A round vessel filled to the share of the map that has been checked, its surface moving gently. */
function WaterLevel({ level, label }: { level: number; label: string }) {
  const pct = Math.round(level * 100);
  const y = 6 + (1 - level) * 108;          // the surface height inside a 120-unit circle
  return (
    <div className="vessel" role="img" aria-label={`${pct}% of the map checked: ${label}`}>
      <svg viewBox="0 0 120 120">
        <defs>
          <clipPath id="vessel-clip"><circle cx="60" cy="60" r="56" /></clipPath>
          <linearGradient id="vessel-fill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" style={{ stopColor: "var(--accent-2)" }} />
            <stop offset="1" style={{ stopColor: "var(--accent)" }} />
          </linearGradient>
        </defs>
        <circle cx="60" cy="60" r="56" className="vessel-glass" />
        <g clipPath="url(#vessel-clip)">
          <g className="wave wave-back" style={{ transform: `translateY(${y}px)` }}>
            <path d="M-120 6 Q-90 0 -60 6 T0 6 T60 6 T120 6 T180 6 T240 6 V200 H-120Z" />
          </g>
          <g className="wave wave-front" style={{ transform: `translateY(${y + 3}px)` }}>
            <path d="M-120 6 Q-90 12 -60 6 T0 6 T60 6 T120 6 T180 6 T240 6 V200 H-120Z" fill="url(#vessel-fill)" />
          </g>
        </g>
        <circle cx="60" cy="60" r="56" className="vessel-rim" />
      </svg>
      <div className="vessel-text">
        <strong>{pct}%</strong>
        <span>{label}</span>
      </div>
    </div>
  );
}

function TopicLine({ t }: { t: TopicRow }) {
  return (
    <Link to={`/topics/${t.code}`} className="dash-topic">
      <span className="dash-topic-main">
        <span className="dash-topic-title">{t.title}</span>
        <span className="row wrap" style={{ gap: 6 }}>
          <span className="tiny muted mono">{t.code}</span>
          {t.tier && <Badge tone={tierTone(t.tier)}>{titleCase(t.tier)}</Badge>}
          <Badge tone={GATE[t.gate].tone}>{GATE[t.gate].label}</Badge>
          {t.awaiting_review > 0 && <Badge tone="tone-accent">{t.awaiting_review} to review</Badge>}
          <span className="tiny muted">{TOPIC_STATUS[t.status]}</span>
        </span>
      </span>
      <span className="dash-topic-side">
        <span className="scored" title={`${t.scored} of ${t.criteria} criteria scored`}>
          {Array.from({ length: t.criteria }, (_, i) => <i key={i} className={i < t.scored ? "on" : ""} />)}
        </span>
        <span className="tiny muted">{t.point_score != null ? `score ${score(t.point_score)}` : `${t.scored} of ${t.criteria} scored`}</span>
      </span>
    </Link>
  );
}

function Stat({ label, value, note, to }: { label: string; value: number; note: string; to: string }) {
  return (
    <Link to={to} className="dash-stat">
      <span className="kicker">{label}</span>
      <span className="stat-value">{value.toLocaleString("en-US")}</span>
      <span className="stat-note">{note}</span>
    </Link>
  );
}

export function MiniMap({ fw }: { fw: Framework }) {
  const tiers = fw.tiers.map((t) => t.key);
  return (
    <div className="mini-map" style={{ ["--map-cols" as string]: tiers.length }}
      title={`${fw.map?.name ?? "Topic map"}: rows are ${(fw.map?.rows_label ?? "rows").toLowerCase()}, columns are ${(fw.map?.columns_label ?? "columns").toLowerCase()}`}>
      {fw.systems.map((sys) => tiers.map((tier) => {
        const c = fw.cells.find((x) => x.system_id === sys.id && x.tier_key === tier);
        return <span key={`${sys.id}-${tier}`} className={c?.status ?? ""} />;
      }))}
    </div>
  );
}

function EditPlan({ current, next, onClose }: { current: string | null; next: string | null; onClose: () => void }) {
  const [phase, setPhase] = useState(current ?? "");
  const [step, setStep] = useState(next ?? "");
  const save = useAction((b: { current_phase: string; next_step: string }) => api.put("/api/plan", b), "Plan updated");
  return (
    <Modal title="Current phase and next step" onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={save.busy}
          onClick={() => save.run({ current_phase: phase, next_step: step }).then(onClose, () => {})}>Save</button>
      </>}>
      <div className="stack">
        <Field label="Current phase"><input type="text" value={phase} onChange={(e) => setPhase(e.target.value)} /></Field>
        <Field label="Next step" hint="Shown as the headline of the overview."><input type="text" value={step} onChange={(e) => setStep(e.target.value)} /></Field>
      </div>
    </Modal>
  );
}
