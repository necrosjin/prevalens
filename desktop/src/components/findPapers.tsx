import { useState } from "react";
import { api, openExternal } from "../api/client";
import type { FoundPaper, FoundPapers } from "../api/types";
import { Badge, Empty, ErrorBox, Loading, Modal } from "./ui";
import { Icon } from "./Icon";
import { EVIDENCE_TYPE } from "../lib/format";
import { useAction } from "../lib/hooks";
import { useProfile } from "../lib/profile";

const SOURCES: [string, string][] = [["openalex", "OpenAlex"], ["europepmc", "Europe PMC"], ["pubmed", "PubMed"], ["crossref", "Crossref"]];
const PLAIN_SOURCES = ["openalex", "crossref"];      // the same rule as PLAIN_SOURCES in services/literature.py
const CHOSEN_KEY = "prevalens.find-papers.sources";

function savedSources(): string[] | null {
  try { return JSON.parse(localStorage.getItem(CHOSEN_KEY) ?? "null"); } catch { return null; }
}

/** One click: search the chosen sources for this topic, tick papers, add them. The last result stays while the
 *  topic page is open, so opening the window again does not search (or log a search) again. */
export function FindPapers({ code, linked }: { code: string; linked: string[] }) {
  const plain = useProfile()?.plain;
  const offered = SOURCES.filter(([k]) => !plain || PLAIN_SOURCES.includes(k));
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [sources, setSources] = useState<string[]>(() => savedSources() ?? SOURCES.map(([k]) => k));
  const [found, setFound] = useState<FoundPapers | null>(null);
  const [ticked, setTicked] = useState<Set<FoundPaper>>(new Set());
  const [problems, setProblems] = useState<string[]>([]);
  const chosen = offered.map(([k]) => k).filter((k) => sources.includes(k));

  const search = useAction((b: object) => api.post<FoundPapers>(`/api/topics/${code}/find-papers`, b));
  const add = useAction((records: FoundPaper[]) => api.post<{ linked: string[]; problems: { title?: string; message?: string }[] }>(`/api/topics/${code}/found-papers`, { records }),
    (r) => (r.linked.length ? `Added ${r.linked.length} ${r.linked.length === 1 ? "paper" : "papers"} to ${code}` : null));

  // Google Scholar lets no program search it: the search opens in the browser, and only the search itself is logged.
  const scholar = useAction((q: string) => api.post("/api/searches", { tool: "Google Scholar", query: q, topic: code,
    purpose: "Opened in Google Scholar from the app. The results were read in the browser." }),
    "Written in your search log. Add a paper you find there with Add paper and its DOI.");
  const openScholar = () => {
    openExternal(`https://scholar.google.com/scholar?q=${encodeURIComponent(query.trim())}`);
    scholar.run(query.trim()).catch(() => {});
  };
  const run = () => search.run({ query: query.trim() || null, sources: chosen })
    .then((r) => { setFound(r); setQuery(r.query); setTicked(new Set()); setProblems([]); }, () => {});
  const start = () => { setOpen(true); if (!found && chosen.length) void run(); };
  const pick = (k: string) => {
    const next = sources.includes(k) ? sources.filter((x) => x !== k) : [...sources, k];
    setSources(next);
    try { localStorage.setItem(CHOSEN_KEY, JSON.stringify(next)); } catch { /* private mode */ }
  };
  const tick = (r: FoundPaper) => setTicked((t) => { const n = new Set(t); if (!n.delete(r)) n.add(r); return n; });
  const addTicked = () => add.run([...ticked]).then((r) => {
    setTicked(new Set());
    setProblems(r.problems.map((p) => `${p.title ?? "A paper"}: ${p.message ?? "not added"}`));
    if (!r.problems.length) setOpen(false);
  }, () => {});

  return (
    <>
      <button className="btn btn-sm btn-primary" onClick={start}><Icon name="search" size={14} />Find papers</button>
      {open && (
        <Modal wide title="Find papers" subtitle="Tick the papers that fit. They go to your library and to this topic." onClose={() => setOpen(false)}
          actions={<>
            <button className="btn btn-ghost" onClick={() => setOpen(false)}>Close</button>
            <button className="btn btn-primary" disabled={!ticked.size || add.busy} onClick={addTicked}>Add {ticked.size || ""} to this topic</button>
          </>}>
          <form className="stack" onSubmit={(e) => { e.preventDefault(); void run(); }}>
            <div className="row">
              <input type="search" aria-label="Search words" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Made from the topic's title" />
              <button className="btn" disabled={!chosen.length || search.busy}>Search</button>
              <button type="button" className="btn btn-ghost" disabled={!query.trim() || scholar.busy}
                title="Opens Google Scholar in your browser and writes the search in your search log" onClick={openScholar}>Google Scholar</button>
            </div>
            <div className="row wrap" role="group" aria-label="Sources" style={{ gap: 16 }}>
              {offered.map(([k, label]) => (
                <label key={k} className="check"><input type="checkbox" checked={sources.includes(k)} onChange={() => pick(k)} />{label}</label>
              ))}
              <span className="tiny muted">OR finds more papers. AND finds fewer.</span>
            </div>
          </form>
          <hr className="rule" />
          {problems.length > 0 && <div className="callout warn small" style={{ marginBottom: 12 }}>{problems.map((p) => <div key={p}>{p}</div>)}</div>}
          {search.busy ? <Loading what="Searching" /> : search.error ? <ErrorBox error={search.error} /> : found && <>
            {found.missing.length > 0 && <div className="callout warn small" style={{ marginBottom: 12 }}>Some sources did not answer. {found.missing.join("; ")}</div>}
            {!found.records.length ? <Empty title="No papers found">Use fewer words, or join them with OR.</Empty> : (
              <ul className="found">
                {found.records.map((r) => (
                  <li key={r.doi ?? r.pmid ?? r.openalex_id ?? r.title}>
                    <label className="check">
                      <input type="checkbox" checked={ticked.has(r)} disabled={!!r.in_library && linked.includes(r.in_library)} onChange={() => tick(r)} />
                      <span className="strong">{r.title}</span>
                    </label>
                    <div className="small muted">{[r.authors, r.year, r.journal].filter(Boolean).join(" · ")}</div>
                    <div className="row wrap" style={{ gap: 6 }}>
                      {r.in_library && <Badge tone="tone-ok">{linked.includes(r.in_library) ? "On this topic" : `In your library, ${r.in_library}`}</Badge>}
                      {r.evidence_type && r.evidence_type !== "primary" && <Badge>{EVIDENCE_TYPE[r.evidence_type]}</Badge>}
                      <span className="tiny muted">{r.found_in.join(", ")}</span>
                      {/^https?:\/\//.test(r.url ?? "") && <a className="tiny" href={r.url} target="_blank" rel="noreferrer">Open the paper</a>}
                    </div>
                    {r.abstract && <details className="small"><summary className="muted">Abstract</summary><p>{r.abstract}</p></details>}
                  </li>
                ))}
              </ul>
            )}
          </>}
        </Modal>
      )}
    </>
  );
}
