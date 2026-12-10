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
  const rows = [...(data ?? [])].reverse();
  return (
    <div className="page">
      <PageHeader kicker="Records · Decisions" title="What has been decided"
        subtitle="The decision log you can show your supervisor: what was settled, when, and why."
        actions={<button className="btn btn-primary" onClick={() => setAdding(true)}><Icon name="plus" size={15} />Record decision</button>} />
      {isLoading ? <Loading /> : error ? <ErrorBox error={error} /> : !rows.length ? <Empty title="No decisions yet" /> : (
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
