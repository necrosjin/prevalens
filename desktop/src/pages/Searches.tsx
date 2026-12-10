import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import type { SearchRow } from "../api/types";
import { Badge, Empty, ErrorBox, Loading, PageHeader } from "../components/ui";
import { Icon } from "../components/Icon";
import { LogSearchModal } from "../components/papers";
import { date } from "../lib/format";
import { useData } from "../lib/hooks";

export function SearchesPage() {
  const { data, isLoading, error } = useData<SearchRow[]>(["searches"], "/api/searches");
  const [adding, setAdding] = useState(false);
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [tool, setTool] = useState("");
  const [disc, setDisc] = useState(false);
  useEffect(() => { const t = setTimeout(() => setQuery(text.trim().toLowerCase()), 200); return () => clearTimeout(t); }, [text]);
  const total = data?.reduce((n, s) => n + (s.hits ?? 0), 0) ?? 0;
  const toolOf = (s: SearchRow) => s.tool.replace(/\s*\(.*\)$/, "");
  const tools = useMemo(() => {
    const m = new Map<string, number>();
    (data ?? []).forEach((s) => m.set(toolOf(s), (m.get(toolOf(s)) ?? 0) + 1));
    return [...m.entries()].sort((a, b) => b[1] - a[1]);
  }, [data]);
  const rows = [...(data ?? [])].reverse().filter((s) => (!tool || toolOf(s) === tool) && (!disc || s.is_disconfirmation)
    && (!query || [s.code, s.tool, s.query, s.purpose, s.notes, s.topic, s.cell].join(" ").toLowerCase().includes(query)));
  return (
    <div className="page">
      <PageHeader kicker="Research · Search log" title="Every search, on the record"
        subtitle={data?.length ? `${data.length} searches logged, ${total.toLocaleString("en-US")} hits screened.` : "Tool, query, filters, hits and what each search was for."}
        actions={<button className="btn btn-primary" onClick={() => setAdding(true)}><Icon name="plus" size={15} />Log search</button>} />
      {isLoading ? <Loading /> : error ? <ErrorBox error={error} /> : !data?.length ? (
        <Empty title="No searches logged yet" action={<button className="btn" onClick={() => setAdding(true)}>Log the first search</button>}>
          The research chat logs its searches here automatically once it is connected (stage 2).
        </Empty>
      ) : (
        <>
          <div className="paper-filters card">
            <div className="row wrap" style={{ gap: 10 }}>
              <div className="search-box">
                <Icon name="search" size={15} />
                <input type="search" value={text} placeholder="Search queries, purposes, notes, topics…" aria-label="Search the log" onChange={(e) => setText(e.target.value)} />
              </div>
              <label className="check small"><input type="checkbox" checked={disc} onChange={(e) => setDisc(e.target.checked)} />Disconfirmation searches only</label>
              <span className="spacer" />
              <span className="small muted">{rows.length === data.length ? `${data.length} searches` : `${rows.length} of ${data.length}`}</span>
            </div>
            <div className="chip-group">
              <span className="filter-label">Tool</span>
              <button className={`chip ${tool === "" ? "on" : ""}`} onClick={() => setTool("")}>Any</button>
              {tools.map(([t, n]) => <button key={t} className={`chip ${tool === t ? "on" : ""}`} onClick={() => setTool(tool === t ? "" : t)}>{t} {n}</button>)}
            </div>
          </div>
          {rows.length ? <SearchList rows={rows} /> : <Empty title="Nothing matches">Try another filter.</Empty>}
        </>
      )}
      {adding && <LogSearchModal onClose={() => setAdding(false)} />}
    </div>
  );
}

const n = (v: number | null | undefined) => (v == null ? "—" : v.toLocaleString("en-US"));

/** The full log: one readable item per search, newest first. */
function SearchList({ rows }: { rows: SearchRow[] }) {
  return (
    <div className="card search-list full">
      {rows.map((s) => (
        <div key={s.code} className="search-item">
          <div className="row wrap between" style={{ gap: 8 }}>
            <span className="row wrap" style={{ gap: 8 }}>
              <span className="strong">{s.tool}</span>
              {s.is_disconfirmation ? <Badge tone="tone-warn">Disconfirmation</Badge> : null}
              {s.topic && <Link to={`/topics/${s.topic}`} className="mono small">{s.topic}</Link>}
              {s.cell && <Link to={`/map/${s.cell}`} className="mono small">{s.cell}</Link>}
            </span>
            <span className="small muted nowrap"><span className="mono">{s.code}</span> · {date(s.searched_on)}</span>
          </div>
          <div className="mono query search-query">{s.query}</div>
          {s.filters && <div className="tiny muted">{s.filters}</div>}
          <div className="row wrap small" style={{ gap: 14 }}>
            <span><strong>{n(s.hits)}</strong> <span className="muted">hits</span></span>
            <span><strong>{n(s.relevant)}</strong> <span className="muted">relevant</span></span>
            {s.papers_linked > 0 && <span><strong>{s.papers_linked}</strong> <span className="muted">papers linked</span></span>}
            {s.purpose && <span className="ink-2">For: {s.purpose}</span>}
          </div>
          {s.notes && <div className="small ink-2">{s.notes}</div>}
        </div>
      ))}
    </div>
  );
}

export function SearchTable({ rows, compact = false }: { rows: SearchRow[]; compact?: boolean }) {
  if (compact) {
    // In a narrow side column a table cannot breathe: one stacked item per search instead.
    return (
      <div className="card search-list">
        {rows.map((s) => (
          <div key={s.code} className="search-item">
            <div className="row between small">
              <span><span className="mono">{s.code}</span> · {s.tool}</span>
              <span className="muted nowrap">{date(s.searched_on)}</span>
            </div>
            <div className="mono query">{s.query}</div>
            <div className="row wrap small" style={{ gap: 8 }}>
              <span className="muted">{n(s.hits)} hits · {n(s.relevant)} relevant</span>
              {s.is_disconfirmation ? <Badge tone="tone-warn">Disconfirmation</Badge> : null}
              {s.topic && <Link to={`/topics/${s.topic}`} className="mono">{s.topic}</Link>}
              {s.papers_linked > 0 && <span className="muted">{s.papers_linked} papers</span>}
            </div>
          </div>
        ))}
      </div>
    );
  }
  return (
    <div className="table-wrap">
      <table className="table">
        <thead><tr>
          <th>Code</th><th>Date</th><th>Tool</th><th>Query</th>{!compact && <th>For</th>}
          <th className="num">Hits</th><th className="num">Relevant</th>
        </tr></thead>
        <tbody>
          {rows.map((s) => (
            <tr key={s.code}>
              <td className="mono nowrap">{s.code}</td>
              <td className="nowrap">{date(s.searched_on)}</td>
              <td className="nowrap">{s.tool}</td>
              <td>
                <div className="mono query">{s.query}</div>
                {s.filters && <div className="small muted">{s.filters}</div>}
                <div className="row wrap" style={{ gap: 4, marginTop: 4 }}>
                  {s.is_disconfirmation ? <Badge tone="tone-warn">Disconfirmation</Badge> : null}
                  {s.topic && <Link to={`/topics/${s.topic}`} className="small mono">{s.topic}</Link>}
                  {s.cell && <Link to={`/map/${s.cell}`} className="small mono">{s.cell}</Link>}
                  {s.papers_linked > 0 && <span className="small muted">{s.papers_linked} papers</span>}
                </div>
              </td>
              {!compact && <td className="small">{s.purpose ?? "—"}</td>}
              <td className="num">{n(s.hits)}</td>
              <td className="num">{n(s.relevant)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
