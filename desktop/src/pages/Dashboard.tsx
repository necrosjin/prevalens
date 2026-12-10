import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { Change, Framework, RankingResult, Status } from "../api/types";
import { Badge, Empty, ErrorBox, Field, Loading, Meter, Modal, PageHeader, Section } from "../components/ui";
import { Icon } from "../components/Icon";
import { ago, date, pkr, score, titleCase } from "../lib/format";
import { describe as describeChange, useAction, useData } from "../lib/hooks";

export function Dashboard() {
  const status = useData<Status>(["status"], "/api/status");
  const fw = useData<Framework>(["framework"], "/api/framework");
  const recent = useData<Change[]>(["history", "recent"], "/api/history?limit=8");
  const rk = useData<RankingResult>(["rankings", "light"], "/api/rankings?report=0");
  const [editPlan, setEditPlan] = useState(false);
  const nav = useNavigate();

  if (status.isLoading) return <div className="page"><Loading /></div>;
  if (status.error) return <div className="page"><ErrorBox error={status.error} /></div>;
  const s = status.data!;
  const cells = s.counts.cells;
  const total = Object.values(cells).reduce((a, b) => a + b, 0);

  return (
    <div className="page">
      <PageHeader
        kicker={s.phase ?? "Overview"}
        title={s.next_step ?? "Where the thesis stands"}
        subtitle="The next step in the plan. Everything below is live from the database, including what the research chat adds."
        actions={<button className="btn" onClick={() => setEditPlan(true)}><Icon name="edit" size={15} />Edit next step</button>}
      />

      <div className="grid grid-4">
        <Stat label="Papers" value={s.counts.papers} note={`${s.counts.research_gaps} stated research gaps`} to="/papers" />
        <Stat label="Topics" value={s.counts.topics} note={`${s.counts.topics_by_gate.pass} passed the gate`} to="/topics" />
        <Stat label="Searches logged" value={s.counts.searches} note="Every search, with tool and query" to="/searches" />
        <Stat label="Open questions" value={s.counts.open_questions} note={`${s.counts.decisions} decisions recorded`} to="/questions" />
      </div>

      <div className="split" style={{ marginTop: 8 }}>
        <div>
          <Section title={fw.data?.map.name ?? "Topic map"} aside={`${cells["promising"] ?? 0} promising of ${total}`}
            actions={<Link className="btn btn-sm" to="/map">Open the map</Link>}>
            <div className="card row" style={{ gap: 26, alignItems: "center" }}>
              {fw.data && <MiniMap fw={fw.data} />}
              <div className="stack tight" style={{ flex: 1 }}>
                {(["to verify", "verified", "promising", "dropped"] as const).map((k) => (
                  <div className="row" key={k}>
                    <span style={{ width: 110 }} className="ink-2">{k.charAt(0).toUpperCase() + k.slice(1)}</span>
                    <div style={{ flex: 1 }}><Meter value={cells[k] ?? 0} max={total || 1} /></div>
                    <span className="strong" style={{ width: 28, textAlign: "right" }}>{cells[k] ?? 0}</span>
                  </div>
                ))}
                <div className="small muted" style={{ marginTop: 4 }}>
                  A topic needs a promising cell or a promising topic-lens item. Check importance, research volume, samples and test cost first.
                </div>
              </div>
            </div>
          </Section>

          <Section title="Ranking" aside={rk.data ? `${rk.data.ranked.length} ranked, ${(rk.data.provisional ?? []).length} provisional, ${rk.data.not_ranked.length} not ranked` : undefined}
            actions={<Link className="btn btn-sm" to="/ranking">Open the ranking</Link>}>
            {!rk.data ? <Loading what="Ranking" /> : rk.data.ranked.length === 0 ? (
              <Empty title="Nothing can be ranked yet">
                A topic is ranked once it passes every feasibility check and every weighted criterion is scored.
              </Empty>
            ) : (
              <div className="stack">
                {rk.data.final_three.ready ? (
                  <div className="callout small">Final three: {rk.data.final_three.picks.map((p, i) => (
                    <span key={p.code}>{i > 0 && " · "}<strong>{titleCase(p.slot)}</strong> <Link to={`/topics/${p.code}`}>{p.code}</Link></span>
                  ))}{!rk.data.final_three.uses_your_judgement && " (your head-to-head comparisons still to do)"}</div>
                ) : (
                  <div className="callout warn small">Final three not ready: {rk.data.final_three.reasons.join("; ") || "fewer than three finalists"}.</div>
                )}
                {rk.data.ranked.slice(0, 5).map((t) => (
                  <div key={t.code} className="card clickable row" onClick={() => nav(`/topics/${t.code}`)}>
                    <div className="serif" style={{ fontSize: 26, width: 34, color: "var(--muted)" }}>{t.position}</div>
                    <div style={{ flex: 1 }}>
                      <div className="strong">{t.title}</div>
                      <div className="small muted">{t.code} · {t.cell} · weighted {score(t.point_score)}</div>
                    </div>
                    <div style={{ textAlign: "right" }}>
                      <div className="serif" style={{ fontSize: 22 }}>{Math.round(t.p_top * 100)}%</div>
                      <div className="tiny muted">chance of top 3</div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Section>
        </div>

        <div>
          <Section title="Needs you">
            <div className="card stack">
              <Attention n={s.needs_attention.scores_awaiting_review} label="scores from Claude waiting for your review" to="/topics" />
              <Attention n={s.needs_attention.topics_missing_scores} label="topics with unscored criteria" to="/topics" />
              <Attention n={s.needs_attention.topics_with_pending_gate} label="topics with gate checks still open" to="/topics" />
              <Attention n={s.counts.open_questions} label="open questions" to="/questions" />
            </div>
          </Section>

          {s.deadlines.length > 0 && (
            <Section title="Deadlines" aside="next two months" actions={<Link className="btn btn-sm" to="/opportunities">Opportunities</Link>}>
              <div className="card stack tight">
                {s.deadlines.map((d) => (
                  <div key={d.code} className="row small top">
                    <span className={`nowrap ${d.days_left <= 14 ? "deadline-soon" : "strong"}`} style={{ width: 92 }}>{date(d.deadline)}</span>
                    <span style={{ flex: 1 }}>{d.title}<span className="muted"> · {d.kind_label}{d.topics.length ? ` · ${d.topics.join(", ")}` : ""}</span></span>
                    <span className="muted tiny nowrap">{d.days_left < 0 ? "passed" : `${d.days_left} d`}</span>
                  </div>
                ))}
              </div>
            </Section>
          )}

          <Section title="Rules in force">
            <div className="card stack small">
              <div className="row between">
                <span className="ink-2">Weights</span>
                <Badge tone={s.weights.status === "approved" ? "tone-ok" : "tone-warn"}>
                  {s.weights.status === "approved" ? "Approved" : "Proposal, not approved"}
                </Badge>
              </div>
              <div className="row between">
                <span className="ink-2">Budget ceiling</span>
                <span className="strong">{pkr(s.budget.amount_pkr)}{s.budget.provisional && <span className="muted"> · provisional</span>}</span>
              </div>
              <Link to="/settings" className="small">Review in Settings</Link>
            </div>
          </Section>

          <Section title="Recent activity" actions={<Link className="btn btn-sm" to="/history">History</Link>}>
            <div className="card stack tight">
              {recent.data?.length ? recent.data.map((c) => (
                <div key={c.id} className="row small top">
                  <span style={{ flex: 1 }}>{describeChange(c)}</span>
                  <span className="muted tiny nowrap">{ago(c.at)}</span>
                </div>
              )) : <span className="muted small">Nothing yet.</span>}
            </div>
          </Section>
        </div>
      </div>
      {editPlan && <EditPlan current={s.phase} next={s.next_step} onClose={() => setEditPlan(false)} />}
    </div>
  );
}

function Stat({ label, value, note, to }: { label: string; value: number; note: string; to: string }) {
  const nav = useNavigate();
  return (
    <div className="card clickable" onClick={() => nav(to)}>
      <div className="kicker">{label}</div>
      <div className="stat-value">{value.toLocaleString("en-US")}</div>
      <div className="stat-note">{note}</div>
    </div>
  );
}

function Attention({ n, label, to }: { n: number; label: string; to: string }) {
  return (
    <Link to={to} className="row" style={{ color: n ? "var(--ink)" : "var(--muted)", textDecoration: "none" }}>
      <span className="serif" style={{ fontSize: 22, width: 34, color: n ? "var(--accent)" : "var(--muted)" }}>{n}</span>
      <span className="small">{label}</span>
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
