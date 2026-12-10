import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useQueries } from "@tanstack/react-query";
import { api } from "../api/client";
import type { RankingResult, TopicCard, TopicRow, TopicStatus } from "../api/types";
import { Badge, Dots, Empty, Loading, Meter, PageHeader } from "../components/ui";
import { ConfidenceBadge } from "../components/gaps";
import { Icon } from "../components/Icon";
import { GATE, TOPIC_STATUS, pkrRange, score, titleCase } from "../lib/format";
import { useAction, useData } from "../lib/hooks";

const MAX = 5;
const ON_LIST = (s: TopicStatus) => s === "shortlisted" || s === "finalist" || s === "chosen";

/** The index of the best value in a row (highest, or lowest when lower is better), or -1 when it cannot be told apart. */
function bestOf(values: (number | null | undefined)[], lowerIsBetter = false): number {
  const known = values.map((v, i) => [v, i] as const).filter(([v]) => v != null) as [number, number][];
  if (known.length < 2) return -1;
  const target = lowerIsBetter ? Math.min(...known.map(([v]) => v)) : Math.max(...known.map(([v]) => v));
  const winners = known.filter(([v]) => v === target);
  return winners.length === 1 ? winners[0][1] : -1;
}

export function ComparePage() {
  const list = useData<TopicRow[]>(["topics", "all"], "/api/topics");
  const rk = useData<RankingResult>(["rankings", "light"], "/api/rankings?report=0");
  const [chosen, setChosen] = useState<string[]>(() => {
    try { return JSON.parse(sessionStorage.getItem("compare") || "[]"); } catch { return []; }
  });
  const choose = (next: string[]) => {
    setChosen(next);
    try { sessionStorage.setItem("compare", JSON.stringify(next)); } catch { /* private mode */ }
  };
  const cards = useQueries({
    queries: chosen.map((code) => ({ queryKey: ["topic", code], queryFn: () => api.get<TopicCard>(`/api/topics/${code}`) })),
  });
  const setStatus = useAction((b: { code: string; status: TopicStatus }) => api.patch(`/api/topics/${b.code}`, { status: b.status }),
    "Status changed");
  const toggle = (code: string) => choose(chosen.includes(code) ? chosen.filter((x) => x !== code) : chosen.length >= MAX ? chosen : [...chosen, code]);
  const loaded = chosen.map((c) => cards[chosen.indexOf(c)]?.data).filter(Boolean) as TopicCard[];
  const ranked = new Map((rk.data?.ranked ?? []).map((r) => [r.code, r]));
  const topics = (list.data ?? []).filter((t) => t.status !== "dropped" || chosen.includes(t.code));
  const shortlist = topics.filter((t) => ON_LIST(t.status));
  const top = (rk.data?.ranked ?? []).slice(0, MAX).map((r) => r.code);
  const cols = { gridTemplateColumns: `170px repeat(${loaded.length}, minmax(140px, 1fr))`, minWidth: 170 + loaded.length * 140 };

  const row = (label: ReactNode, cells: ReactNode[], best = -1, hint?: string) => (
    <div className="cmp-row" style={cols}>
      <div className="cmp-label">{label}{hint && <div className="tiny muted">{hint}</div>}</div>
      {cells.map((c, i) => <div key={loaded[i].code} className={`cmp-cell ${i === best ? "best" : ""}`}>{c}{i === best && <span className="best-tag">best</span>}</div>)}
    </div>
  );
  const group = (title: string) => <div className="cmp-group" style={cols}><div>{title}</div></div>;

  return (
    <div className="page">
      <PageHeader kicker="Topics · Compare and shortlist" title="Side by side"
        subtitle="Compare up to five topics on every score, the ranking's robustness, risk and cost. Shortlist the ones worth taking further: it is your working list, and the ranking does not depend on it."
        actions={<>
          <button className="btn" disabled={!top.length} onClick={() => choose(top)}>Compare the top {Math.min(MAX, top.length) || ""}</button>
          <button className="btn" disabled={!shortlist.length} onClick={() => choose(shortlist.slice(0, MAX).map((t) => t.code))}>
            Compare the shortlist ({shortlist.length})</button>
        </>} />
      {list.isLoading ? <Loading /> : !topics.length ? <Empty title="No topics to compare yet" /> : (
        <>
          <div className="cmp-picker card">
            <div className="row between" style={{ marginBottom: 10 }}>
              <span className="small strong">Choose up to {MAX} topics <span className="muted">· {chosen.length} chosen</span></span>
              {chosen.length > 0 && <button className="btn btn-ghost btn-sm" onClick={() => choose([])}>Clear</button>}
            </div>
            <div className="cmp-options">
              {topics.map((t) => {
                const on = chosen.includes(t.code);
                return (
                  <button key={t.code} className={`cmp-option ${on ? "on" : ""}`} onClick={() => toggle(t.code)}
                    disabled={!on && chosen.length >= MAX} aria-pressed={on} title={t.title}>
                    <span className="cmp-check">{on && <Icon name="check" size={12} />}</span>
                    <span className="mono tiny">{t.code}</span>
                    <span className="cmp-option-title">{t.title}</span>
                    {ON_LIST(t.status) && <span className="cmp-star" title="On your shortlist">★</span>}
                  </button>
                );
              })}
            </div>
          </div>

          {chosen.length > 0 && loaded.length < chosen.length ? <Loading what="Topics" /> : loaded.length === 0 ? (
            <Empty title="Choose topics above">Or compare the top of the ranking, or your shortlist (★), with the buttons at the top.</Empty>
          ) : (
            <div className="cmp card">
              <div className="cmp-head" style={cols}>
                <div />
                {loaded.map((t) => (
                  <div key={t.code} className="cmp-topic">
                    <div className="row between">
                      <Link to={`/topics/${t.code}`} className="mono small">{t.code}</Link>
                      <button className="icon-x" onClick={() => toggle(t.code)} aria-label={`Remove ${t.code} from the comparison`} title="Remove from the comparison">×</button>
                    </div>
                    <Link to={`/topics/${t.code}`} className="cmp-title clamp-3">{t.title}</Link>
                    <div className="row wrap" style={{ gap: 6 }}>
                      <Badge tone={ON_LIST(t.status) ? "tone-accent" : t.status === "dropped" ? "tone-bad" : ""}>{TOPIC_STATUS[t.status]}</Badge>
                      {!ON_LIST(t.status) && t.status !== "dropped" && (
                        <button className="btn btn-sm" disabled={setStatus.busy} onClick={() => setStatus.run({ code: t.code, status: "shortlisted" }).catch(() => {})}>★ Shortlist</button>)}
                      {t.status === "shortlisted" && <>
                        <button className="btn btn-sm" disabled={setStatus.busy} onClick={() => setStatus.run({ code: t.code, status: "finalist" }).catch(() => {})}>Make finalist</button>
                        <button className="btn btn-sm btn-ghost" disabled={setStatus.busy} onClick={() => setStatus.run({ code: t.code, status: "candidate" }).catch(() => {})}>Remove</button>
                      </>}
                      {t.status === "finalist" && (
                        <button className="btn btn-sm btn-ghost" disabled={setStatus.busy} onClick={() => setStatus.run({ code: t.code, status: "shortlisted" }).catch(() => {})}>Back to shortlist</button>)}
                    </div>
                  </div>
                ))}
              </div>

              {group("Headline")}
              {(() => {
                const ws = loaded.map((t) => t.scores.point_score);
                return row("Weighted score", ws.map((v) => <span className="cmp-big">{score(v)}<span className="tiny muted"> / 100</span></span>), bestOf(ws));
              })()}
              {(() => {
                const p = loaded.map((t) => ranked.get(t.code)?.p_top ?? null);
                return row("Chance of top 3", loaded.map((t, i) => {
                  const r = ranked.get(t.code);
                  return r ? <div className="stack tight" style={{ width: "100%" }}>
                    <div className="row"><div style={{ flex: 1 }}><Meter value={(p[i] ?? 0) * 100} /></div><strong className="small">{Math.round((p[i] ?? 0) * 100)}%</strong></div>
                    <span className="tiny muted">likely rank {r.rank_p05 === r.rank_p95 ? r.rank_p05 : `${r.rank_p05}–${r.rank_p95}`}</span>
                  </div> : <span className="muted small">not ranked</span>;
                }), bestOf(p), "across simulated weightings");
              })()}
              {row("Confidence", loaded.map((t) => Object.keys(t.confidence.by_criterion).length ? <ConfidenceBadge level={t.confidence.label} /> : <span className="muted">—</span>))}
              {(() => {
                const risk = loaded.map((t) => ranked.get(t.code)?.risk.value ?? null);
                return row("Risk", risk.map((v) => v == null ? <span className="muted">—</span> : <span>{Math.round(v * 100)}%</span>), bestOf(risk, true), "lower is better");
              })()}

              {group("Scores by criterion")}
              {loaded[0].scores.criteria.map((c) => {
                const vals = loaded.map((t) => t.scores.criteria.find((x) => x.key === c.key)?.value ?? null);
                return (
                  <div key={c.key}>{row(c.label, loaded.map((t, i) => (
                    <span className="nowrap"><Dots value={vals[i]} /> <span className="small strong">{score(vals[i])}</span>
                      {t.confidence.by_criterion[c.key] && <span className="tiny muted"> · {t.confidence.by_criterion[c.key].level}</span>}</span>
                  )), bestOf(vals), c.weight ? `weight ${c.weight}` : "not weighted")}</div>
                );
              })}

              {group("Feasibility")}
              {row("Gate", loaded.map((t) => <Badge tone={GATE[t.gate.overall].tone} dot>{GATE[t.gate.overall].label}</Badge>))}
              {(() => {
                const high = loaded.map((t) => t.cost.high_pkr);
                return row("Cost", loaded.map((t) => <span>{pkrRange(t.cost.low_pkr, t.cost.high_pkr)}{t.cost.band ? <div className="tiny muted">{t.cost.band} band</div> : null}</span>),
                  bestOf(high, true), "lower is better");
              })()}
              {row("Samples", loaded.map((t) => <span className="small">{titleCase(t.sample_availability) || "—"}{t.sample_source ? <div className="tiny muted">{t.sample_source}</div> : null}</span>))}
              {row("Built on", loaded.map((t) => <span className="small">{t.cell ? `${t.cell.code} · ${t.cell.system}` : "—"}
                {t.lens_items.length > 0 && <div className="tiny muted mono">{t.lens_items.map((l) => l.code).join(", ")}</div>}</span>))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
