import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, qs } from "../api/client";
import type { FindingsRow } from "../api/types";
import { Empty, ErrorBox, Field, Loading, Modal, Suggested } from "./ui";
import { Icon } from "./Icon";
import { useOfflineModel } from "./offlineModel";
import { useAction, useData } from "../lib/hooks";

const PARTS = [["aim", "Aim"], ["method", "Method"], ["findings", "Findings"]] as const;
const ROW_LIMIT = 200;      // the same limit as findings_table in services/findings.py

const FROM = { abstract: "From the abstract", model: "From the abstract, picked by the offline model", saved: "" };

/** Aim, method and findings of papers side by side: of one topic, or of the whole library. */
export function FindingsTable({ topic }: { topic?: string }) {
  const { data, isLoading, error } = useData<FindingsRow[]>(["findings-table", topic ?? ""], `/api/findings-table${qs({ topic })}`);
  const [editing, setEditing] = useState<FindingsRow | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const lookUp = useAction((codes: string[]) => api.post<{ found: number; not_found: number; later: number; failed: string[] }>("/api/findings-table/abstracts", { codes }));
  const model = useOfflineModel().data;
  const pick = useAction((code: string) => api.post("/api/findings-table/pick", { code }));
  const [progress, setProgress] = useState<string | null>(null);
  const stopped = useRef(true);
  useEffect(() => () => { stopped.current = true; }, []);
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  if (!data.length) return <Empty title="No papers yet">{topic ? "Press Find papers, or link papers to this topic under Evidence." : "Add papers first."}</Empty>;
  const missing = data.filter((r) => !r.abstract).map((r) => r.code);
  const getAbstracts = () => lookUp.run(missing).then((r) => setNote([
    `Found ${r.found} ${r.found === 1 ? "abstract" : "abstracts"}, ${r.not_found} not found.`,
    r.later ? `${r.later} not looked up yet: press the button again.` : "", ...r.failed].filter(Boolean).join(" ")), () => {});
  const blanks = data.filter((r) => r.for_model).map((r) => r.code);
  const fillBlanks = async () => {
    stopped.current = false;
    try {
      for (const [i, code] of blanks.entries()) {
        if (stopped.current) break;
        setProgress(`Reading ${i + 1} of ${blanks.length}…`);
        await pick.run(code);
      }
    } catch { /* the reason is shown as a red message */ }
    stopped.current = true;
    setProgress(null);
  };
  return (
    <>
      <div className="row between wrap" style={{ marginBottom: 14 }}>
        <span className="muted small">Text marked “From the abstract” is picked by a computer and can be wrong. Check it against the paper before you use it.</span>
        <div className="row wrap">
        {progress ? <><span className="small" aria-live="polite">{progress}</span><button className="btn btn-sm" onClick={() => { stopped.current = true; setProgress("Stopping after this paper…"); }}>Stop</button></>
          : model?.state === "ready" && blanks.length > 0 && <button className="btn btn-sm" title="It reads one abstract at a time, which takes some seconds each" onClick={() => void fillBlanks()}>
            Fill blanks of {blanks.length} {blanks.length === 1 ? "paper" : "papers"} with the offline model</button>}
        {missing.length > 0 && <button className="btn btn-sm" disabled={lookUp.busy} onClick={getAbstracts}>
          <Icon name="search" size={14} />{lookUp.busy ? "Looking…" : `Get ${missing.length} missing ${missing.length === 1 ? "abstract" : "abstracts"}`}</button>}
        </div>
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
                    ? <><div className="clamp">{r[k]}</div>{FROM[r[`${k}_from`] ?? "saved"] && <div className="tiny muted">{FROM[r[`${k}_from`] ?? "saved"]}</div>}</>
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
  // A box starts with your own saved words. The abstract's sentences are only offered: Tab takes one.
  const own = (k: "aim" | "method" | "findings") => (row[`${k}_from`] === "saved" ? row[k] ?? "" : "");
  const [f, setF] = useState({ aim: own("aim"), method: own("method"), findings: own("findings") });
  const save = useAction((b: object) => api.patch(`/api/papers/${row.code}`, b), `Saved ${row.code}`);
  // Only what the student changed is saved, so the abstract's sentences never turn into notes by accident.
  const changed = Object.fromEntries(PARTS.filter(([k]) => f[k] !== own(k)).map(([k]) => [k === "findings" ? "key_findings" : k, f[k].trim() || null]));
  return (
    <Modal wide title={row.title} subtitle="Write it in your own words, or press Tab to take the suggestion. An empty box is not saved." onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!Object.keys(changed).length || save.busy} onClick={() => save.run(changed).then(onClose, () => {})}>Save</button>
      </>}>
      <div className="stack">
        {PARTS.map(([k, label]) => (
          <Field key={k} label={label} hint={FROM[row[`${k}_from`] ?? "saved"] || undefined}>
            <Suggested value={f[k]} onChange={(v) => setF({ ...f, [k]: v })} suggestion={row[`${k}_from`] === "saved" ? null : row[k]} />
          </Field>
        ))}
        {row.abstract && <details className="small"><summary className="muted">Abstract</summary><p>{row.abstract}</p></details>}
      </div>
    </Modal>
  );
}
