import { useState } from "react";
import { Link } from "react-router-dom";
import { api, qs } from "../api/client";
import type { FindingsRow } from "../api/types";
import { Empty, ErrorBox, Field, Loading, Modal } from "./ui";
import { Icon } from "./Icon";
import { useAction, useData } from "../lib/hooks";

const PARTS = [["aim", "Aim"], ["method", "Method"], ["findings", "Findings"]] as const;
const ROW_LIMIT = 200;      // the same limit as findings_table in services/findings.py

/** Aim, method and findings of papers side by side: of one topic, or of the whole library. */
export function FindingsTable({ topic }: { topic?: string }) {
  const { data, isLoading, error } = useData<FindingsRow[]>(["findings-table", topic ?? ""], `/api/findings-table${qs({ topic })}`);
  const [editing, setEditing] = useState<FindingsRow | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const lookUp = useAction((codes: string[]) => api.post<{ found: number; not_found: number; later: number; failed: string[] }>("/api/findings-table/abstracts", { codes }));
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  if (!data.length) return <Empty title="No papers yet">{topic ? "Press Find papers, or link papers to this topic under Evidence." : "Add papers first."}</Empty>;
  const missing = data.filter((r) => !r.abstract).map((r) => r.code);
  const getAbstracts = () => lookUp.run(missing).then((r) => setNote([
    `Found ${r.found} ${r.found === 1 ? "abstract" : "abstracts"}, ${r.not_found} not found.`,
    r.later ? `${r.later} not looked up yet: press the button again.` : "", ...r.failed].filter(Boolean).join(" ")), () => {});
  return (
    <>
      <div className="row between wrap" style={{ marginBottom: 14 }}>
        <span className="muted small">Text marked “From the abstract” is picked by simple rules. Check it against the paper before you use it.</span>
        {missing.length > 0 && <button className="btn btn-sm" disabled={lookUp.busy} onClick={getAbstracts}>
          <Icon name="search" size={14} />{lookUp.busy ? "Looking…" : `Get ${missing.length} missing ${missing.length === 1 ? "abstract" : "abstracts"}`}</button>}
      </div>
      {note && <div className="callout small" style={{ marginBottom: 14 }}>{note}</div>}
      {data.length === ROW_LIMIT && <div className="callout small" style={{ marginBottom: 14 }}>Showing the newest {ROW_LIMIT} papers.</div>}
      <div className="table-wrap">
        <table className="table findings">
          <thead><tr><th>Paper</th>{PARTS.map(([k, label]) => <th key={k}>{label}</th>)}<th /></tr></thead>
          <tbody>
            {data.map((r) => (
              <tr key={r.code}>
                <td><Link className="strong" to={`/papers/${r.code}`}>{r.title}</Link>
                  <div className="tiny muted">{[r.authors?.split(",")[0], r.year, r.journal].filter(Boolean).join(" · ")}</div></td>
                {PARTS.map(([k]) => (
                  <td key={k}>{r[k]
                    ? <><div className="clamp">{r[k]}</div>{r[`${k}_from`] === "abstract" && <div className="tiny muted">From the abstract</div>}</>
                    : <span className="small muted">{r.abstract ? "Not found in the abstract" : "No abstract saved"}</span>}</td>
                ))}
                <td><button className="btn btn-sm btn-ghost" aria-label={`Read and edit ${r.code}`} title="Read in full and edit" onClick={() => setEditing(r)}><Icon name="edit" size={14} /></button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {editing && <EditFindings row={editing} onClose={() => setEditing(null)} />}
    </>
  );
}

function EditFindings({ row, onClose }: { row: FindingsRow; onClose: () => void }) {
  const [f, setF] = useState({ aim: row.aim ?? "", method: row.method ?? "", findings: row.findings ?? "" });
  const save = useAction((b: object) => api.patch(`/api/papers/${row.code}`, b), `Saved ${row.code}`);
  // Only what the student changed is saved, so the abstract's sentences never turn into notes by accident.
  const changed = Object.fromEntries(PARTS.filter(([k]) => f[k] !== (row[k] ?? "")).map(([k]) => [k === "findings" ? "key_findings" : k, f[k].trim() || null]));
  return (
    <Modal wide title={row.title} subtitle="Write it in your own words. A box you do not change is not saved as yours." onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!Object.keys(changed).length || save.busy} onClick={() => save.run(changed).then(onClose, () => {})}>Save</button>
      </>}>
      <div className="stack">
        {PARTS.map(([k, label]) => (
          <Field key={k} label={label} hint={row[`${k}_from`] === "abstract" ? "From the abstract" : undefined}>
            <textarea rows={4} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} />
          </Field>
        ))}
        {row.abstract && <details className="small"><summary className="muted">Abstract</summary><p>{row.abstract}</p></details>}
      </div>
    </Modal>
  );
}
