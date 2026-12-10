import { useState } from "react";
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
  const total = data?.reduce((n, s) => n + (s.hits ?? 0), 0) ?? 0;
  return (
    <div className="page">
      <PageHeader kicker="Research · Search log" title="Every search, on the record"
        subtitle={data?.length ? `${data.length} searches logged, ${total.toLocaleString("en-US")} hits screened.` : "Tool, query, filters, hits and what each search was for."}
        actions={<button className="btn btn-primary" onClick={() => setAdding(true)}><Icon name="plus" size={15} />Log search</button>} />
      {isLoading ? <Loading /> : error ? <ErrorBox error={error} /> : !data?.length ? (
        <Empty title="No searches logged yet" action={<button className="btn" onClick={() => setAdding(true)}>Log the first search</button>}>
          The research chat logs its searches here automatically once it is connected (stage 2).
        </Empty>
      ) : <SearchTable rows={data} />}
      {adding && <LogSearchModal onClose={() => setAdding(false)} />}
    </div>
  );
}

export function SearchTable({ rows, compact = false }: { rows: SearchRow[]; compact?: boolean }) {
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
                <div className="mono" style={{ fontSize: 12.5 }}>{s.query}</div>
                {s.filters && <div className="small muted">{s.filters}</div>}
                <div className="row wrap" style={{ gap: 4, marginTop: 4 }}>
                  {s.is_disconfirmation ? <Badge tone="tone-warn">Disconfirmation</Badge> : null}
                  {s.topic && <Link to={`/topics/${s.topic}`} className="small mono">{s.topic}</Link>}
                  {s.cell && <Link to={`/map/${s.cell}`} className="small mono">{s.cell}</Link>}
                  {s.papers_linked > 0 && <span className="small muted">{s.papers_linked} papers</span>}
                </div>
              </td>
              {!compact && <td className="small">{s.purpose ?? "—"}</td>}
              <td className="num">{s.hits ?? "—"}</td>
              <td className="num">{s.relevant ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
