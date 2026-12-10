import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import type { CellDetail, CellStatus } from "../api/types";
import { Badge, Empty, ErrorBox, Field, KeyValues, Loading, Modal, PageHeader, Section } from "../components/ui";
import { Icon } from "../components/Icon";
import { EvidenceList, LinkEvidenceModal } from "../components/evidence";
import { NewTopicModal, TopicTile } from "../components/topics";
import { LogSearchModal } from "../components/papers";
import { SearchTable } from "./Searches";
import { GapMetricsCard } from "../components/gaps";
import { CELL_STATUS, tierTone } from "../lib/format";
import { useAction, useData } from "../lib/hooks";

const NOTE_FIELDS: [keyof CellDetail, string, string][] = [
  ["burden_note", "Importance or burden", "Cases, outbreaks, losses, users who need it, notifiable or priority status"],
  ["research_volume_note", "Research volume", "How much is published, globally and from your country"],
  ["sample_sources_note", "Sample sources", "Abattoirs, vet hospitals, markets, records, surveillance data"],
  ["test_cost_note", "Test costs", "Which tests, where, and what they cost"],
  ["summary", "Summary", "Your verdict on the cell"],
];

export function CellPage() {
  const { code = "" } = useParams();
  const { data: c, isLoading, error } = useData<CellDetail>(["cell", code], `/api/cells/${code}`);
  const [modal, setModal] = useState<null | "status" | "notes" | "link" | "topic" | "search">(null);
  if (isLoading) return <div className="page"><Loading /></div>;
  if (error || !c) return <div className="page"><ErrorBox error={error} /></div>;
  const st = CELL_STATUS[c.status];
  return (
    <div className="page">
      <Link to="/map" className="small row" style={{ gap: 4, marginBottom: 14 }}><Icon name="back" size={14} />Topic map</Link>
      <PageHeader
        kicker={<>{c.code} · {c.system_name}</>}
        title={c.examples ?? c.code}
        subtitle={<span className="row wrap"><Badge tone={tierTone(c.tier_key)}>{c.tier_label}</Badge><Badge tone={st.tone} dot>{st.label}</Badge></span>}
        actions={<>
          <button className="btn" onClick={() => setModal("status")}>Change status</button>
          <button className="btn" onClick={() => setModal("notes")}><Icon name="edit" size={15} />Edit notes</button>
        </>}
      />
      <div className="split">
        <div>
          <div className="card">
            <KeyValues rows={NOTE_FIELDS.map(([k, label]) => [label, c[k] ? <span className="prose">{String(c[k])}</span> : null])} />
          </div>
          <Section title="Evidence" aside={`${c.evidence.length} links`}
            actions={<button className="btn btn-sm" onClick={() => setModal("link")}><Icon name="link" size={14} />Link papers</button>}>
            <EvidenceList rows={c.evidence} target={{ cell: c.code }} />
          </Section>
        </div>
        <div>
          <div style={{ marginBottom: 8 }}><GapMetricsCard target={{ cell: c.code }} metrics={c.gap_metrics} /></div>
          <Section title="Topics here" aside={`${c.topics.length}`}
            actions={<button className="btn btn-sm" onClick={() => setModal("topic")}><Icon name="plus" size={14} />New topic</button>}>
            {c.status !== "promising" && <div className="callout warn small" style={{ marginBottom: 12 }}>
              This cell is not promising, so a new topic here needs a reason.</div>}
            <div className="stack">
              {c.topics.length ? c.topics.map((t) => <TopicTile key={t.code} t={t} />) : <Empty title="No topics yet" />}
            </div>
          </Section>
          <Section title="Searches" aside={`${c.searches.length}`}
            actions={<button className="btn btn-sm" onClick={() => setModal("search")}><Icon name="plus" size={14} />Log search</button>}>
            {c.searches.length ? <SearchTable rows={c.searches} compact /> : <Empty title="No searches for this cell" />}
          </Section>
        </div>
      </div>
      {modal === "status" && <StatusModal cell={c} onClose={() => setModal(null)} />}
      {modal === "notes" && <NotesModal cell={c} onClose={() => setModal(null)} />}
      {modal === "link" && <LinkEvidenceModal target={{ cell: c.code }} onClose={() => setModal(null)} />}
      {modal === "topic" && <NewTopicModal cell={c.code} onClose={() => setModal(null)} />}
      {modal === "search" && <LogSearchModal preset={{ cell: c.code }} onClose={() => setModal(null)} />}
    </div>
  );
}

function StatusModal({ cell, onClose }: { cell: CellDetail; onClose: () => void }) {
  const [status, setStatus] = useState<CellStatus>(cell.status);
  const [reason, setReason] = useState("");
  const save = useAction((b: object) => api.patch(`/api/cells/${cell.code}`, b), "Status changed");
  return (
    <Modal title={`Status of ${cell.code}`} subtitle="A status change is recorded with your reason, so the history shows why each cell was kept or dropped." onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={status === cell.status || !reason.trim() || save.busy}
          onClick={() => save.run({ status, reason }).then(onClose, () => {})}>Save</button>
      </>}>
      <div className="stack">
        <div className="row wrap">
          {(Object.keys(CELL_STATUS) as CellStatus[]).map((k) => (
            <label key={k} className="check panel" style={{ flex: "1 1 40%" }}>
              <input type="radio" name="status" checked={status === k} onChange={() => setStatus(k)} />
              <span><strong>{CELL_STATUS[k].label}</strong><br /><span className="small muted">{HELP[k]}</span></span>
            </label>
          ))}
        </div>
        <Field label="Reason" hint="What the evidence showed."><textarea value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
      </div>
    </Modal>
  );
}

const HELP: Record<CellStatus, string> = {
  to_verify: "Not checked yet",
  verified: "Checked; real but not chosen",
  promising: "Checked and chosen: topics can be created here",
  dropped: "Checked and rejected",
};

function NotesModal({ cell, onClose }: { cell: CellDetail; onClose: () => void }) {
  const [f, setF] = useState<Record<string, string>>(() => Object.fromEntries(
    [["examples", cell.examples ?? ""], ...NOTE_FIELDS.map(([k]) => [k, String(cell[k] ?? "")])]));
  const save = useAction((b: object) => api.patch(`/api/cells/${cell.code}`, b), "Notes saved");
  return (
    <Modal wide title={`Evidence notes for ${cell.code}`} onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={save.busy} onClick={() => save.run(f).then(onClose, () => {})}>Save</button>
      </>}>
      <div className="form-grid">
        <Field label="Example diseases" full><input type="text" value={f.examples} onChange={(e) => setF({ ...f, examples: e.target.value })} /></Field>
        {NOTE_FIELDS.map(([k, label, hint]) => (
          <Field key={k} label={label} hint={hint} full={k === "summary"}>
            <textarea value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} />
          </Field>
        ))}
      </div>
    </Modal>
  );
}
