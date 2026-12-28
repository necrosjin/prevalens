import { useState, type ReactNode } from "react";
import { GAP_TYPES, GapTypeSelect, gapMeaning } from "../components/gapTypes";
import type { GapType } from "../api/types";
import { Link, useParams } from "react-router-dom";
import { api, openExternal, openPath } from "../api/client";
import type { EvidenceType, PaperDetail, Paths } from "../api/types";
import { Badge, Empty, ErrorBox, Field, KeyValues, Loading, Modal, PageHeader, Section, Suggested } from "../components/ui";

interface Offer { aim: string | null; method: string | null; key_findings: string | null; gaps: string[] }
const useOffer = (code: string) => useData<Offer>(["suggestions", code], `/api/papers/${code}/suggestions`).data;
import { Icon } from "../components/Icon";
import { LinkEvidenceModal } from "../components/evidence";
import { PaperExtraction } from "../components/extraction";
import { EVIDENCE_TYPE, ROLE_LABEL, dateTime } from "../lib/format";
import { useAction, useData, useToast } from "../lib/hooks";
import { useProfile } from "../lib/profile";

export function PaperPage() {
  const { code = "" } = useParams();
  const plain = useProfile()?.plain;
  const { data: p, isLoading, error } = useData<PaperDetail>(["paper", code], `/api/papers/${code}`);
  const paths = useData<Paths>(["paths"], "/api/data/paths");
  const [modal, setModal] = useState<null | "edit" | "gap" | "link-topic" | "link-cell">(null);
  const toast = useToast();
  const promote = useAction(() => api.patch(`/api/papers/${code}`, { staged: false }), "Moved to the library");
  const archive = useAction((archived: boolean) => api.patch(`/api/papers/${code}`, { archived }),
    (r) => (r ? "Saved" : null));
  const setPdf = useAction((pdf_path: string) => api.patch(`/api/papers/${code}`, { pdf_path }), "PDF linked");
  const attachPdf = async () => {
    if (!window.studio?.pickPdf || !p) return;
    try {
      const picked = await window.studio.pickPdf(p.citation_key || p.code);
      if (!picked) return;
      await setPdf.run(picked.relative);
      if (picked.copied) toast(`Copied into ${picked.relative}`);
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "error");
    }
  };
  if (isLoading) return <div className="page"><Loading /></div>;
  if (error || !p) return <div className="page"><ErrorBox error={error} /></div>;
  const openPdf = async () => {
    if (!p.pdf_path || !paths.data) return;
    const full = /^[a-zA-Z]:[\\/]/.test(p.pdf_path) ? p.pdf_path : `${paths.data.thesis}\\${p.pdf_path}`;
    const msg = await openPath(full);
    if (msg) toast(msg, "error");
  };
  return (
    <div className="page">
      <Link to="/papers" className="small row" style={{ gap: 4, marginBottom: 14 }}><Icon name="back" size={14} />Library</Link>
      <PageHeader
        kicker={<>{p.code} · {EVIDENCE_TYPE[p.evidence_type]}{p.year ? ` · ${p.year}` : ""}</>}
        title={p.title}
        subtitle={[p.authors, p.journal].filter(Boolean).join(" · ") || undefined}
        actions={<>
          {p.doi && <button className="btn" onClick={() => openExternal(`https://doi.org/${p.doi}`)}><Icon name="external" size={15} />DOI</button>}
          {p.pmid && !plain && <button className="btn" onClick={() => openExternal(`https://pubmed.ncbi.nlm.nih.gov/${p.pmid}/`)}><Icon name="external" size={15} />PubMed</button>}
          {p.pdf_path && <button className="btn" onClick={openPdf}><Icon name="folder" size={15} />PDF</button>}
          {window.studio?.pickPdf && (
            <button className="btn btn-ghost" onClick={attachPdf} title="Choose the PDF; one from outside the Thesis folder is copied into 03 Papers">
              {p.pdf_path ? "Replace PDF" : "Attach PDF"}</button>
          )}
          <button className="btn" onClick={() => setModal("edit")}><Icon name="edit" size={15} />Edit</button>
          <button className="btn btn-ghost" disabled={archive.busy} onClick={() => archive.run(!p.archived).catch(() => {})}
            title={p.archived ? "Bring back into the library" : "Hide from the library and searches; nothing is deleted"}>
            {p.archived ? "Restore" : "Archive"}</button>
        </>}
      />
      {!!p.archived && <div className="callout warn small" style={{ marginBottom: 18 }}>This paper is archived: it is hidden from the library and searches. Nothing was deleted.</div>}
      {!!p.staged && <div className="callout small row between" style={{ marginBottom: 18 }}>
        <span>Staged: a literature search added this record and nobody has read it yet. Once you have read it, move it to the library.</span>
        <button className="btn btn-sm btn-primary" disabled={promote.busy} onClick={() => promote.run(undefined).catch(() => {})}>Move to library</button>
      </div>}
      <div className="split">
        <div>
          <div className="card">
            <KeyValues rows={[
              ["Study country", p.country], ["Study design", p.study_design], ...(plain ? [] : [["Sample size", p.sample_size], ["Host species", p.host_species]] as [string, ReactNode][]),
              ["DOI", p.doi && <span className="mono">{p.doi}</span>],
              ...(plain ? [] : [["PMID", p.pmid && <span className="mono">{p.pmid}</span>]] as [string, ReactNode][]), ["Found with", p.source_tool],
              ["Tags", p.tags.length ? <span className="row wrap" style={{ gap: 4 }}>{p.tags.map((t) => <Badge key={t}>{t}</Badge>)}</span> : null],
              ["Added", dateTime(p.created_at)],
            ]} />
          </div>
          <Section title="Key findings">
            {p.key_findings ? <div className="card prose">{p.key_findings}</div> : <Empty title="No findings noted" />}
          </Section>
          {p.abstract && <Section title="Abstract"><div className="card prose small">{p.abstract}</div></Section>}
          {!plain && <PaperExtraction code={p.code} />}
        </div>
        <div>
          <Section title="Gaps it names" aside={`${p.gaps.length}`}
            actions={<button className="btn btn-sm" onClick={() => setModal("gap")}><Icon name="plus" size={14} />Add gap</button>}>
            {p.gaps.length ? (
              <div className="stack">
                {p.gaps.map((g) => (
                  <div key={g.code} className="card flat">
                    <div className="row between"><span className="mono muted">{g.code}</span><GapTypeSelect code={g.code} value={g.gap_type} /></div>
                    <div>{g.text}</div>
                    {g.quote && <div className="small ink-2" style={{ marginTop: 6, fontStyle: "italic" }}>“{g.quote}”</div>}
                  </div>
                ))}
              </div>
            ) : <Empty title="No gaps recorded">Gaps a paper names itself are strong evidence of novelty.</Empty>}
          </Section>
          <Section title="Linked to" aside={`${p.links.length}`}
            actions={<>
              <button className="btn btn-sm" onClick={() => setModal("link-topic")}>Topic</button>
              {!plain && <button className="btn btn-sm" onClick={() => setModal("link-cell")}>Cell</button>}
            </>}>
            {p.links.length ? (
              <div className="stack tight">
                {p.links.map((l, i) => (
                  <div key={i} className="row small">
                    {l.topic ? <Link className="mono" to={`/topics/${l.topic}`}>{l.topic}</Link> : <Link className="mono" to={`/map/${l.cell}`}>{l.cell}</Link>}
                    <Badge>{ROLE_LABEL[l.role]}</Badge>
                    {l.gap && <span className="mono muted">{l.gap}</span>}
                  </div>
                ))}
              </div>
            ) : <Empty title="Not linked yet" />}
          </Section>
          {p.found_by.length > 0 && <Section title="Found by searches">
            <div className="row wrap">{p.found_by.map((s) => <Badge key={s}>{s}</Badge>)}</div>
          </Section>}
        </div>
      </div>
      {modal === "edit" && <EditPaper p={p} onClose={() => setModal(null)} />}
      {modal === "gap" && <AddGap code={p.code} onClose={() => setModal(null)} />}
      {modal === "link-topic" && <LinkOne paper={p.code} kind="topic" onClose={() => setModal(null)} />}
      {modal === "link-cell" && <LinkOne paper={p.code} kind="cell" onClose={() => setModal(null)} />}
    </div>
  );
}

function EditPaper({ p, onClose }: { p: PaperDetail; onClose: () => void }) {
  const offer = useOffer(p.code);
  const plain = useProfile()?.plain;
  const fields = (["title", "authors", "journal", "country", "study_design", "sample_size", "host_species", "source_tool", "url", "pdf_path", "citation_key"] as const)
    .filter((k) => !plain || (k !== "sample_size" && k !== "host_species"));
  const [f, setF] = useState<Record<string, string>>(() => ({
    ...Object.fromEntries(fields.map((k) => [k, (p[k] as string | null) ?? ""])),
    year: p.year ? String(p.year) : "", key_findings: p.key_findings ?? "", abstract: p.abstract ?? "",
    evidence_type: p.evidence_type, tags: p.tags.join(", "),
  }));
  const save = useAction((b: object) => api.patch(`/api/papers/${p.code}`, b), "Paper updated");
  const labels: Record<string, string> = { title: "Title", authors: "Authors", journal: "Journal", country: "Study country",
    study_design: "Study design", sample_size: "Sample size", host_species: "Host species", source_tool: "Found with",
    url: "Link", pdf_path: "PDF path", citation_key: "Citation key" };
  const submit = () => save.run({
    ...Object.fromEntries(fields.map((k) => [k, f[k] || null])), year: f.year ? Number(f.year) : null,
    key_findings: f.key_findings || null, abstract: f.abstract || null, evidence_type: f.evidence_type as EvidenceType,
    tags: f.tags.split(",").map((t) => t.trim()).filter(Boolean),
  }).then(onClose, () => {});
  return (
    <Modal wide title={`Edit ${p.code}`} subtitle={plain ? "The DOI cannot be changed: it identifies the paper." : "DOI and PMID cannot be changed: they identify the paper."} onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={save.busy} onClick={submit}>Save</button>
      </>}>
      <div className="form-grid">
        {fields.map((k) => (
          <Field key={k} label={labels[k]} full={k === "title" || k === "authors"} hint={k === "pdf_path" ? "Relative to the Thesis folder, e.g. 03 Papers\\smith2023.pdf" : undefined}>
            <input type="text" value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} />
          </Field>
        ))}
        <Field label="Year"><input type="number" value={f.year} onChange={(e) => setF({ ...f, year: e.target.value })} /></Field>
        <Field label="Type of evidence">
          <select value={f.evidence_type} onChange={(e) => setF({ ...f, evidence_type: e.target.value })}>
            {Object.entries(EVIDENCE_TYPE).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </Field>
        <Field label="Tags" full><input type="text" value={f.tags} onChange={(e) => setF({ ...f, tags: e.target.value })} /></Field>
        <Field label="Key findings" full><Suggested value={f.key_findings} onChange={(v) => setF({ ...f, key_findings: v })} suggestion={offer?.key_findings} /></Field>
        <Field label="Abstract" full><textarea value={f.abstract} onChange={(e) => setF({ ...f, abstract: e.target.value })} /></Field>
      </div>
    </Modal>
  );
}

function AddGap({ code, onClose }: { code: string; onClose: () => void }) {
  const gaps = useOffer(code)?.gaps ?? [];
  const [n, setN] = useState(0);                                     // which of the abstract's gap sentences is offered
  const [text, setText] = useState("");
  const [gapType, setGapType] = useState("");
  const plain = useProfile()?.plain;
  const [quote, setQuote] = useState("");
  const save = useAction((b: object) => api.post<{ code: string }>(`/api/papers/${code}/gaps`, b), (r) => `Recorded ${r.code}`);
  return (
    <Modal title="Research gap the paper names" onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!text.trim() || save.busy} onClick={() => save.run({ text, quote: quote || null, gap_type: gapType || null }).then(onClose, () => {})}>Save</button>
      </>}>
      <div className="stack">
        <Field label="The gap, in your words"><Suggested value={text} onChange={setText} suggestion={gaps[n]} /></Field>
        {gaps.length > 1 && <div><button type="button" className="link-btn small" onClick={() => setN((n + 1) % gaps.length)}>
          Show another suggestion ({n + 1} of {gaps.length})</button></div>}
        <Field label="The paper's own words" hint={`Optional quote, useful in the ${plain ? "proposal" : "synopsis"}.`}><Suggested value={quote} onChange={setQuote} suggestion={gaps[n]} rows={3} /></Field>
        <Field label="Type of gap" hint={gapType ? gapMeaning(gapType as GapType, plain) : "Optional; Miles (2017) names seven types"}>
          <select value={gapType} onChange={(e) => setGapType(e.target.value)}>
            <option value="">Not sure yet</option>
            {(Object.keys(GAP_TYPES) as GapType[]).map((k) => <option key={k} value={k}>{GAP_TYPES[k].label}</option>)}
          </select></Field>
      </div>
    </Modal>
  );
}

function LinkOne({ paper, kind, onClose }: { paper: string; kind: "topic" | "cell"; onClose: () => void }) {
  const [target, setTarget] = useState("");
  const [chosen, setChosen] = useState<string | null>(null);
  if (chosen) {
    return <LinkEvidenceModal initialCodes={paper} target={kind === "topic" ? { topic: chosen } : { cell: chosen }} onClose={onClose} />;
  }
  return (
    <Modal title={`Link ${paper} to a ${kind}`} onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!target.trim()} onClick={() => setChosen(target.trim().toUpperCase())}>Next</button>
      </>}>
      <Field label={kind === "topic" ? "Topic code" : "Cell code"}>
        <input type="text" value={target} onChange={(e) => setTarget(e.target.value)} placeholder={kind === "topic" ? "T-001" : "GI-I"} />
      </Field>
    </Modal>
  );
}
