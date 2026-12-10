import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { EvidenceRow, Role } from "../api/types";
import { Badge, Empty, Field, Modal } from "./ui";
import { Icon } from "./Icon";
import { EVIDENCE_TYPE, ROLE_LABEL, splitCodes } from "../lib/format";
import { useAction } from "../lib/hooks";

const ROLE_ORDER: Role[] = ["names_gap", "supports_need", "prior_work", "method", "against", "context"];
const ROLE_TONE: Partial<Record<Role, string>> = { names_gap: "tone-accent", supports_need: "tone-ok", prior_work: "tone-warn", against: "tone-bad", method: "tone-info" };

export function EvidenceList({ rows, target }: { rows: EvidenceRow[]; target: { topic?: string; cell?: string } }) {
  const unlink = useAction((b: { paper: string; role: Role }) => api.del("/api/evidence", { ...b, ...target }), "Link removed");
  if (!rows.length) return <Empty title="No papers linked yet">Link papers from the library, or let the research chat link them.</Empty>;
  return (
    <div className="stack loose">
      {ROLE_ORDER.filter((r) => rows.some((x) => x.role === r)).map((role) => (
        <div key={role}>
          <div className="row" style={{ marginBottom: 8 }}>
            <Badge tone={ROLE_TONE[role] ?? ""}>{ROLE_LABEL[role]}</Badge>
            <span className="muted small">{rows.filter((x) => x.role === role).length}</span>
          </div>
          <div className="table-wrap">
            <table className="table">
              <tbody>
                {rows.filter((x) => x.role === role).map((r, i) => (
                  <tr key={`${r.code}-${i}`}>
                    <td style={{ width: 80 }} className="mono"><Link to={`/papers/${r.code}`}>{r.code}</Link></td>
                    <td>
                      <div>{r.title}</div>
                      <div className="small muted">
                        {[r.year, r.country, r.study_design, EVIDENCE_TYPE[r.evidence_type]].filter(Boolean).join(" · ")}
                      </div>
                      {r.gap_text && <div className="small" style={{ marginTop: 4 }}>Gap {r.gap}: {r.gap_text}</div>}
                      {r.note && <div className="small ink-2" style={{ marginTop: 4 }}>{r.note}</div>}
                    </td>
                    <td style={{ width: 48 }}>
                      <button className="btn btn-ghost btn-icon btn-sm" title="Remove this link"
                        onClick={() => unlink.run({ paper: r.code, role: r.role }).catch(() => {})}>
                        <Icon name="x" size={14} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}
    </div>
  );
}

export function LinkEvidenceModal({ target, onClose, initialCodes = "" }: {
  target: { topic?: string; cell?: string }; onClose: () => void; initialCodes?: string;
}) {
  const [codes, setCodes] = useState(initialCodes);
  const [role, setRole] = useState<Role>("supports_need");
  const [gap, setGap] = useState("");
  const [note, setNote] = useState("");
  const link = useAction((b: object) => api.post<{ paper: string; status: string }[]>("/api/evidence", b),
    (r) => `${r.filter((x) => x.status === "linked").length} linked`);
  const submit = () => link.run({ papers: splitCodes(codes), role, note: note || null, gap: gap.trim() || null, ...target })
    .then(onClose, () => {});
  return (
    <Modal title="Link papers" subtitle={`To ${target.topic ? `topic ${target.topic}` : `cell ${target.cell}`}. Use paper codes from the library, e.g. P-0012.`}
      onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!splitCodes(codes).length || link.busy} onClick={submit}>Link</button>
      </>}>
      <div className="form-grid">
        <Field label="Paper codes" hint="Separate several with commas or spaces." full>
          <input type="text" value={codes} onChange={(e) => setCodes(e.target.value)} placeholder="P-0001, P-0004" />
        </Field>
        <Field label="How the papers bear on it">
          <select value={role} onChange={(e) => setRole(e.target.value as Role)}>
            {ROLE_ORDER.map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
          </select>
        </Field>
        <Field label="Research gap code" hint="Optional, e.g. G-0003">
          <input type="text" value={gap} onChange={(e) => setGap(e.target.value)} />
        </Field>
        <Field label="Note" full><textarea value={note} onChange={(e) => setNote(e.target.value)} /></Field>
      </div>
    </Modal>
  );
}
