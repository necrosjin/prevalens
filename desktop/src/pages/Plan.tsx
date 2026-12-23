import { useState } from "react";
import { api } from "../api/client";
import type { Phase, Plan } from "../api/types";
import { Badge, ErrorBox, Field, Loading, Modal, PageHeader } from "../components/ui";
import { Icon } from "../components/Icon";
import { useAction, useData } from "../lib/hooks";
import { useProfile } from "../lib/profile";

const STATUS: Record<Phase["status"], { label: string; tone: string }> = {
  todo: { label: "To do", tone: "" }, next: { label: "Next", tone: "tone-accent" },
  current: { label: "Now", tone: "tone-accent" }, done: { label: "Done", tone: "tone-ok" },
};

export function PlanPage() {
  const { data, isLoading, error } = useData<Plan>(["plan"], "/api/plan");
  const [editing, setEditing] = useState<Phase | null>(null);
  const plain = useProfile()?.plain;
  if (isLoading) return <div className="page"><Loading /></div>;
  if (error) return <div className="page"><ErrorBox error={error} /></div>;
  const plan = data!;
  return (
    <div className="page">
      <PageHeader kicker="Research · Plan" title={plain ? "From first ideas to an approved proposal" : "From topic map to approved synopsis"}
        subtitle={<>Now: <strong>{plan.current_phase}</strong>. Next step: {plan.next_step}</>} />
      <div className="timeline">
        {plan.phases.map((p) => (
          <div key={p.id} className={`phase ${p.status}`}>
            <span className="node" />
            <div className="card" style={{ marginTop: 14 }}>
              <div className="row between top">
                <h3 className="card-title">{p.name}</h3>
                <Badge tone={STATUS[p.status].tone}>{STATUS[p.status].label}</Badge>
              </div>
              <div className="small muted" style={{ marginTop: 4 }}>{p.period}</div>
              <p className="small" style={{ margin: "12px 0" }}>{p.work}</p>
              <div className="small"><span className="muted">Output: </span>{p.output}</div>
              <button className="btn btn-sm btn-ghost" style={{ marginTop: 12 }} onClick={() => setEditing(p)}>
                <Icon name="edit" size={14} />Edit
              </button>
            </div>
          </div>
        ))}
      </div>
      {editing && <EditPhase phase={editing} onClose={() => setEditing(null)} />}
    </div>
  );
}

function EditPhase({ phase, onClose }: { phase: Phase; onClose: () => void }) {
  const [f, setF] = useState({ name: phase.name, period: phase.period ?? "", status: phase.status, work: phase.work ?? "", output: phase.output ?? "" });
  const save = useAction((b: typeof f) => api.patch(`/api/phases/${phase.id}`, b), "Phase updated");
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  return (
    <Modal title="Edit phase" onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={save.busy} onClick={() => save.run(f).then(onClose, () => {})}>Save</button>
      </>}>
      <div className="form-grid">
        <Field label="Name" full><input type="text" value={f.name} onChange={set("name")} /></Field>
        <Field label="When"><input type="text" value={f.period} onChange={set("period")} /></Field>
        <Field label="Status">
          <select value={f.status} onChange={set("status")}>
            {Object.entries(STATUS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
          </select>
        </Field>
        <Field label="Work" full><textarea value={f.work} onChange={set("work")} /></Field>
        <Field label="Output" full><input type="text" value={f.output} onChange={set("output")} /></Field>
      </div>
    </Modal>
  );
}
