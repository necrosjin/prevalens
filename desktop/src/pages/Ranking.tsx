import { useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { PickReport, RankingResult, Snapshot } from "../api/types";
import { Badge, Empty, ErrorBox, Loading, Meter, PageHeader, Section } from "../components/ui";
import { Icon } from "../components/Icon";
import { ConfidenceBadge } from "../components/gaps";
import { ROLE_LABEL, chanceOf, dateTime, pkr, pkrRange, score, titleCase } from "../lib/format";
import { useAction, useData } from "../lib/hooks";
import { METHOD_NOT_CHECKED, supervisorName, useProfile } from "../lib/profile";

const SLOT_HELP: Record<string, string> = {
  safe: "Best overall among the lowest-risk finalists",
  ambitious: "The highest upside: novelty, publishability, further study and career fit",
  balanced: "Best combined score among the rest",
};

export function RankingPage() {
  const { data: r, isLoading, error } = useData<RankingResult>(["rankings"], "/api/rankings");
  const plain = useProfile()?.plain;
  if (isLoading) return <div className="page"><Loading what="Running 10,000 simulations" /></div>;
  if (error || !r) return <div className="page"><ErrorBox error={error} /></div>;
  return (
    <div className="page">
      <PageHeader kicker="Topics · Ranking" title={r.finalists.length > 3 ? "The best three, and why" : "Your topics, ranked"}
        subtitle={<>Weights: {r.weight_set.name} <Badge tone={r.weight_set.status === "approved" ? "tone-ok" : "tone-warn"}>
          {r.weight_set.status === "approved" ? "approved" : "proposal"}</Badge> · {r.params.runs.toLocaleString("en-US")} simulated
          weightings · {r.budget.applies === false ? "no budget limit" : r.budget.amount_pkr === null ? "no budget set" : <>budget {pkr(r.budget.amount_pkr)}{r.budget.provisional ? " (provisional)" : ""}</>}</>}
        actions={<>
          <button className="btn" onClick={() => window.print()}><Icon name="external" size={15} />Print or save as PDF</button>
          <SaveSnapshot />
        </>} />
      {plain && <div className="callout warn small" style={{ marginBottom: 12 }}>{METHOD_NOT_CHECKED}</div>}
      <FinalThree r={r} />
      <Judgement r={r} />
      <Section title="Robust ranking" aside={r.ranked.length > 1 ? `ordered by the ${chanceOf(r.params.top_k)}` : undefined}>
        {r.ranked.length ? <RankTable r={r} /> : (
          <Empty title="Nothing can be ranked yet">A topic is ranked once it passes every gate check{plain ? " and" : ","} every weighted criterion is scored{plain ? "" : " and its design can answer its question"}.</Empty>
        )}
      </Section>
      {(r.provisional ?? []).length > 0 && (
        <Section title="Provisional ranking" aside="open items still to settle; never enters the final three">
          <div className="small muted" style={{ marginBottom: 8 }}>Scores are over the criteria scored so far, out of 100 (and out of 5).
            The range is where the full score could land once every unscored criterion is filled in.</div>
          <div className="stack tight">
            {(r.provisional ?? []).map((t) => (
              <div key={t.code} className="card flat row top" style={{ padding: "10px 14px", gap: 14 }}>
                <span className="serif" style={{ fontSize: 20, width: 24, color: "var(--muted)" }}>{t.position}</span>
                <div style={{ flex: 1 }}>
                  <div><Link to={`/topics/${t.code}`} className="mono">{t.code}</Link> {t.title}</div>
                  <div className="row wrap" style={{ gap: 4, marginTop: 6 }}>
                    {t.blocking.map((x) => <Badge key={x} tone="tone-warn">{x}</Badge>)}</div>
                </div>
                <div style={{ textAlign: "right", minWidth: 150 }}>
                  <div className="serif" style={{ fontSize: 22 }}>{t.point_score == null ? "—" : Math.round(t.point_score)}
                    <span className="small muted"> {t.point_score == null ? "" : `(${(t.point_score / 20).toFixed(2)} / 5)`}</span></div>
                  <div className="tiny muted">{t.unscored.length
                    ? `${(t.score_range[0] / 20).toFixed(2)} to ${(t.score_range[1] / 20).toFixed(2)} once ${t.unscored.map((k) => r.labels[k] ?? k).join(", ")} ${t.unscored.length > 1 ? "are" : "is"} in`
                    : "all criteria scored"}</div>
                </div>
              </div>
            ))}
          </div>
        </Section>
      )}
      {r.not_ranked.length > 0 && (
        <Section title="Not ranked" aside={`${r.not_ranked.length} with a failed check${plain ? "" : ", a design that cannot answer,"} or a score below its minimum`}>
          <div className="stack tight">
            {r.not_ranked.map((t) => (
              <div key={t.code} className="card flat row top" style={{ padding: "10px 14px" }}>
                <Link to={`/topics/${t.code}`} className="mono">{t.code}</Link>
                <span style={{ flex: 1 }}>{t.title}</span>
                <span className="row wrap" style={{ gap: 4, justifyContent: "flex-end" }}>
                  {t.reasons.map((x) => <Badge key={x} tone="tone-warn">{x}</Badge>)}
                </span>
              </div>
            ))}
          </div>
        </Section>
      )}
      <Snapshots />
      <HowItWorks r={r} />
    </div>
  );
}

// ------------------------------------------------------------------ the final three
function FinalThree({ r }: { r: RankingResult }) {
  const f = r.final_three;
  if (!f.ready || !f.report) {
    return (
      <div className="callout warn" style={{ marginBottom: 8 }}>
        <div className="strong">The final three are not ready yet.</div>
        <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>
          {(f.reasons.length ? f.reasons : ["Fewer than three finalists with reviewed scores."]).map((x) => <li key={x}>{x}</li>)}
        </ul>
      </div>
    );
  }
  return (
    <>
      {f.notes.map((n) => <div key={n} className="callout small" style={{ marginBottom: 12 }}>{n}</div>)}
      <div className="grid grid-3 picks">
        {f.report.map((p) => <PickCard key={p.code} p={p} />)}
      </div>
    </>
  );
}

function PickCard({ p }: { p: PickReport }) {
  const profile = useProfile();
  const help = profile?.plain && p.slot === "ambitious" ? "The highest upside: novelty, publishability, further study" : SLOT_HELP[p.slot];
  return (
    <div className={`card pick-card slot-${p.slot}`}>
      <div className="pick-head">
        <span className="pick-slot">{p.slot_label}</span>
        <Link to={`/topics/${p.code}`} className="mono small">{p.code}</Link>
      </div>
      <h3 className="card-title pick-title"><Link to={`/topics/${p.code}`}>{p.title}</Link></h3>
      {p.research_question && <div className="small ink-2 clamp-3">{p.research_question}</div>}
      {help && <div className="tiny muted">{help}</div>}
      <div className="pick-stats">
        <div><span className="kicker">Combined</span><strong>{p.combined != null ? Math.round(p.combined * 100) : "—"}</strong></div>
        <div><span className="kicker">Risk</span><strong>{Math.round(p.risk_index * 100)}%</strong></div>
        <div><span className="kicker">Confidence</span><ConfidenceBadge level={p.confidence} /></div>
      </div>
      <div className="small ink-2">{p.standing}</div>
      {p.why.length > 0 && (
        <div className="pick-why">
          <div className="kicker">Strongest points</div>
          <ul>{p.why.map((x) => <li key={x}>{x}</li>)}</ul>
        </div>
      )}
      <div className="acc">
        <Fold title="Risks" n={p.risks.length}><List items={p.risks} /></Fold>
        <Fold title={profile?.plain ? "Cost" : "Cost and samples"}>
          <div className="small">
            {pkrRange(p.cost.low_pkr, p.cost.high_pkr)}{p.cost.band ? ` · ${p.cost.band} band` : ""}{p.cost.basis === "estimate" ? " · rough estimate" : ""}
            {!profile?.plain && <><br />Samples: {titleCase(p.samples.availability) || "—"}{p.samples.source ? `, from ${p.samples.source}` : ""}
            {p.samples.cost_per_sample_pkr != null ? `, ${pkr(p.samples.cost_per_sample_pkr)} each` : ""}</>}
          </div>
        </Fold>
        <Fold title="Key papers" n={p.key_papers.length}>
          <div className="stack tight">
            {p.key_papers.map((k) => (
              <div key={k.code} className="small"><Link to={`/papers/${k.code}`} className="mono">{k.code}</Link> {k.title}
                <span className="muted"> · {ROLE_LABEL[k.role]}{k.year ? `, ${k.year}` : ""}</span></div>
            ))}
            {!p.key_papers.length && <span className="muted small">No papers linked.</span>}
          </div>
        </Fold>
        <Fold title="Outputs plan" n={p.outputs?.length ?? 0}><List items={(p.outputs ?? []).map((o) =>
          `${o.kind_label}: ${o.title}${o.target ? `, for ${o.target}` : ""}${o.due ? ` (${o.due})` : ""}`)} /></Fold>
        {(p.opportunities ?? []).length > 0 && <Fold title="Funding and calls" n={p.opportunities.length}><List items={p.opportunities.map((o) =>
          `${o.title} · ${o.kind_label}, ${o.status}${o.amount_pkr != null ? `, ${pkr(o.amount_pkr)}` : ""}${o.deadline ? `, deadline ${o.deadline}` : ""}`)} /></Fold>}
        <Fold title="What would change it" n={p.what_would_change_it.length}><List items={p.what_would_change_it} /></Fold>
        <Fold title={`Questions for ${supervisorName(profile)}`} n={p.questions_for_supervisor.length}><List items={p.questions_for_supervisor} /></Fold>
      </div>
    </div>
  );
}

function Fold({ title, n, children }: { title: string; n?: number; children: ReactNode }) {
  return (
    <details className="fold">
      <summary><span>{title}</span>{n !== undefined && <span className="fold-n">{n}</span>}<Icon name="expand" size={13} /></summary>
      <div className="fold-body">{children}</div>
    </details>
  );
}

function List({ items }: { items: string[] }) {
  if (!items.length) return <span className="muted small">None.</span>;
  return <ul className="small fold-list">{items.map((x) => <li key={x}>{x}</li>)}</ul>;
}

// ------------------------------------------------------------------ your judgement
const PREF: [number, string, string][] = [
  [2, "Much rather", "left"], [1, "Rather", "left"], [0, "Equal", "mid"], [-1, "Rather", "right"], [-2, "Much rather", "right"],
];

function Judgement({ r }: { r: RankingResult }) {
  const fin = [...r.finalists].sort();
  const titles = Object.fromEntries(r.ranked.map((x) => [x.code, x.title]));
  const current = new Map(r.comparisons.map((c) => [`${c.a}|${c.b}`, c.preference]));
  const save = useAction((b: { a: string; b: string; preference: number }) => api.put("/api/comparisons", b));
  const pairs: [string, string][] = [];
  fin.forEach((a, i) => fin.slice(i + 1).forEach((b) => pairs.push([a, b])));
  const done = pairs.filter(([a, b]) => current.has(`${a}|${b}`)).length;
  const j = r.judgement;
  return (
    <Section title="Your judgement" aside={fin.length >= 2 ? `${done} of ${pairs.length} pairs compared` : undefined}>
      {fin.length < 2 ? (
        <Empty title="Not enough finalists to compare">Finalists are ranked topics whose scores you have all reviewed.</Empty>
      ) : (
        <div className="card stack">
          <div className="row wrap between" style={{ gap: 12 }}>
            <div className="small ink-2" style={{ maxWidth: "70ch" }}>
              For each pair, which would you rather do as your thesis? Once every pair is compared, your judgement counts for
              {" "}{Math.round((1 - r.params.model_share) * 100)}% of each finalist's combined score.
            </div>
            {j.cr != null && <span className="small">Consistency {j.cr.toFixed(2)}{" "}
              <Badge tone={j.consistent ? "tone-ok" : "tone-warn"}>{j.consistent ? "consistent" : "contradictory: revisit some pairs"}</Badge></span>}
          </div>
          <div className="meter"><span style={{ width: `${pairs.length ? (done / pairs.length) * 100 : 0}%` }} /></div>
          <div className="pairs">
            {pairs.map(([a, b]) => {
              const v = current.get(`${a}|${b}`);
              return (
                <div key={`${a}${b}`} className={`pair ${v === undefined ? "" : "set"}`}>
                  <div className={`pair-side left ${v !== undefined && v > 0 ? "won" : ""}`} title={titles[a]}>
                    <span className="mono tiny muted">{a}</span><span className="clamp-2">{titles[a]}</span>
                  </div>
                  <div className="pref" role="radiogroup" aria-label={`${a} or ${b}`}>
                    {PREF.map(([val, label, side]) => (
                      <button key={val} role="radio" aria-checked={v === val} className={`pref-step ${side} ${v === val ? "on" : ""}`} disabled={save.busy}
                        title={val === 0 ? "About equal" : `${label} do ${val > 0 ? a : b}`}
                        onClick={() => save.run({ a, b, preference: val }).catch(() => {})}>
                        <span className="pref-dot" style={{ width: 8 + Math.abs(val) * 5, height: 8 + Math.abs(val) * 5 }} />
                        <span className="pref-label">{label}</span>
                      </button>
                    ))}
                  </div>
                  <div className={`pair-side right ${v !== undefined && v < 0 ? "won" : ""}`} title={titles[b]}>
                    <span className="mono tiny muted">{b}</span><span className="clamp-2">{titles[b]}</span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </Section>
  );
}

// ------------------------------------------------------------------ the table
function RankTable({ r }: { r: RankingResult }) {
  const nav = useNavigate();
  return (
    <div className="table-wrap">
      <table className="table">
        <thead><tr>
          <th>#</th><th>Topic</th><th className="num">Weighted</th><th className="num">Expected</th>
          {r.ranked.length > 1 && <th style={{ width: 170 }}>{titleCase(chanceOf(r.params.top_k))}</th>}<th className="num">Likely rank</th><th>Confidence</th><th>Notes</th>
        </tr></thead>
        <tbody>
          {r.ranked.map((x) => (
            <tr key={x.code} className="clickable" onClick={() => nav(`/topics/${x.code}`)}>
              <td className="serif" style={{ fontSize: 18 }}>{x.position}</td>
              <td><div>{x.title}</div><div className="small muted mono">{x.code}{x.cell ? ` · ${x.cell}` : ""}</div></td>
              <td className="num">{score(x.point_score)}</td>
              <td className="num">{score(x.expected_score)}<div className="tiny muted">{score(x.score_p05, 0)}–{score(x.score_p95, 0)}</div></td>
              {x.p_top !== null && <td><div className="row"><div style={{ flex: 1 }}><Meter value={x.p_top * 100} /></div><span className="small strong" style={{ width: 38, textAlign: "right" }}>{Math.round(x.p_top * 100)}%</span></div></td>}
              <td className="num">{x.rank_p05 === x.rank_p95 ? x.rank_p05 : `${x.rank_p05}–${x.rank_p95}`}</td>
              <td><ConfidenceBadge level={x.confidence.label} /></td>
              <td className="small">
                <div className="row wrap" style={{ gap: 4 }}>
                  {x.unreviewed.length > 0 && <Badge tone="tone-intermediate">{x.unreviewed.length} to review</Badge>}
                  {x.novelty_flag && <Badge tone="tone-warn">novelty vs signal</Badge>}
                  {r.finalists.includes(x.code) && <Badge tone="tone-accent">finalist</Badge>}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ------------------------------------------------------------------ snapshots and method
function SaveSnapshot() {
  const [open, setOpen] = useState(false);
  const [label, setLabel] = useState("");
  const save = useAction((b: object) => api.post<{ id: number }>("/api/rankings/snapshots", b), "Ranking saved");
  if (!open) return <button className="btn btn-primary" onClick={() => setOpen(true)}><Icon name="plus" size={15} />Save this ranking</button>;
  const go = () => save.run({ label: label || null }).then(() => { setLabel(""); setOpen(false); }, () => {});
  return (
    <div className="row save-snap">
      <input type="text" autoFocus placeholder="Label, e.g. Before meeting my supervisor" value={label} onChange={(e) => setLabel(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter") go(); if (e.key === "Escape") setOpen(false); }} style={{ width: 260 }} />
      <button className="btn btn-primary" disabled={save.busy} onClick={go}>Save</button>
      <button className="btn btn-ghost" onClick={() => setOpen(false)}>Cancel</button>
    </div>
  );
}

function Snapshots() {
  const { data } = useData<Snapshot[]>(["snapshots"], "/api/rankings/snapshots");
  if (!data?.length) return null;
  return (
    <Section title="Saved rankings" aside="how the order changed over time">
      <div className="table-wrap">
        <table className="table">
          <thead><tr><th>When</th><th>Label</th><th>First three, in order</th><th>Final three</th></tr></thead>
          <tbody>
            {data.map((s) => (
              <tr key={s.id}>
                <td className="nowrap">{dateTime(s.run_at)}</td>
                <td>{s.label ?? <span className="muted">—</span>}</td>
                <td className="small"><span className="mono">{s.top.join(", ") || "—"}</span>
                  {s.top.length > 1 && <div className="tiny muted">by {chanceOf(s.top_k)}</div>}</td>
                <td className="mono small">{s.final_three.join(", ") || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Section>
  );
}

function HowItWorks({ r }: { r: RankingResult }) {
  const plain = useProfile()?.plain;
  const steps = [
    ["Gate", "Only topics that pass every feasibility check, with every weighted criterion scored and minimum scores met."],
    ["Weighted score", "Each criterion scored 0–5, weighted, out of 100."],
    ["Confidence", "From the papers behind each score (systematic reviews count double, preprints half, older papers less), your review, and for novelty a disconfirmation search."],
    ["Robustness", `${r.params.runs.toLocaleString("en-US")} runs vary every weight by up to ±${Math.round(r.params.weight_jitter * 100)}% and every score by its confidence (high ±${r.params.spread.high}, medium ±${r.params.spread.medium}, low ±${r.params.spread.low}). The order is the ${chanceOf(r.params.top_k)}.${r.params.top_k === 1
      ? " With three ranked topics or fewer, every topic is always in the top 3, so that chance would say nothing." : ""}`],
    ["Finalists", `Up to ${r.params.finalists_max} ranked topics whose scores you have all reviewed.`],
    ["Your judgement", `Head-to-head comparisons of the finalists, ${Math.round((1 - r.params.model_share) * 100)}% of the combined score, with a check for contradictions when three or more are compared.`],
    ["The final three", `With four or more finalists: safe, ambitious and balanced${plain ? "" : ", never two from the same disease-map cell or pathogen"}. With exactly three, all three are shown, highest combined score first.`],
  ];
  return (
    <details style={{ marginTop: 34 }}>
      <summary className="section-title" style={{ cursor: "pointer", margin: 0, display: "list-item" }}>How the ranking works</summary>
      <div className="card stack" style={{ marginTop: 12 }}>
        {steps.map(([name, text], i) => (
          <div key={name} className="row top">
            <span className="serif" style={{ fontSize: 20, color: "var(--accent)", width: 22, flexShrink: 0 }}>{i + 1}</span>
            <div><div className="strong">{name}</div><div className="small ink-2">{text}</div></div>
          </div>
        ))}
      </div>
    </details>
  );
}
