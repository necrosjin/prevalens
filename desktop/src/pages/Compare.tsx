import { useState } from "react";
import { Link } from "react-router-dom";
import { useQueries } from "@tanstack/react-query";
import { api } from "../api/client";
import type { RankingResult, TopicCard, TopicRow, TopicStatus } from "../api/types";
import { Badge, Dots, Empty, Loading, PageHeader } from "../components/ui";
import { ConfidenceBadge } from "../components/gaps";
import { GATE, TOPIC_STATUS, pkrRange, score } from "../lib/format";
import { useAction, useData } from "../lib/hooks";

const MAX = 5;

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
  const loaded = cards.map((c) => c.data).filter(Boolean) as TopicCard[];
  const ranked = new Map((rk.data?.ranked ?? []).map((r) => [r.code, r]));
  const shortlist = (list.data ?? []).filter((t) => t.status === "shortlisted" || t.status === "finalist");
  const top = (rk.data?.ranked ?? []).slice(0, MAX).map((r) => r.code);

  return (
    <div className="page">
      <PageHeader kicker="Topics · Compare and shortlist" title="Side by side"
        subtitle="Compare up to five topics on every score, the ranking's robustness, risk and cost. Shortlist the ones worth taking further; the ranking does not depend on it, it is your working list."
        actions={<>
          <button className="btn" disabled={!top.length} onClick={() => choose(top)}>Compare the top {Math.min(MAX, top.length) || ""}</button>
          <button className="btn" disabled={!shortlist.length} onClick={() => choose(shortlist.slice(0, MAX).map((t) => t.code))}>
            Compare the shortlist ({shortlist.length})</button>
        </>} />
      {list.isLoading ? <Loading /> : !list.data?.length ? <Empty title="No topics to compare yet" /> : (
        <>
          <div className="row wrap" style={{ marginBottom: 22, gap: 6 }}>
            {list.data.map((t) => (
              <button key={t.code} className={`btn btn-sm ${chosen.includes(t.code) ? "btn-primary" : ""}`} onClick={() => toggle(t.code)} title={t.title}>
                {t.code}{(t.status === "shortlisted" || t.status === "finalist") && " ★"}
              </button>
            ))}
          </div>
          {loaded.length === 0 ? <Empty title="Choose topics above">★ marks your shortlist.</Empty> : (
            <div className="table-wrap" style={{ overflowX: "auto" }}>
              <table className="table">
                <thead><tr><th style={{ width: 190 }} />{loaded.map((t) => <th key={t.code}><Link to={`/topics/${t.code}`}>{t.code}</Link></th>)}</tr></thead>
                <tbody>
                  <tr><td className="muted">Title</td>{loaded.map((t) => <td key={t.code} style={{ fontWeight: 500 }}>{t.title}</td>)}</tr>
                  <tr><td className="muted">Status</td>{loaded.map((t) => (
                    <td key={t.code}>
                      <div className="stack tight">
                        <span>{TOPIC_STATUS[t.status]}</span>
                        <div className="row wrap" style={{ gap: 4 }}>
                          {t.status !== "shortlisted" && t.status !== "finalist" && t.status !== "chosen" && (
                            <button className="btn btn-sm" disabled={setStatus.busy} onClick={() => setStatus.run({ code: t.code, status: "shortlisted" }).catch(() => {})}>Shortlist</button>)}
                          {t.status === "shortlisted" && <>
                            <button className="btn btn-sm" disabled={setStatus.busy} onClick={() => setStatus.run({ code: t.code, status: "finalist" }).catch(() => {})}>Make finalist</button>
                            <button className="btn btn-sm btn-ghost" disabled={setStatus.busy} onClick={() => setStatus.run({ code: t.code, status: "candidate" }).catch(() => {})}>Remove</button>
                          </>}
                          {t.status === "finalist" && (
                            <button className="btn btn-sm btn-ghost" disabled={setStatus.busy} onClick={() => setStatus.run({ code: t.code, status: "shortlisted" }).catch(() => {})}>Back to shortlist</button>)}
                        </div>
                      </div>
                    </td>))}</tr>
                  <tr><td className="muted">Cell</td>{loaded.map((t) => <td key={t.code}>{t.cell ? `${t.cell.code} · ${t.cell.system}` : "—"}</td>)}</tr>
                  <tr><td className="muted">Gate</td>{loaded.map((t) => <td key={t.code}><Badge tone={GATE[t.gate.overall].tone} dot>{GATE[t.gate.overall].label}</Badge></td>)}</tr>
                  <tr><td className="muted">Cost</td>{loaded.map((t) => <td key={t.code}>{pkrRange(t.cost.low_pkr, t.cost.high_pkr)}{t.cost.band ? <div className="tiny muted">{t.cost.band}</div> : null}</td>)}</tr>
                  <tr><td className="muted">Samples</td>{loaded.map((t) => <td key={t.code} className="small">{t.sample_availability ?? "—"}{t.sample_source ? ` · ${t.sample_source}` : ""}</td>)}</tr>
                  {loaded[0].scores.criteria.map((c) => {
                    const vals = loaded.map((t) => t.scores.criteria.find((x) => x.key === c.key)?.value ?? null);
                    const best = Math.max(...vals.map((v) => v ?? -1));
                    return (
                      <tr key={c.key}>
                        <td className="muted">{c.label}<div className="tiny">{c.weight ? `weight ${c.weight}` : ""}</div></td>
                        {loaded.map((t, i) => (
                          <td key={t.code} className="nowrap" style={vals[i] === best && best >= 0 && loaded.length > 1 ? { background: "var(--accent-soft)" } : undefined}>
                            <Dots value={vals[i]} /> <span className="small">{score(vals[i])}</span>
                            {t.confidence.by_criterion[c.key] && <span className="tiny muted"> · {t.confidence.by_criterion[c.key].level}</span>}
                          </td>
                        ))}
                      </tr>
                    );
                  })}
                  <tr><td className="strong">Weighted score</td>{loaded.map((t) => <td key={t.code} className="serif" style={{ fontSize: 22 }}>{score(t.scores.point_score)}</td>)}</tr>
                  <tr><td className="strong">Chance of top 3</td>{loaded.map((t) => {
                    const r = ranked.get(t.code);
                    return <td key={t.code}>{r ? <><span className="serif" style={{ fontSize: 20 }}>{Math.round(r.p_top * 100)}%</span>
                      <div className="tiny muted">likely rank {r.rank_p05 === r.rank_p95 ? r.rank_p05 : `${r.rank_p05}–${r.rank_p95}`}</div></> : <span className="muted small">not ranked</span>}</td>;
                  })}</tr>
                  <tr><td className="muted">Confidence</td>{loaded.map((t) => <td key={t.code}>{Object.keys(t.confidence.by_criterion).length ? <ConfidenceBadge level={t.confidence.label} /> : "—"}</td>)}</tr>
                  <tr><td className="muted">Risk</td>{loaded.map((t) => {
                    const r = ranked.get(t.code);
                    return <td key={t.code}>{r ? `${Math.round(r.risk.value * 100)}%` : "—"}</td>;
                  })}</tr>
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
