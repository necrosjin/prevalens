import { useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Empty, ErrorBox, Field, Loading, PageHeader } from "../components/ui";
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
  return (
    <div className="page">
      <PageHeader kicker="Research" title="Evidence map"
        subtitle="Extracted studies counted in a grid. Empty cells are candidate gaps: no study in your library covers that combination." />
      <div className="card" style={{ marginBottom: 18 }}>
        <div className="form-grid">
          <Field label="Rows"><select value={rows} onChange={(e) => setRows(e.target.value)}>{Object.entries(dims).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></Field>
          <Field label="Columns"><select value={cols} onChange={(e) => setCols(e.target.value)}>{Object.entries(dims).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></Field>
          <Field label="Only a topic" hint="Papers linked to it, e.g. T-001"><input type="text" value={topic} onChange={(e) => setTopic(e.target.value.toUpperCase())} /></Field>
          <Field label="Only a disease-map cell" hint="e.g. GI-I"><input type="text" value={cell} onChange={(e) => setCell(e.target.value.toUpperCase())} /></Field>
          <Field label="Pathogen, host, sample or test contains" full><input type="text" value={text} onChange={(e) => setText(e.target.value)} placeholder="brucella" /></Field>
        </div>
      </div>
      {rows === cols ? <div className="callout warn small">Choose different rows and columns.</div>
        : isLoading ? <Loading /> : error || !data ? <ErrorBox error={error} /> : (
          <>
            <div className={`callout ${data.coverage.not_extracted.length ? "warn" : ""} small`} style={{ marginBottom: 14 }}>
              {data.caveat} {data.coverage.appraised} of {data.coverage.extracted} extracted papers are appraised
              {data.coverage.abstract_only ? `; ${data.coverage.abstract_only} were extracted from the abstract only` : ""}.
              {data.coverage.not_extracted.length > 0 && <div style={{ marginTop: 6 }}>Not extracted yet: {data.coverage.not_extracted.slice(0, 8).map((c, i) => <span key={c}>{i ? ", " : ""}<Link className="mono" to={`/papers/${c}`}>{c}</Link></span>)}{data.coverage.not_extracted.length > 8 ? <> and {data.coverage.not_extracted.length - 8} more (<Link to="/papers">open the library</Link>)</> : ""}.</div>}
            </div>
            {!data.grid.length ? <Empty title="No extracted papers in scope">Extract papers from their pages (Study details) or ask the research chat to run extract_paper.</Empty> : (
              <div className="table-wrap">
                <table className="table evidence-map">
                  <thead><tr><th>{data.row_label} \ {data.col_label}</th>{data.columns.map((c) => <th key={c.label} className="num" title={`${c.total} papers`}>{c.label}</th>)}<th className="num">Papers</th></tr></thead>
                  <tbody>
                    {data.grid.map((g) => (
                      <tr key={g.label}>
                        <td className="strong">{g.label}</td>
                        {g.cells.map((c, i) => (
                          <td key={i} className="num" style={{ cursor: c ? "pointer" : "default", background: c ? `color-mix(in srgb, var(--accent) ${Math.round(12 + 50 * c.count / max)}%, transparent)` : undefined }}
                            title={c ? `${c.count} studies` : "No study: a candidate gap"} onClick={() => c && setPicked({ row: g.label, col: data.columns[i].label, c })}>
                            {c ? <><span className="strong">{c.count}</span>{c.rob.high > 0 && <span className="tiny" title="At high risk of bias"> ·{c.rob.high}⚠</span>}</> : <span className="muted">·</span>}
                          </td>
                        ))}
                        <td className="num">{g.total}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <div className="small muted" style={{ marginTop: 10 }}>{data.empty_cells} empty cells. Shade shows the number of studies; ⚠ counts studies at high risk of bias. Click a cell to see its papers.</div>
            {picked && (
              <div className="card" style={{ marginTop: 14 }}>
                <div className="row"><span className="strong">{picked.row} × {picked.col}</span><span className="spacer" /><button className="btn btn-ghost btn-sm" onClick={() => setPicked(null)}>Close</button></div>
                <div className="row wrap" style={{ gap: 6, marginTop: 8 }}>{picked.c.papers.map((p) => <Link key={p} className="mono" to={`/papers/${p}`}>{p}</Link>)}</div>
                <div className="row wrap small" style={{ gap: 6, marginTop: 8 }}>
                  {picked.c.rob.low > 0 && <Badge tone="tone-ok">{picked.c.rob.low} low risk</Badge>}
                  {picked.c.rob.moderate > 0 && <Badge tone="tone-warn">{picked.c.rob.moderate} moderate</Badge>}
                  {picked.c.rob.high > 0 && <Badge tone="tone-bad">{picked.c.rob.high} high risk</Badge>}
                  {picked.c.rob.unappraised > 0 && <Badge>{picked.c.rob.unappraised} not appraised</Badge>}
                  {picked.c.latest_year && <span className="muted">latest {picked.c.latest_year}</span>}
                  {picked.c.estimate_range && <span className="muted">estimates {picked.c.estimate_range[0]}% to {picked.c.estimate_range[1]}%</span>}
                </div>
              </div>
            )}
            {data.gaps && <GapTypeSummary gaps={data.gaps} />}
          </>
        )}
    </div>
  );
}
