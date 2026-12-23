import { useState } from "react";
import { Link } from "react-router-dom";
import { api, openPath } from "../api/client";
import type { AddPaperResult, Paths } from "../api/types";
import { Badge, Field, Modal } from "./ui";
import { Icon } from "./Icon";
import { useAction, useData, useToast } from "../lib/hooks";
import { useProfile } from "../lib/profile";

interface ImportResult {
  format: string; found: number; counts: Record<string, number>; results: AddPaperResult[]; problems: string[];
}

const FORMAT_LABEL: Record<string, string> = { bibtex: "BibTeX", ris: "RIS", medline: "PubMed MEDLINE" };
const STATUS_TONE: Record<string, string> = {
  created: "tone-ok", merged: "tone-accent", unchanged: "", possible_duplicate: "tone-warn", conflict: "tone-bad", error: "tone-bad",
};

export function ImportReferencesModal({ onClose }: { onClose: () => void }) {
  const plain = useProfile()?.plain;
  const [text, setText] = useState("");
  const [fileName, setFileName] = useState<string | null>(null);
  const [source, setSource] = useState("");
  const [tags, setTags] = useState("");
  const [result, setResult] = useState<ImportResult | null>(null);
  const run = useAction((b: object) => api.post<ImportResult>("/api/papers/import", b),
    (r) => `Imported from ${FORMAT_LABEL[r.format] ?? r.format}: ${r.counts.created ?? 0} new`);

  const readFile = (f: File | undefined) => {
    if (!f) return;
    const reader = new FileReader();
    reader.onload = () => { setText(String(reader.result ?? "")); setFileName(f.name); };
    reader.readAsText(f);
  };
  const submit = () => run.run({ text, source_tool: source || null, tags: tags.split(",").map((t) => t.trim()).filter(Boolean) })
    .then(setResult, () => {});

  if (result) {
    // Merges are routine (an existing paper got its blanks filled); only these need a decision.
    const notable = result.results.filter((r) => ["possible_duplicate", "conflict", "error"].includes(r.status));
    return (
      <Modal wide title="Import finished" subtitle={`${result.found} references read from ${FORMAT_LABEL[result.format] ?? result.format}.`}
        onClose={onClose} actions={<button className="btn btn-primary" onClick={onClose}>Done</button>}>
        <div className="row wrap" style={{ marginBottom: 14 }}>
          {Object.entries(result.counts).map(([k, v]) => <Badge key={k} tone={STATUS_TONE[k] ?? ""}>{v} {k.replace("_", " ")}</Badge>)}
        </div>
        {result.problems.map((p) => <div key={p} className="callout warn small" style={{ marginBottom: 8 }}>{p}</div>)}
        {notable.length > 0 && (
          <div className="stack tight">
            <div className="small muted">These need a look:</div>
            {notable.map((r, i) => (
              <div key={i} className="panel small">
                <Badge tone={STATUS_TONE[r.status]}>{r.status.replace("_", " ")}</Badge>{" "}
                {r.code ? <Link to={`/papers/${r.code}`} className="mono" onClick={onClose}>{r.code}</Link> : null} {r.title}
                {r.message && <div className="muted" style={{ marginTop: 4 }}>{r.message}</div>}
              </div>
            ))}
          </div>
        )}
      </Modal>
    );
  }

  return (
    <Modal wide title="Import references"
      subtitle={plain ? "BibTeX (Zotero, Google Scholar) or RIS (Zotero, Scopus). Papers already in the library are matched by DOI and only their blanks are filled."
        : "BibTeX (Zotero, Google Scholar), RIS (Zotero, Scopus) or PubMed's MEDLINE (.nbib, from 'Send to > Citation manager'). Papers already in the library are matched by DOI and PMID and only their blanks are filled."}
      onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!text.trim() || run.busy} onClick={submit}>{run.busy ? "Importing…" : "Import"}</button>
      </>}>
      <div className="form-grid">
        <Field label="File" full hint={fileName ? `Loaded ${fileName}` : "Or paste the text below."}>
          <input type="file" accept=".bib,.ris,.nbib,.txt,.medline" onChange={(e) => readFile(e.target.files?.[0])} />
        </Field>
        <Field label="References" full>
          <textarea value={text} onChange={(e) => { setText(e.target.value); setFileName(null); }} style={{ minHeight: 180 }}
            className="mono" placeholder={`@article{...}  or  TY  - JOUR ...${plain ? "" : "  or  PMID- ..."}`} />
        </Field>
        <Field label="Found with" hint="Recorded on every imported paper"><input type="text" value={source} onChange={(e) => setSource(e.target.value)} placeholder={plain ? "Zotero, Scopus..." : "Zotero, PubMed, Scopus..."} /></Field>
        <Field label="Tags for these papers" hint="Comma-separated"><input type="text" value={tags} onChange={(e) => setTags(e.target.value)} placeholder={plain ? "e.g. online learning" : "e.g. brucellosis"} /></Field>
      </div>
    </Modal>
  );
}

export function ExportReferencesButtons({ tag, topic }: { tag?: string; topic?: string }) {
  const paths = useData<Paths>(["paths"], "/api/data/paths");
  const toast = useToast();
  const run = useAction((format: "bibtex" | "ris") =>
    api.post<{ path: string; papers: number; keys_assigned: number }>("/api/papers/export", { format, tag, topic }),
  (r) => `Exported ${r.papers} papers${r.keys_assigned ? ` (${r.keys_assigned} new citation keys)` : ""}`);
  const go = async (format: "bibtex" | "ris") => {
    try {
      await run.run(format);
      if (paths.data) {
        const msg = await openPath(paths.data.exports);
        if (msg) toast(msg, "error");
      }
    } catch { /* toast shown */ }
  };
  return (
    <div className="row" style={{ gap: 6 }}>
      <button className="btn" disabled={run.busy} onClick={() => go("bibtex")} title="For Zotero: File > Import">
        <Icon name="external" size={15} />Export BibTeX</button>
      <button className="btn btn-ghost" disabled={run.busy} onClick={() => go("ris")}>RIS</button>
    </div>
  );
}
