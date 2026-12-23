import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api, download, qs } from "../api/client";
import type { Decision, DecisionCheck, DecisionScore, DecisionTopic, GivenBy, TopicRow, TopicStatus, WhyNot } from "../api/types";
import { Badge, Dots, Empty, ErrorBox, Field, Loading, PageHeader, Section } from "../components/ui";
import { ConfidenceBadge } from "../components/gaps";
import { Icon } from "../components/Icon";
import { TOPIC_STATUS, score } from "../lib/format";
import { useAction, useData, useToast } from "../lib/hooks";
import { METHOD_NOT_CHECKED, useProfile } from "../lib/profile";

const MAX = 3;
const ON_LIST = (s: TopicStatus) => s === "shortlisted" || s === "finalist" || s === "chosen";
const GIVEN_BY: Record<GivenBy, { label: string; tone: string }> = {
  me: { label: "You", tone: "tone-accent" },
  claude_accepted: { label: "Claude, accepted by you", tone: "tone-ok" },
  claude_unreviewed: { label: "Claude, not reviewed yet", tone: "tone-warn" },
};

const CHECK: Record<DecisionCheck["result"], { label: string; tone: string }> = {
  fail: { label: "Failed", tone: "tone-bad" }, open: { label: "Not settled", tone: "tone-warn" }, not_checked: { label: "Not checked", tone: "" },
};

/** The index of the only highest value in a row, or -1 when it cannot be told apart. */
function bestOf(values: (number | null)[]): number {
  const known = values.filter((v) => v != null) as number[];
  const top = Math.max(...known);
  return known.length > 1 && known.filter((v) => v === top).length === 1 ? values.indexOf(top) : -1;
}

export function ComparePage() {
  const toast = useToast();
  const plain = useProfile()?.plain;
  const list = useData<TopicRow[]>(["topics", "all"], "/api/topics");
  const [chosen, setChosen] = useState<string[]>(() => {
    try { return JSON.parse(sessionStorage.getItem("compare") || "[]"); } catch { return []; }
  });
  const [exporting, setExporting] = useState(false);
  const choose = (next: string[]) => {
    setChosen(next);
    try { sessionStorage.setItem("compare", JSON.stringify(next)); } catch { /* private mode */ }
  };
  const topics = (list.data ?? []).filter((t) => t.status !== "dropped");
  const shortlist = topics.filter((t) => ON_LIST(t.status)).slice(0, MAX).map((t) => t.code);
  // Nothing chosen: the service starts with the top three.
  const codes = chosen.filter((c) => topics.some((t) => t.code === c)).slice(0, MAX);
  const { data: d, error } = useQuery<Decision>({
    queryKey: ["decision", ...codes], queryFn: () => api.get<Decision>(`/api/decision${qs({ codes: codes.join(",") })}`),
    enabled: !!list.data, placeholderData: keepPreviousData,
  });
  const setStatus = useAction((b: { code: string; status: TopicStatus }) => api.patch(`/api/topics/${b.code}`, { status: b.status }),
    "Status changed");

  if (list.isLoading) return <div className="page"><Loading /></div>;
  const slots = codes.length ? codes : (d?.topics ?? []).map((t) => t.code);
  const swap = (i: number, code: string) => choose(code ? [...slots.slice(0, i), code, ...slots.slice(i + 1)] : slots.filter((_, j) => j !== i));
  const exportPage = async () => {
    setExporting(true);
    try {
      await download(`/api/decision/export${qs({ codes: slots.join(",") })}`, `topic-decision-${d?.date}.html`);
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "error");
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="page">
      <PageHeader kicker="Topics · Compare" title="Why this topic?"
        subtitle="Up to three topics side by side. For every score: the reason, the papers behind it, and who gave it."
        actions={<div className="cmp-export">
          <button className="btn btn-primary" disabled={!d?.topics.length || exporting} onClick={() => void exportPage()}>
            <Icon name="external" size={15} />Export for supervisor</button>
          <span className="tiny">Saves one page you can send. For a PDF, open it and print to PDF.</span>
        </div>} />
      {error ? <ErrorBox error={error} /> : list.error ? <ErrorBox error={list.error} /> : !d ? <Loading what="Topics" /> : (
        <>
          {plain && <div className="callout warn small" style={{ marginBottom: 12 }}>{METHOD_NOT_CHECKED}</div>}
          {topics.length > 0 && (
            <div className="cmp-picker card">
              {Array.from({ length: Math.min(MAX, slots.length + 1, topics.length) }, (_, i) => (
                <Field key={i} label={`Topic ${i + 1}`}>
                  <select value={slots[i] ?? ""} onChange={(e) => swap(i, e.target.value)}>
                    {(i > 0 || !slots[i]) && <option value="">{slots[i] ? "Remove" : "Add a topic"}</option>}
                    {topics.map((t) => <option key={t.code} value={t.code} disabled={t.code !== slots[i] && slots.includes(t.code)}>{t.code} · {t.title}</option>)}
                  </select>
                </Field>
              ))}
              <div className="row wrap cmp-picker-actions">
                <button className="btn btn-sm" onClick={() => choose([])}>Use the top three</button>
                <button className="btn btn-sm" disabled={!shortlist.length} onClick={() => choose(shortlist)}>Use my shortlist ({shortlist.length})</button>
              </div>
            </div>
          )}
          {d.topics.length > 0 ? <>
            <div className="callout" role="status">{d.summary}</div>
            <Table d={d} busy={setStatus.busy} onStatus={(code, status) => { setStatus.run({ code, status }).catch(() => {}); }} />
          </> : <Empty title={d.summary}>Add topics on the Topics page, then come back to compare them.</Empty>}
          {(d.why_not.length > 0 || d.dropped.length > 0) && (
            <Section title="Why not the others" aside="worked out from the scores, checks and reasons above">
              <div className="stack">
                {d.why_not.map((w) => <WhyNotCard key={w.code} w={w} leader={d.leader ?? ""} />)}
                {d.dropped.length > 0 && (
                  <div className="card">
                    <h3 className="card-title">Dropped earlier</h3>
                    <ul className="cmp-list">
                      {d.dropped.map((t) => <li key={t.code}><Link to={`/topics/${t.code}`} className="mono">{t.code}</Link> <span className="strong">{t.title}</span>
                        <div className="ink-2">{t.reason ?? "No reason was recorded."}</div></li>)}
                    </ul>
                  </div>
                )}
              </div>
            </Section>
          )}
        </>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ side by side
function Table({ d, busy, onStatus }: { d: Decision; busy: boolean; onStatus: (code: string, status: TopicStatus) => void }) {
  const n = d.topics.length;
  const plain = useProfile()?.plain;
  const lead = (t: DecisionTopic) => (t.code === d.leader ? "lead" : undefined);
  const row = (key: string, label: ReactNode, cells: ReactNode[]) => (
    <tbody key={key}>
      <tr className="cmp-name"><th colSpan={n} scope="colgroup">{label}</th></tr>
      <tr>{cells.map((c, i) => <td key={d.topics[i].code} className={lead(d.topics[i])}>{c}</td>)}</tr>
    </tbody>
  );
  return (
    <div className="card cmp-wrap">
      <table className="cmp">
        <thead>
          <tr>{d.topics.map((t) => <th key={t.code} scope="col" className={lead(t)}><TopicHead t={t} leads={t.code === d.leader} busy={busy} onStatus={onStatus} /></th>)}</tr>
        </thead>
        {d.topics[0].scores.map((c, k) => {
          const best = bestOf(d.topics.map((t) => t.scores[k].value));
          return row(c.key, <>{c.label} <span className="muted">{c.weight ? `counts for ${score(c.weight)} of 100` : "not counted"}</span></>,
            d.topics.map((t, i) => <ScoreCell key={t.code} code={t.code} s={t.scores[k]} papers={d.papers} best={i === best} />));
        })}
        {row("checks", "Checks not passed", d.topics.map((t) => <Checks items={t.checks} />))}
        {row("confidence", <>Confidence <span className="muted">how strong the papers behind the scores are</span></>, d.topics.map((t) => <ConfidenceBadge level={t.confidence} />))}
        {row("risk", <>Risk <span className="muted">lower is better</span></>, d.topics.map((t) => `${Math.round(t.risk * 100)}%`))}
        {row("cost", "Cost", d.topics.map((t) => t.cost))}
        {d.topics.some((t) => t.samples) && row("samples", plain ? "Sources or data" : "Samples or data", d.topics.map((t) => t.samples ?? "Not recorded"))}
      </table>
    </div>
  );
}

function TopicHead({ t, leads, busy, onStatus }: { t: DecisionTopic; leads: boolean; busy: boolean; onStatus: (code: string, status: TopicStatus) => void }) {
  const button = (label: string, status: TopicStatus, ghost = false) => (
    <button className={`btn btn-sm ${ghost ? "btn-ghost" : ""}`} disabled={busy} aria-label={`${label}: ${t.code}`} onClick={() => onStatus(t.code, status)}>{label}</button>);
  return (
    <div className="stack tight">
      <div className="row wrap" style={{ gap: 6 }}>
        <Link to={`/topics/${t.code}`} className="mono small">{t.code}</Link>
        {leads && <Badge tone="tone-accent">Leading</Badge>}
        <Badge tone={ON_LIST(t.status) ? "tone-accent" : ""}>{TOPIC_STATUS[t.status]}</Badge>
      </div>
      <Link to={`/topics/${t.code}`} className="cmp-title">{t.title}</Link>
      <div className="small ink-2">{t.question ?? "No question written yet."}</div>
      {t.total == null ? <div className="small muted">Not scored yet</div> : (
        <div><span className="cmp-big">{t.total.toFixed(1)}</span><span className="small ink-2"> out of 100</span>
          {t.missing.length > 0 && t.range && <div className="tiny ink-2">On {t.scored} of {t.criteria} criteria. The full score could be {t.range[0].toFixed(1)} to {t.range[1].toFixed(1)}.</div>}</div>
      )}
      <div className="row wrap" style={{ gap: 6 }}>
        {!ON_LIST(t.status) && button("★ Shortlist", "shortlisted")}
        {t.status === "shortlisted" && <>{button("Make finalist", "finalist")}{button("Remove from shortlist", "candidate", true)}</>}
        {t.status === "finalist" && button("Back to shortlist", "shortlisted", true)}
      </div>
    </div>
  );
}

function ScoreCell({ code, s, papers, best }: { code: string; s: DecisionScore; papers: Decision["papers"]; best: boolean }) {
  if (s.value == null || !s.given_by) return <><span className="mono tiny muted">{code}</span><div className="muted">{s.weight ? "Not scored yet" : "No score needed"}</div></>;
  const by = GIVEN_BY[s.given_by];
  return (
    <>
      <div className="row wrap cmp-score">
        <span className="mono tiny muted">{code}</span><Dots value={s.value} /><span className="strong nowrap">{score(s.value)} out of 5</span>
        {best && <span className="best-tag">best</span>}
      </div>
      <p className="cmp-reason">{s.reason}</p>
      <div className="tiny ink-2">Given by <Badge tone={by.tone}>{by.label}</Badge></div>
      {s.papers.length === 0 ? <div className="tiny muted">No paper attached</div> : (
        <ul className="cmp-papers">
          {papers.filter((p) => s.papers.includes(p.code)).map((p) => (
            <li key={p.code}><Link to={`/papers/${p.code}`} className="mono">{p.code}</Link> {p.title}{p.year ? `, ${p.year}` : ""}
              {p.link && <> · <a href={p.link} target="_blank" rel="noreferrer" aria-label={`Open ${p.code} on the web`}>open</a></>}</li>
          ))}
        </ul>
      )}
    </>
  );
}

function Checks({ items }: { items: DecisionTopic["checks"] }) {
  const shown = items.filter((c) => c.why !== METHOD_NOT_CHECKED);      // said once, at the top of the page
  if (!shown.length) return <span className="ink-2">None. Every {shown.length < items.length ? "other check" : "check"} is passed.</span>;
  return (
    <ul className="cmp-list">
      {shown.map((c) => <li key={c.label + c.why}><Badge tone={CHECK[c.result].tone}>{CHECK[c.result].label}</Badge> {c.label}
        <div className="ink-2">{c.why}</div></li>)}
    </ul>
  );
}

// ------------------------------------------------------------------ why not the others
function WhyNotCard({ w, leader }: { w: WhyNot; leader: string }) {
  const side = (title: string, items: WhyNot["behind"]) => items.length > 0 && (
    <div>
      <div className="strong">{title}</div>
      <ul className="cmp-list">
        {items.map((x) => <li key={x.label}><span className="strong">{x.label}:</span> {x.text}
          <div className="ink-2">Reason ({GIVEN_BY[x.given_by].label}): {x.reason}</div></li>)}
      </ul>
    </div>
  );
  return (
    <div className="card">
      <h3 className="card-title"><Link to={`/topics/${w.code}`} className="mono">{w.code}</Link> {w.title}</h3>
      <p className="cmp-verdict">{w.verdict}</p>
      <div className="cmp-sides">
        {side("Where it lost most", w.behind)}
        {side(`Where it is better than ${leader}`, w.ahead)}
        {w.checks.length > 0 && <div><div className="strong">Checks that failed or are still open</div><Checks items={w.checks} /></div>}
        {w.missing.length > 0 && <div><div className="strong">Not scored yet</div><div className="ink-2">{w.missing.join(", ")}</div></div>}
      </div>
    </div>
  );
}
