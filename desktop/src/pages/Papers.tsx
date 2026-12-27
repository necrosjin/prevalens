import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api, qs } from "../api/client";
import type { Paper, Status } from "../api/types";
import { Badge, ConnectClaude, Empty, ErrorBox, Loading, PageHeader, Tabs } from "../components/ui";
import { Icon } from "../components/Icon";
import { FindingsTable } from "../components/findingsTable";
import { AddPaperModal } from "../components/papers";
import { ExportReferencesButtons, ImportReferencesModal } from "../components/references";
import { EVIDENCE_TYPE } from "../lib/format";
import { ROB } from "../components/extraction";
import { useAction, useData } from "../lib/hooks";
import { useProfile } from "../lib/profile";

type Sort = "added" | "year" | "title";
type Extraction = Record<string, { extracted: boolean; risk_of_bias: "low" | "moderate" | "high" | null; from: string | null }>;

const TYPE_TONE: Record<string, string> = { systematic_review: "tone-accent", review: "tone-info", preprint: "tone-warn", grey: "" };

export function PapersPage() {
  const plain = useProfile()?.plain;
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [tag, setTag] = useState("");
  const [type, setType] = useState("");
  const [sort, setSort] = useState<Sort>("added");
  const [adding, setAdding] = useState(false);
  const [importing, setImporting] = useState(false);
  const [archived, setArchived] = useState(false);
  const [view, setView] = useState<"library" | "staged" | "findings">("library");
  // Search as you type, after a short pause.
  useEffect(() => { const t = setTimeout(() => setQuery(text.trim()), 280); return () => clearTimeout(t); }, [text]);
  const counts = useData<Status>(["status"], "/api/status");
  const { data, isLoading, error } = useData<Paper[]>(["papers", query, tag, archived, view],
    `/api/papers${qs({ text: query, tag, limit: 500, archived: archived ? "1" : "", staged: view === "staged" ? "1" : "" })}`);
  const promote = useAction((code: string) => api.patch(`/api/papers/${code}`, { staged: false }), "Moved to the library");
  const status = useData<Extraction>(["extraction-status"], plain ? null : "/api/extraction-status");

  const all = data ?? [];
  const types = useMemo(() => {
    const m = new Map<string, number>();
    all.forEach((p) => m.set(p.evidence_type, (m.get(p.evidence_type) ?? 0) + 1));
    return [...m.entries()].sort((a, b) => b[1] - a[1]);
  }, [all]);
  const tags = useMemo(() => {
    const m = new Map<string, number>();
    all.forEach((p) => p.tags.forEach((t) => m.set(t, (m.get(t) ?? 0) + 1)));
    return [...m.entries()].sort((a, b) => b[1] - a[1]).slice(0, 12);
  }, [all]);
  const rows = useMemo(() => {
    const r = all.filter((p) => !type || p.evidence_type === type);
    if (sort === "year") r.sort((a, b) => (b.year ?? 0) - (a.year ?? 0) || a.title.localeCompare(b.title));
    else if (sort === "title") r.sort((a, b) => a.title.localeCompare(b.title));
    else r.sort((a, b) => b.code.localeCompare(a.code));
    return r;
  }, [all, type, sort]);
  const filtered = !!(query || tag || type);

  return (
    <div className="page">
      <PageHeader kicker="Research · Papers" title="Library"
        subtitle={`Every paper the research is built on, de-duplicated by DOI${plain ? "" : " and PMID"}. Search covers titles, abstracts, findings, authors and journals.`}
        actions={<>
          <ExportReferencesButtons tag={tag || undefined} />
          <button className="btn" onClick={() => setImporting(true)}>Import</button>
          <button className="btn btn-primary" onClick={() => setAdding(true)}><Icon name="plus" size={15} />Add paper</button>
        </>} />
      <Tabs value={view} onChange={(v) => { setView(v); setType(""); setTag(""); }} tabs={[
        { id: "library", label: "Library", count: counts.data?.counts.papers },
        { id: "staged", label: "Staged, not read yet", count: counts.data?.counts.papers_staged ?? 0 },
        { id: "findings", label: "Findings table" },
      ]} />
      {view === "findings" ? <FindingsTable /> : <>
      {view === "staged" && <div className="callout small" style={{ marginBottom: 14 }}>Records a literature search added in bulk.
        They stay out of the library until someone reads them: open one, then move it to the library.</div>}

      <div className="paper-filters card">
        <div className="row wrap" style={{ gap: 10 }}>
          <div className="search-box">
            <Icon name="search" size={15} />
            <input type="search" value={text} placeholder="Search titles, abstracts, findings, authors…" aria-label="Search the library"
              onChange={(e) => setText(e.target.value)} />
          </div>
          <select value={sort} onChange={(e) => setSort(e.target.value as Sort)} aria-label="Sort" style={{ width: "auto" }}>
            <option value="added">Newest added</option>
            <option value="year">Publication year</option>
            <option value="title">Title A–Z</option>
          </select>
          <label className="check small"><input type="checkbox" checked={archived} onChange={(e) => setArchived(e.target.checked)} />Show archived</label>
          <span className="spacer" />
          {data && <span className="small muted">{rows.length === all.length ? `${all.length} papers` : `${rows.length} of ${all.length}`}</span>}
        </div>
        {types.length > 1 && (
          <div className="chip-group">
            <span className="filter-label">Type</span>
            <button className={`chip ${type === "" ? "on" : ""}`} onClick={() => setType("")}>All</button>
            {types.map(([k, n]) => (
              <button key={k} className={`chip ${type === k ? "on" : ""}`} onClick={() => setType(type === k ? "" : k)}>{EVIDENCE_TYPE[k as Paper["evidence_type"]] ?? k} {n}</button>
            ))}
          </div>
        )}
        {(tags.length > 0 || tag) && (
          <div className="chip-group">
            <span className="filter-label">Tags</span>
            {tag && !tags.some(([t]) => t === tag) && <button className="chip on" onClick={() => setTag("")}>{tag} ×</button>}
            {tags.map(([t, n]) => (
              <button key={t} className={`chip ${tag === t ? "on" : ""}`} onClick={() => setTag(tag === t ? "" : t)}>{t} {tag === t ? "×" : n}</button>
            ))}
          </div>
        )}
      </div>

      {isLoading ? <Loading /> : error ? <ErrorBox error={error} /> : !rows.length ? (
        <Empty title={filtered ? "Nothing matches" : view === "staged" ? "Nothing staged" : "The library is empty"}
          action={!filtered ? <button className="btn" onClick={() => setAdding(true)}>Add the first paper</button>
            : <button className="btn" onClick={() => { setText(""); setTag(""); setType(""); }}>Clear the filters</button>}>
          {filtered ? "Try fewer words or another filter." : <>Papers arrive here when you add or import them, or when Claude finds them. <ConnectClaude /></>}
        </Empty>
      ) : (
        <div className="paper-list card">
          {rows.map((p) => <PaperLine key={p.code} p={p} x={status.data?.[p.code]} staged={view === "staged"}
            onTag={(t) => setTag(t)} onPromote={() => promote.run(p.code).catch(() => {})} busy={promote.busy} />)}
        </div>
      )}
      </>}
      {adding && <AddPaperModal onClose={() => setAdding(false)} />}
      {importing && <ImportReferencesModal onClose={() => setImporting(false)} />}
    </div>
  );
}

function PaperLine({ p, x, staged, onTag, onPromote, busy }: {
  p: Paper; x?: Extraction[string]; staged: boolean; onTag: (t: string) => void; onPromote: () => void; busy: boolean;
}) {
  const byline = [p.authors, p.journal].filter(Boolean).join(" · ");
  const facts = [p.country, p.study_design, p.host_species].filter(Boolean);
  return (
    <Link to={`/papers/${p.code}`} className="paper-line">
      <div className="paper-year">{p.year ?? "—"}</div>
      <div className="paper-main">
        <div className="paper-title">{p.title}</div>
        {byline && <div className="small muted clamp-1">{byline}</div>}
        <div className="paper-meta">
          <span className="mono tiny muted">{p.code}</span>
          <Badge tone={TYPE_TONE[p.evidence_type] ?? ""}>{EVIDENCE_TYPE[p.evidence_type]}</Badge>
          {facts.length > 0 && <span className="tiny ink-2">{facts.join(" · ")}</span>}
          {x?.extracted && <Badge tone="tone-ok" title={x.from === "abstract" ? "Extracted from the abstract only" : "Study details recorded"}>
            {x.from === "abstract" ? "Extracted (abstract)" : "Extracted"}</Badge>}
          {x?.risk_of_bias && <Badge tone={ROB[x.risk_of_bias].tone} title={ROB[x.risk_of_bias].label}>{x.risk_of_bias} risk of bias</Badge>}
          {p.pdf_path && <Badge title="A PDF is attached">PDF</Badge>}
          {p.tags.slice(0, 4).map((t) => (
            <button key={t} className="tag-btn" onClick={(e) => { e.preventDefault(); e.stopPropagation(); onTag(t); }} title={`Show papers tagged ${t}`}>#{t}</button>
          ))}
          {p.tags.length > 4 && <span className="tiny muted">+{p.tags.length - 4}</span>}
        </div>
      </div>
      <div className="paper-side">
        {p.source_tool && <span className="tiny muted" title="Found with">{p.source_tool}</span>}
        {staged && <button className="btn btn-sm" disabled={busy} onClick={(e) => { e.preventDefault(); e.stopPropagation(); onPromote(); }}>Move to library</button>}
      </div>
    </Link>
  );
}
