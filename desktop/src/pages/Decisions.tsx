import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { Decision } from "../api/types";
import { Empty, ErrorBox, Field, Loading, Modal, PageHeader } from "../components/ui";
import { Icon } from "../components/Icon";
import { date } from "../lib/format";
import { useAction, useData } from "../lib/hooks";

export function DecisionsPage() {
  const { data, isLoading, error } = useData<Decision[]>(["decisions"], "/api/decisions");
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<Decision | null>(null);
  const [text, setText] = useState("");
  const words = text.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const all = [...(data ?? [])].reverse();
  const rows = all.filter((d) => words.every((w) =>
    [d.code, d.decision, d.rationale, d.topic, d.decided_on].join(" ").toLowerCase().includes(w)));
  return (
    <div className="page">
      <PageHeader kicker="Records · Decisions" title="What has been decided"
        subtitle="The decision log you can show your supervisor: what was settled, when, and why. The research chat records decisions here too, and reads them before suggesting something already settled."
        actions={<button className="btn btn-primary" onClick={() => setAdding(true)}><Icon name="plus" size={15} />Record decision</button>} />
      {all.length > 0 && (
        <div className="toolbar">
          <input type="search" className="search-input" placeholder="Search decisions, reasons, topics…" value={text}
            onChange={(e) => setText(e.target.value)} />
          <span className="small muted">{rows.length === all.length ? `${all.length} decisions` : `${rows.length} of ${all.length}`}</span>
        </div>
      )}
      {isLoading ? <Loading /> : error ? <ErrorBox error={error} /> : !all.length ? (
        <Empty title="No decisions yet">Record one with the button above, or ask the research chat to record what you settled.</Empty>
      ) : !rows.length ? <Empty title="No decision matches" /> : (
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Date</th><th>Decision</th><th /></tr></thead>
            <tbody>
              {rows.map((d) => (
                <tr key={d.id}>
                  <td className="nowrap" style={{ width: 120 }}>{date(d.decided_on)}<div className="mono muted">{d.code}</div></td>
                  <td>
                    <div>{d.decision}</div>
                    {d.rationale && <div className="small muted" style={{ marginTop: 4 }}>{d.rationale}</div>}
                    {d.topic && <Link className="small mono" to={`/topics/${d.topic}`}>{d.topic}</Link>}
                  </td>
                  <td style={{ width: 60 }}><button className="btn btn-sm btn-ghost" onClick={() => setEditing(d)} title="Correct this decision">
                    <Icon name="edit" size={14} /></button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {adding && <AddDecision onClose={() => setAdding(false)} />}
      {editing && <AddDecision existing={editing} onClose={() => setEditing(null)} />}
    </div>
  );
}

function AddDecision({ onClose, existing }: { onClose: () => void; existing?: Decision }) {
  const today = new Date().toISOString().slice(0, 10);
  const [f, setF] = useState({ decision: existing?.decision ?? "", rationale: existing?.rationale ?? "",
    decided_on: existing?.decided_on ?? today, topic: existing?.topic ?? "" });
  const save = useAction((b: object) => (existing ? api.patch(`/api/decisions/${existing.code}`, b) : api.post<{ code: string }>("/api/decisions", b)),
    existing ? "Decision corrected" : "Decision recorded");
  return (
    <Modal title={existing ? `Correct ${existing.code}` : "Record a decision"} onClose={onClose}
      subtitle={existing ? "The history keeps the earlier wording." : undefined}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!f.decision.trim() || save.busy}
          onClick={() => save.run({ ...f, rationale: f.rationale || null, topic: f.topic || null }).then(onClose, () => {})}>Save</button>
      </>}>
      <div className="form-grid">
        <Field label="Decision" full><textarea value={f.decision} onChange={(e) => setF({ ...f, decision: e.target.value })} /></Field>
        <Field label="Why" full><textarea value={f.rationale} onChange={(e) => setF({ ...f, rationale: e.target.value })} /></Field>
        <Field label="Date"><input type="date" value={f.decided_on} onChange={(e) => setF({ ...f, decided_on: e.target.value })} /></Field>
        <Field label="About topic" hint="Optional, e.g. T-004"><input type="text" value={f.topic} onChange={(e) => setF({ ...f, topic: e.target.value })} /></Field>
      </div>
    </Modal>
  );
}
