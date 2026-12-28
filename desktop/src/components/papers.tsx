import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { AddPaperResult, EvidenceType } from "../api/types";
import { Field, Modal } from "./ui";
import { EVIDENCE_TYPE } from "../lib/format";
import { useAction, useToast } from "../lib/hooks";
import { useProfile } from "../lib/profile";

const EMPTY = {
  title: "", doi: "", pmid: "", authors: "", year: "", journal: "", country: "", study_design: "", sample_size: "",
  host_species: "", key_findings: "", stated_gaps: "", evidence_type: "primary" as EvidenceType, source_tool: "",
  url: "", tags: "", abstract: "",
};
type Found = { title: string | null; doi: string | null; authors: string | null; year: number | null; journal: string | null;
  abstract: string | null; evidence_type: EvidenceType; url: string | null; free: boolean };

export function AddPaperModal({ onClose, presetTags = "" }: { onClose: () => void; presetTags?: string }) {
  const plain = useProfile()?.plain;
  const [f, setF] = useState({ ...EMPTY, tags: presetTags });
  const [result, setResult] = useState<AddPaperResult | null>(null);
  const nav = useNavigate();
  const toast = useToast();
  const add = useAction((b: object) => api.post<AddPaperResult>("/api/papers", b));
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const lookup = useAction((doi: string) => api.post<Found>("/api/papers/lookup", { doi }),
    (r) => (r.free ? "Filled in. A free copy exists: its link is in the URL box." : "Filled in. Check the details before you add the paper."));
  const fill = () => lookup.run(f.doi).then((r) => setF((old) => ({ ...old, title: r.title ?? old.title, doi: r.doi ?? old.doi,
    authors: r.authors ?? old.authors, year: r.year ? String(r.year) : old.year, journal: r.journal ?? old.journal,
    abstract: r.abstract ?? "", evidence_type: r.evidence_type, url: r.url ?? old.url, source_tool: old.source_tool || "OpenAlex" }))).catch(() => {});

  const submit = async (force = false) => {
    const payload = {
      title: f.title, doi: f.doi || null, pmid: f.pmid || null, authors: f.authors || null,
      year: f.year ? Number(f.year) : null, journal: f.journal || null, country: f.country || null,
      study_design: f.study_design || null, sample_size: f.sample_size || null, host_species: f.host_species || null,
      key_findings: f.key_findings || null, evidence_type: f.evidence_type, source_tool: f.source_tool || null,
      url: f.url || null, abstract: f.abstract || null, tags: f.tags.split(",").map((t) => t.trim()).filter(Boolean),
      stated_gaps: f.stated_gaps.split("\n").map((t) => t.trim()).filter(Boolean), force_new: force,
    };
    try {
      const r = await add.run(payload);
      setResult(r);
      if (r.status === "created") { toast(`Added ${r.code}`); onClose(); nav(`/papers/${r.code}`); }
      else if (r.status === "merged") { toast(`Already in the library as ${r.code}; filled ${r.filled?.join(", ") || "gaps"}`); onClose(); nav(`/papers/${r.code}`); }
      else if (r.status === "unchanged") { toast(`Already in the library as ${r.code}`); onClose(); nav(`/papers/${r.code}`); }
    } catch { /* toast shown */ }
  };

  return (
    <Modal wide title="Add a paper" subtitle={`Papers are matched by DOI${plain ? "" : " and PMID"}, so adding one twice only fills in what was missing.`}
      onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        {result?.status === "possible_duplicate" && <button className="btn" onClick={() => submit(true)}>Add anyway</button>}
        <button className="btn btn-primary" disabled={f.title.trim().length < 3 || add.busy} onClick={() => submit(false)}>Add paper</button>
      </>}>
      {result && ["possible_duplicate", "conflict", "error"].includes(result.status) && (
        <div className="callout warn" style={{ marginBottom: 16 }}>{result.message}</div>
      )}
      <div className="form-grid">
        <Field label="Title" full><input type="text" value={f.title} onChange={set("title")} /></Field>
        <Field label="DOI" hint={f.abstract ? "The abstract was found too, and is saved with the paper." : "Paste a DOI and press Fill from DOI. Any form: 10.xxxx/..., doi.org link"}>
          <div className="row">
            <input type="text" style={{ flex: 1 }} value={f.doi} onChange={set("doi")} />
            <button type="button" className="btn btn-sm" disabled={!f.doi.trim() || lookup.busy} onClick={fill}>{lookup.busy ? "Looking…" : "Fill from DOI"}</button>
          </div>
        </Field>
        {!plain && <Field label="PMID"><input type="text" value={f.pmid} onChange={set("pmid")} /></Field>}
        <Field label="Authors" full><input type="text" value={f.authors} onChange={set("authors")} placeholder="Surname A, Surname B" /></Field>
        <Field label="Year"><input type="number" value={f.year} onChange={set("year")} /></Field>
        <Field label="Journal"><input type="text" value={f.journal} onChange={set("journal")} /></Field>
        <Field label="Study country"><input type="text" value={f.country} onChange={set("country")} /></Field>
        <Field label="Study design"><input type="text" value={f.study_design} onChange={set("study_design")} placeholder={plain ? "Survey, experiment, archive study..." : "Cross-sectional, cohort, SR..."} /></Field>
        {!plain && <>
        <Field label="Sample size"><input type="text" value={f.sample_size} onChange={set("sample_size")} /></Field>
        <Field label="Host species"><input type="text" value={f.host_species} onChange={set("host_species")} /></Field>
        </>}
        <Field label="Type of evidence">
          <select value={f.evidence_type} onChange={set("evidence_type")}>
            {Object.entries(EVIDENCE_TYPE).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </Field>
        <Field label="Found with"><input type="text" value={f.source_tool} onChange={set("source_tool")} placeholder={plain ? "OpenAlex, Google Scholar, library catalogue..." : "PubMed, Consensus, Elicit..."} /></Field>
        <Field label="Key findings" full><textarea value={f.key_findings} onChange={set("key_findings")} /></Field>
        <Field label="Research gaps the paper names" hint="One per line." full><textarea value={f.stated_gaps} onChange={set("stated_gaps")} /></Field>
        <Field label="Link"><input type="text" value={f.url} onChange={set("url")} /></Field>
        <Field label="Tags" hint="Comma-separated, e.g. supervisor"><input type="text" value={f.tags} onChange={set("tags")} /></Field>
      </div>
    </Modal>
  );
}

export function LogSearchModal({ onClose, preset = {} }: { onClose: () => void; preset?: { topic?: string; cell?: string } }) {
  const plain = useProfile()?.plain;
  const tools = plain ? ["OpenAlex", "Crossref", "Google Scholar", "Scopus", "Web of Science", "Library catalogue", "Consensus", "Elicit"]
    : ["PubMed", "OpenAlex", "Consensus", "Elicit", "medRxiv", "bioRxiv", "Wiley", "Clinical Trials", "Perplexity", "Google Scholar"];
  const [f, setF] = useState({ tool: "", query: "", filters: "", hits: "", relevant: "", purpose: "", notes: "",
    topic: preset.topic ?? "", cell: preset.cell ?? "", result_papers: "", is_disconfirmation: false });
  const save = useAction((b: object) => api.post<{ code: string }>("/api/searches", b), (r) => `Logged ${r.code}`);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const submit = () => save.run({
    tool: f.tool, query: f.query, filters: f.filters || null, hits: f.hits ? Number(f.hits) : null,
    relevant: f.relevant ? Number(f.relevant) : null, purpose: f.purpose || null, notes: f.notes || null,
    topic: f.topic || null, cell: f.cell || null, is_disconfirmation: f.is_disconfirmation,
    result_papers: f.result_papers.split(/[\s,;]+/).map((s) => s.trim()).filter(Boolean),
  }).then(onClose, () => {});
  return (
    <Modal wide title="Log a search" subtitle={`Record every search: it makes the topic choice auditable${plain ? "" : " and feeds a PRISMA flow later"}.`} onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!f.tool || !f.query || save.busy} onClick={submit}>Log search</button>
      </>}>
      <div className="form-grid">
        <Field label="Tool"><input type="text" value={f.tool} onChange={set("tool")} placeholder={tools[0]} list="tools" /></Field>
        <datalist id="tools">{tools.map((t) => <option key={t} value={t} />)}</datalist>
        <Field label="Purpose"><input type="text" value={f.purpose} onChange={set("purpose")} placeholder={plain ? "How much is published on T-004" : "Research volume for GI-I"} /></Field>
        <Field label="Query" full><textarea value={f.query} onChange={set("query")} style={{ minHeight: 60 }} /></Field>
        <Field label="Filters"><input type="text" value={f.filters} onChange={set("filters")} placeholder="2015–2026, English" /></Field>
        <div className="form-grid" style={{ gap: 12 }}>
          <Field label="Hits"><input type="number" value={f.hits} onChange={set("hits")} /></Field>
          <Field label="Relevant"><input type="number" value={f.relevant} onChange={set("relevant")} /></Field>
        </div>
        <Field label="Topic code"><input type="text" value={f.topic} onChange={set("topic")} placeholder="T-004" /></Field>
        {!plain && <Field label="Cell code"><input type="text" value={f.cell} onChange={set("cell")} placeholder="GI-I" /></Field>}
        <Field label="Papers it found (codes)" full><input type="text" value={f.result_papers} onChange={set("result_papers")} placeholder="P-0001, P-0002" /></Field>
        <Field label="Notes" full><textarea value={f.notes} onChange={set("notes")} /></Field>
        <label className="check full"><input type="checkbox" checked={f.is_disconfirmation} onChange={(e) => setF({ ...f, is_disconfirmation: e.target.checked })} />
          Disconfirmation search: looking for work that would kill this topic's novelty (does not count with 0 hits)</label>
      </div>
    </Modal>
  );
}
