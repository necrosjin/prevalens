import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { PickReport, RankingResult, Snapshot } from "../api/types";
import { Badge, Empty, ErrorBox, Loading, Meter, PageHeader, Section } from "../components/ui";
import { Icon } from "../components/Icon";
import { ConfidenceBadge } from "../components/gaps";
import { ROLE_LABEL, dateTime, pkr, pkrRange, score, titleCase } from "../lib/format";
import { useAction, useData } from "../lib/hooks";
import { supervisorName, useProfile } from "../lib/profile";

const SLOT_TONE: Record<string, string> = { safe: "tone-ok", ambitious: "tone-intermediate", balanced: "tone-accent" };
const SLOT_HELP: Record<string, string> = {
  safe: "Best overall among the lowest-risk finalists",
  ambitious: "The highest upside: novelty, publishability, PhD-lab fit",
  balanced: "Best combined score among the rest",
};

export function RankingPage() {
  const { data: r, isLoading, error } = useData<RankingResult>(["rankings"], "/api/rankings");
  if (isLoading) return <div className="page"><Loading what="Running 10,000 simulations" /></div>;
  if (error || !r) return <div className="page"><ErrorBox error={error} /></div>;
  return (
    <div className="page">
      <PageHeader kicker="Topics · Ranking" title="The best three, and why"
        subtitle={<>Weights: {r.weight_set.name} <Badge tone={r.weight_set.status === "approved" ? "tone-ok" : "tone-warn"}>
          {r.weight_set.status === "approved" ? "approved" : "proposal"}</Badge> · {r.params.runs.toLocaleString("en-US")} simulated
          weightings · {r.budget.applies === false ? "no budget limit" : <>budget {pkr(r.budget.amount_pkr)}{r.budget.provisional ? " (provisional)" : ""}</>}</>}
        actions={<>
          <button className="btn" onClick={() => window.print()}><Icon name="external" size={15} />Print or save as PDF</button>
          <SaveSnapshot />
        </>} />
      <FinalThree r={r} />
      <Judgement r={r} />
      <Section title="Robust ranking" aside="ordered by the chance of staying in the top 3">
        {r.ranked.length ? <RankTable r={r} /> : (
          <Empty title="Nothing can be ranked yet">A topic is ranked once it passes every gate check and every weighted criterion is scored.</Empty>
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
                    ? `${(t.score_range[0] / 20).toFixed(2)} to ${(t.score_range[1] / 20).toFixed(2)} once ${t.unscored.join(", ")} ${t.unscored.length > 1 ? "are" : "is"} in`
                    : "all criteria scored"}</div>
                </div>
              </div>
            ))}
          </div>
        </Section>
      )}
      {r.not_ranked.length > 0 && (
        <Section title="Not ranked" aside={`${r.not_ranked.length} with a failed check, a design that cannot answer, or a score below its minimum`}>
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
      <div className="grid grid-3">
        {f.report.map((p) => <PickCard key={p.code} p={p} />)}
      </div>
    </>
  );
}

function PickCard({ p }: { p: PickReport }) {
  const profile = useProfile();
  return (
    <div className="card stack" style={{ gap: 10 }}>
      <div className="row between">
        <Badge tone={SLOT_TONE[p.slot]}>{p.slot_label}</Badge>
        <Link to={`/topics/${p.code}`} className="mono small">{p.code}</Link>
      </div>
      <h3 className="card-title" style={{ fontSize: 20 }}>{p.title}</h3>
      {p.research_question && <div className="small ink-2">{p.research_question}</div>}
      <div className="tiny muted">{SLOT_HELP[p.slot]}</div>
      <div className="row small" style={{ gap: 14 }}>
        <span><span className="muted">Combined </span><strong>{p.combined != null ? Math.round(p.combined * 100) : "—"}</strong></span>
        <span><span className="muted">Risk </span><strong>{Math.round(p.risk_index * 100)}%</strong></span>
        <span className="row" style={{ gap: 4 }}><span className="muted">Confidence</span><ConfidenceBadge level={p.confidence} /></span>
      </div>
      <Part title="Why it won" items={p.why} open />
      <Part title="Risks" items={p.risks} />
      <details>
        <summary className="strong small" style={{ cursor: "pointer" }}>Cost and samples</summary>
        <div className="small" style={{ marginTop: 6 }}>
          {pkrRange(p.cost.low_pkr, p.cost.high_pkr)}{p.cost.band ? ` · ${p.cost.band} band` : ""}{p.cost.basis === "estimate" ? " · rough estimate" : ""}
          <br />Samples: {titleCase(p.samples.availability) || "—"}{p.samples.source ? `, from ${p.samples.source}` : ""}
          {p.samples.cost_per_sample_pkr != null ? `, ${pkr(p.samples.cost_per_sample_pkr)} each` : ""}
        </div>
      </details>
      <details>
        <summary className="strong small" style={{ cursor: "pointer" }}>Key papers ({p.key_papers.length})</summary>
        <div className="stack tight" style={{ marginTop: 6 }}>
          {p.key_papers.map((k) => (
            <div key={k.code} className="small"><Link to={`/papers/${k.code}`} className="mono">{k.code}</Link> {k.title}
              <span className="muted"> · {ROLE_LABEL[k.role]}{k.year ? `, ${k.year}` : ""}</span></div>
          ))}
          {!p.key_papers.length && <span className="muted small">No papers linked.</span>}
        </div>
      </details>
      <Part title={`Outputs plan (${p.outputs?.length ?? 0})`} items={(p.outputs ?? []).map((o) =>
        `${o.kind_label}: ${o.title}${o.target ? `, for ${o.target}` : ""}${o.due ? ` (${o.due})` : ""}`)} />
      {(p.opportunities ?? []).length > 0 && <Part title="Funding and calls" items={p.opportunities.map((o) =>
        `${o.title} · ${o.kind_label}, ${o.status}${o.amount_pkr != null ? `, ${pkr(o.amount_pkr)}` : ""}${o.deadline ? `, deadline ${o.deadline}` : ""}`)} />}
      <Part title="What would change it" items={p.what_would_change_it} />
      <Part title={`Questions for ${supervisorName(profile)}`} items={p.questions_for_supervisor} />
    </div>
  );
}

function Part({ title, items, open = false }: { title: string; items: string[]; open?: boolean }) {
  return (
    <details open={open}>
      <summary className="strong small" style={{ cursor: "pointer" }}>{title}</summary>
      <ul className="small" style={{ margin: "6px 0 0", paddingLeft: 18 }}>
        {items.map((x) => <li key={x} style={{ marginBottom: 3 }}>{x}</li>)}
      </ul>
    </details>
  );
}

// ------------------------------------------------------------------ your judgement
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
          <div className="small ink-2">
            For each pair, which would you rather do as your thesis? Once every pair is compared, your judgement counts for
            {" "}{Math.round((1 - r.params.model_share) * 100)}% of each finalist's combined score.
            {j.cr != null && <> Consistency ratio <strong>{j.cr.toFixed(2)}</strong>{" "}
              <Badge tone={j.consistent ? "tone-ok" : "tone-warn"}>{j.consistent ? "consistent" : "contradictory: revisit some pairs"}</Badge></>}
          </div>
          <div className="stack tight">
            {pairs.map(([a, b]) => {
              const v = current.get(`${a}|${b}`);
              const opts: [number, string][] = [[2, `${a} ≫`], [1, `${a} >`], [0, "="], [-1, `< ${b}`], [-2, `≪ ${b}`]];
              return (
                <div key={`${a}${b}`} className="row" style={{ gap: 12 }}>
                  <div style={{ flex: 1, textAlign: "right" }} className="small" title={titles[a]}><span className="mono">{a}</span> <span className="clamp-2">{titles[a]}</span></div>
                  <div className="row" style={{ gap: 4, flex: "none" }}>
                    {opts.map(([val, label]) => (
                      <button key={val} className={`btn btn-sm ${v === val ? "btn-primary" : ""}`} disabled={save.busy}
                        title={val === 2 ? `Strongly prefer ${a}` : val === 1 ? `Prefer ${a}` : val === 0 ? "Equal" : val === -1 ? `Prefer ${b}` : `Strongly prefer ${b}`}
                        onClick={() => save.run({ a, b, preference: val }).catch(() => {})}>{label}</button>
                    ))}
                  </div>
                  <div style={{ flex: 1 }} className="small" title={titles[b]}><span className="mono">{b}</span> <span className="clamp-2">{titles[b]}</span></div>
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
          <th style={{ width: 170 }}>Chance of top 3</th><th className="num">Likely rank</th><th>Confidence</th><th>Notes</th>
        </tr></thead>
        <tbody>
          {r.ranked.map((x) => (
            <tr key={x.code} className="clickable" onClick={() => nav(`/topics/${x.code}`)}>
              <td className="serif" style={{ fontSize: 18 }}>{x.position}</td>
              <td><div>{x.title}</div><div className="small muted mono">{x.code}{x.cell ? ` · ${x.cell}` : ""}</div></td>
              <td className="num">{score(x.point_score)}</td>
              <td className="num">{score(x.expected_score)}<div className="tiny muted">{score(x.score_p05, 0)}–{score(x.score_p95, 0)}</div></td>
              <td><div className="row"><div style={{ flex: 1 }}><Meter value={x.p_top * 100} /></div><span className="small strong" style={{ width: 38, textAlign: "right" }}>{Math.round(x.p_top * 100)}%</span></div></td>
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
  const [label, setLabel] = useState("");
  const save = useAction((b: object) => api.post<{ id: number }>("/api/rankings/snapshots", b), "Ranking saved");
  return (
    <div className="row">
      <input type="text" placeholder="Label (optional)" value={label} onChange={(e) => setLabel(e.target.value)} style={{ width: 180 }} />
      <button className="btn btn-primary" disabled={save.busy} onClick={() => save.run({ label: label || null }).then(() => setLabel(""), () => {})}>
        Save this ranking</button>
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
          <thead><tr><th>When</th><th>Label</th><th>Top 3</th><th>Final three</th></tr></thead>
          <tbody>
            {data.map((s) => (
              <tr key={s.id}>
                <td className="nowrap">{dateTime(s.run_at)}</td>
                <td>{s.label ?? <span className="muted">—</span>}</td>
                <td className="mono small">{s.top.join(", ") || "—"}</td>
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
  const steps = [
    ["Gate", "Only topics that pass every feasibility check, with every weighted criterion scored and minimum scores met."],
    ["Weighted score", "Each criterion scored 0–5, weighted, out of 100."],
    ["Confidence", "From the papers behind each score (systematic reviews count double, preprints half, older papers less), your review, and for novelty a disconfirmation search."],
    ["Robustness", `${r.params.runs.toLocaleString("en-US")} runs vary every weight by up to ±${Math.round(r.params.weight_jitter * 100)}% and every score by its confidence (high ±${r.params.spread.high}, medium ±${r.params.spread.medium}, low ±${r.params.spread.low}). The order is the chance of staying in the top 3.`],
    ["Finalists", `Up to ${r.params.finalists_max} ranked topics whose scores you have all reviewed.`],
    ["Your judgement", `Head-to-head comparisons of the finalists, ${Math.round((1 - r.params.model_share) * 100)}% of the combined score, with a check for contradictions.`],
    ["The final three", "Safe, ambitious and balanced, never two from the same disease-map cell or pathogen."],
  ];
  return (
    <details style={{ marginTop: 34 }}>
      <summary className="section-title" style={{ cursor: "pointer", margin: 0 }}>How the ranking works</summary>
      <div className="card stack" style={{ marginTop: 12 }}>
        {steps.map(([name, text], i) => (
          <div key={name} className="row top">
            <span className="serif" style={{ fontSize: 20, color: "var(--accent)", width: 22 }}>{i + 1}</span>
            <div><div className="strong">{name}</div><div className="small ink-2">{text}</div></div>
          </div>
        ))}
      </div>
    </details>
  );
}
