import { useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Empty, ErrorBox, Loading, Meter, PageHeader } from "../components/ui";
import { Icon } from "../components/Icon";
import { useVocabulary } from "../components/research";
import { useData } from "../lib/hooks";
import { GapTypeSummary } from "../components/gapTypes";
import type { GapSummary } from "../api/types";

interface MapCell { count: number; papers: string[]; rob: { low: number; moderate: number; high: number; unappraised: number }; latest_year: number | null; estimate_range: [number, number] | null }
interface MapResponse {
  row_label: string; col_label: string; columns: { label: string; total: number }[];
  grid: { label: string; total: number; cells: (MapCell | null)[] }[];
  empty_cells: number; papers: number; caveat: string;
  coverage: { in_scope: number; extracted: number; appraised: number; not_extracted: string[]; abstract_only: number };
  gaps?: GapSummary;
}

export function EvidenceMapPage() {
  const vocab = useVocabulary();
  const [rows, setRows] = useState("pathogen");
  const [cols, setCols] = useState("province");
  const [topic, setTopic] = useState("");
  const [cell, setCell] = useState("");
  const [text, setText] = useState("");
  const [picked, setPicked] = useState<{ row: string; col: string; c: MapCell } | null>(null);
  const topicOk = /^T-\d{3,}$/.test(topic);        // filters apply once the code is complete
  const cellOk = /^[A-Z]+-[A-Z]+$/.test(cell);
  const q = new URLSearchParams({ rows, cols, ...(topicOk ? { topic } : {}), ...(cellOk ? { cell } : {}), ...(text.trim() ? { text: text.trim() } : {}) });
  const { data, isLoading, error } = useData<MapResponse>(["evidence-map", q.toString()], rows === cols ? null : `/api/evidence-map?${q}`);
  const dims = vocab.data?.map_dimensions ?? {};
  const max = Math.max(1, ...(data?.grid.flatMap((g) => g.cells.map((c) => c?.count ?? 0)) ?? [1]));
  const swap = () => { setRows(cols); setCols(rows); setPicked(null); };
  const cov = data?.coverage;
  return (
    <div className="page">
      <PageHeader kicker="Research" title="Evidence map"
        subtitle="Extracted studies counted in a grid. Empty cells are candidate gaps: no study in your library covers that combination." />

      <div className="paper-filters card">
        <div className="row wrap" style={{ gap: 10, alignItems: "center" }}>
          <span className="filter-label">Rows</span>
          <select value={rows} onChange={(e) => { setRows(e.target.value); setPicked(null); }} aria-label="Rows" style={{ width: "auto" }}>
            {Object.entries(dims).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
          <button className="btn btn-sm btn-ghost" onClick={swap} title="Swap rows and columns" aria-label="Swap rows and columns">⇄</button>
          <span className="filter-label">Columns</span>
          <select value={cols} onChange={(e) => { setCols(e.target.value); setPicked(null); }} aria-label="Columns" style={{ width: "auto" }}>
            {Object.entries(dims).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
        </div>
        <div className="row wrap" style={{ gap: 10 }}>
          <div className="search-box">
            <Icon name="search" size={15} />
            <input type="search" value={text} placeholder="Organism, host, sample or test contains…" aria-label="Filter by organism, host, sample or test" onChange={(e) => setText(e.target.value)} />
          </div>
          <input type="text" value={topic} onChange={(e) => setTopic(e.target.value.toUpperCase())} placeholder="Only a topic, e.g. T-001" aria-label="Only papers linked to a topic" style={{ width: 190 }} />
          <input type="text" value={cell} onChange={(e) => setCell(e.target.value.toUpperCase())} placeholder="Only a map cell, e.g. GI-I" aria-label="Only papers linked to a map cell" style={{ width: 190 }} />
        </div>
      </div>

      {rows === cols ? <div className="callout warn small">Choose different rows and columns.</div>
        : isLoading ? <Loading /> : error || !data ? <ErrorBox error={error} /> : (
          <>
            {cov && (
              <div className="ev-coverage card">
                <div>
                  <span className="stat-value">{cov.extracted}<span className="muted" style={{ fontSize: 18 }}> / {cov.in_scope}</span></span>
                  <span className="small muted">papers extracted</span>
                </div>
                <div style={{ flex: 1, minWidth: 220 }}>
                  <Meter value={cov.in_scope ? (cov.extracted / cov.in_scope) * 100 : 0} />
                  <div className="row wrap small" style={{ gap: 14, marginTop: 8 }}>
                    <span><strong>{cov.appraised}</strong> <span className="muted">appraised</span></span>
                    {cov.abstract_only > 0 && <span><strong>{cov.abstract_only}</strong> <span className="muted">from the abstract only</span></span>}
                    <span><strong>{data.empty_cells}</strong> <span className="muted">empty cells</span></span>
                  </div>
                  {cov.not_extracted.length > 0 && <div className="tiny muted" style={{ marginTop: 6 }}>Not extracted yet:{" "}
                    {cov.not_extracted.slice(0, 8).map((c, i) => <span key={c}>{i ? ", " : ""}<Link className="mono" to={`/papers/${c}`}>{c}</Link></span>)}
                    {cov.not_extracted.length > 8 ? <> and {cov.not_extracted.length - 8} more</> : ""}.</div>}
                </div>
                <div className="small muted ev-caveat">{data.caveat}</div>
              </div>
            )}
            {!data.grid.length ? <Empty title="No extracted papers in scope">Extract papers from their pages (Study details) or ask the research chat to run extract_paper.</Empty> : (
              <div className="ev-layout">
                <div className="card ev-grid-card">
                  <div className="ev-scroll">
                    <table className="ev-grid">
                      <thead><tr>
                        <th className="ev-corner"><span>{data.row_label}</span><span className="muted">↓ · {data.col_label} →</span></th>
                        {data.columns.map((c) => <th key={c.label} title={`${c.total} papers`}><span>{c.label}</span></th>)}
                        <th className="ev-total">All</th>
                      </tr></thead>
                      <tbody>
                        {data.grid.map((g) => (
                          <tr key={g.label}>
                            <th scope="row">{g.label}</th>
                            {g.cells.map((c, i) => {
                              const on = picked && picked.row === g.label && picked.col === data.columns[i].label;
                              return (
                                <td key={i}>
                                  {c ? (
                                    <button className={`ev-cell ${on ? "on" : ""}`} style={{ ["--heat" as string]: `${Math.round(18 + 62 * c.count / max)}%` }}
                                      title={`${g.label} × ${data.columns[i].label}: ${c.count} ${c.count === 1 ? "study" : "studies"}`}
                                      onClick={() => setPicked(on ? null : { row: g.label, col: data.columns[i].label, c })}>
                                      {c.count}{c.rob.high > 0 && <span className="ev-warn" title="At high risk of bias">⚠{c.rob.high}</span>}
                                    </button>
                                  ) : <span className="ev-gap" title="No study in your library: a candidate gap" />}
                                </td>
                              );
                            })}
                            <td className="ev-total">{g.total}</td>
                          </tr>
                        ))}
                        <tr className="ev-foot"><th scope="row" className="muted">All</th>
                          {data.columns.map((c) => <td key={c.label} className="ev-total">{c.total}</td>)}<td className="ev-total">{data.papers}</td></tr>
                      </tbody>
                    </table>
                  </div>
                  <div className="ev-legend small muted">
                    <span className="ev-ramp" /> fewer → more studies
                    <span className="ev-gap" style={{ display: "inline-block" }} /> no study: a candidate gap
                    <span>⚠ studies at high risk of bias</span>
                  </div>
                </div>
                <aside className="ev-detail">
                  {picked ? (
                    <div className="card stack">
                      <div className="row between"><span className="kicker">Cell</span><button className="icon-x" onClick={() => setPicked(null)} aria-label="Close">×</button></div>
                      <h3 className="card-title">{picked.row} × {picked.col}</h3>
                      <div className="stat-value">{picked.c.count}<span className="small muted"> {picked.c.count === 1 ? "study" : "studies"}</span></div>
                      <div className="row wrap small" style={{ gap: 6 }}>
                        {picked.c.rob.low > 0 && <Badge tone="tone-ok">{picked.c.rob.low} low risk</Badge>}
                        {picked.c.rob.moderate > 0 && <Badge tone="tone-warn">{picked.c.rob.moderate} moderate</Badge>}
                        {picked.c.rob.high > 0 && <Badge tone="tone-bad">{picked.c.rob.high} high risk</Badge>}
                        {picked.c.rob.unappraised > 0 && <Badge>{picked.c.rob.unappraised} not appraised</Badge>}
                      </div>
                      {(picked.c.latest_year || picked.c.estimate_range) && <div className="small ink-2">
                        {picked.c.latest_year && <>Latest study {picked.c.latest_year}. </>}
                        {picked.c.estimate_range && <>Estimates {picked.c.estimate_range[0]}% to {picked.c.estimate_range[1]}%.</>}</div>}
                      <div className="stack tight">
                        <span className="kicker">Papers</span>
                        {picked.c.papers.map((code) => <Link key={code} className="mono small" to={`/papers/${code}`}>{code}</Link>)}
                      </div>
                    </div>
                  ) : (
                    <div className="card lens-empty">
                      <Icon name="evidence" size={26} />
                      <div className="card-title">Click a cell</div>
                      <div className="small muted">See its papers, their risk of bias and the range of estimates. Empty cells are gaps worth a look.</div>
                    </div>
                  )}
                </aside>
              </div>
            )}
            {data.gaps && <GapTypeSummary gaps={data.gaps} />}
          </>
        )}
    </div>
  );
}
