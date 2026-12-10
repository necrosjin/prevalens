import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, qs } from "../api/client";
import type { Paper, Status } from "../api/types";
import { Badge, Empty, ErrorBox, Loading, PageHeader, Tabs } from "../components/ui";
import { Icon } from "../components/Icon";
import { AddPaperModal } from "../components/papers";
import { ExportReferencesButtons, ImportReferencesModal } from "../components/references";
import { EVIDENCE_TYPE } from "../lib/format";
import { ROB } from "../components/extraction";
import { useAction, useData } from "../lib/hooks";

export function PapersPage() {
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [tag, setTag] = useState("");
  const [adding, setAdding] = useState(false);
  const [importing, setImporting] = useState(false);
  const [archived, setArchived] = useState(false);
  const [view, setView] = useState<"library" | "staged">("library");
  const counts = useData<Status>(["status"], "/api/status");
  const { data, isLoading, error } = useData<Paper[]>(["papers", query, tag, archived, view],
    `/api/papers${qs({ text: query, tag, limit: 200, archived: archived ? "1" : "", staged: view === "staged" ? "1" : "" })}`);
  const promote = useAction((code: string) => api.patch(`/api/papers/${code}`, { staged: false }), "Moved to the library");
  const status = useData<Record<string, { extracted: boolean; risk_of_bias: "low" | "moderate" | "high" | null; from: string | null }>>(["extraction-status"], "/api/extraction-status");
  const nav = useNavigate();
  return (
    <div className="page">
      <PageHeader kicker="Research · Papers" title="Library"
        subtitle="Every paper the research is built on, de-duplicated by DOI and PMID. Search covers titles, abstracts, findings, authors and journals."
        actions={<>
          <ExportReferencesButtons tag={tag || undefined} />
          <button className="btn" onClick={() => setImporting(true)}>Import</button>
          <button className="btn btn-primary" onClick={() => setAdding(true)}><Icon name="plus" size={15} />Add paper</button>
        </>} />
      <Tabs value={view} onChange={setView} tabs={[
        { id: "library", label: "Library", count: counts.data?.counts.papers },
        { id: "staged", label: "Staged, not read yet", count: counts.data?.counts.papers_staged ?? 0 },
      ]} />
      {view === "staged" && <div className="callout small" style={{ marginBottom: 12 }}>Records a literature search added in bulk.
        They stay out of the library until someone reads them: open one, then move it to the library.</div>}
      <form className="toolbar" onSubmit={(e) => { e.preventDefault(); setQuery(text); }}>
        <input type="search" className="search-input" value={text} placeholder="Search the library…"
          onChange={(e) => { setText(e.target.value); if (!e.target.value) setQuery(""); }} />
        <button className="btn" type="submit"><Icon name="search" size={15} />Search</button>
        <input type="text" value={tag} onChange={(e) => setTag(e.target.value)} placeholder="Tag, e.g. supervisor" style={{ width: 200 }} />
        <label className="check small"><input type="checkbox" checked={archived} onChange={(e) => setArchived(e.target.checked)} />Show archived</label>
        <span className="spacer" />
        {data && <span className="muted small">{data.length} shown</span>}
      </form>
      {isLoading ? <Loading /> : error ? <ErrorBox error={error} /> : !data?.length ? (
        <Empty title={query || tag ? "Nothing matches" : view === "staged" ? "Nothing staged" : "The library is empty"}
          action={!query && !tag ? <button className="btn" onClick={() => setAdding(true)}>Add the first paper</button> : undefined}>
          {query || tag ? "Try fewer words." : "Papers arrive here from the research chat (stage 2) or when you add them."}
        </Empty>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Code</th><th>Paper</th><th>Year</th><th>Country</th><th>Design</th><th>Type</th><th>Extracted</th><th>Found with</th></tr></thead>
            <tbody>
              {data.map((p) => (
                <tr key={p.code} className="clickable" onClick={() => nav(`/papers/${p.code}`)}>
                  <td className="mono nowrap">{p.code}</td>
                  <td>
                    <div className="strong" style={{ fontWeight: 500 }}>{p.title}</div>
                    <div className="small muted clamp-2">{[p.authors, p.journal].filter(Boolean).join(" · ")}</div>
                    {p.tags.length > 0 && <div className="row wrap" style={{ marginTop: 4, gap: 4 }}>{p.tags.map((t) => <Badge key={t}>{t}</Badge>)}</div>}
                  </td>
                  <td className="nowrap">{p.year ?? "—"}</td>
                  <td>{p.country ?? "—"}</td>
                  <td>{p.study_design ?? "—"}</td>
                  <td className="nowrap"><Badge tone={p.evidence_type === "systematic_review" ? "tone-accent" : p.evidence_type === "preprint" ? "tone-warn" : ""}>{EVIDENCE_TYPE[p.evidence_type]}</Badge></td>
                  <td className="nowrap">{(() => {
                    const x = status.data?.[p.code];
                    if (!x) return <span className="muted small">—</span>;
                    return <>{x.extracted ? <Badge title={x.from === "abstract" ? "From the abstract only" : undefined}>{x.from === "abstract" ? "Abstract" : "Yes"}</Badge> : null}
                      {x.risk_of_bias && <> <Badge tone={ROB[x.risk_of_bias].tone} title={ROB[x.risk_of_bias].label}>{x.risk_of_bias} RoB</Badge></>}</>;
                  })()}</td>
                  <td className="small">{p.source_tool ?? "—"}
                    {view === "staged" && <div><button className="btn btn-sm" style={{ marginTop: 4 }} disabled={promote.busy}
                      onClick={(e) => { e.stopPropagation(); promote.run(p.code).catch(() => {}); }}>Move to library</button></div>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {adding && <AddPaperModal onClose={() => setAdding(false)} />}
      {importing && <ImportReferencesModal onClose={() => setImporting(false)} />}
    </div>
  );
}
