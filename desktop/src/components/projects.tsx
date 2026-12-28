import { useState } from "react";
import { api } from "../api/client";
import { useAction, useData } from "../lib/hooks";
import { Badge, Field, Modal, Section } from "./ui";

export interface Projects { open: string; next: string; projects: { id: string; name: string; open: boolean }[] }

export const useProjects = () => useData<Projects>(["projects"], "/api/projects");

/** Several projects, each with its own data and subject. Opening another one restarts the app. */
export function ProjectsSettings() {
  const { data } = useProjects();
  const [naming, setNaming] = useState<{ id: string | null; name: string } | null>(null);          // id null: a new project
  const change = useAction((b: object) => api.post<Projects>("/api/projects", b));
  if (!data) return null;
  const restart = () => void window.studio?.restart?.();
  const save = () => naming && change.run(naming.id === null ? { action: "create", name: naming.name }
    : { action: "rename", id: naming.id, name: naming.name }).then(() => setNaming(null)).catch(() => {});
  return (
    <Section title="Projects">
      <div className="card stack">
        <ul className="help-list small muted">
          <li>Each project has its own topics, papers, settings, backups and subject.</li>
          <li>Opening another project restarts the app.</li>
          <li>Claude works on the project that was open when Claude started.</li>
        </ul>
        {data.projects.map((p) => (
          <div className="row between wrap" key={p.id}>
            <span className="row">{p.name}{p.open && <Badge tone="tone-ok">Open now</Badge>}
              {!p.open && p.id === data.next && <Badge tone="tone-warn">Opens after a restart</Badge>}</span>
            <span className="row">
              <button className="btn btn-sm btn-ghost" onClick={() => setNaming({ id: p.id, name: p.name })}>Rename</button>
              {!p.open && <button className="btn btn-sm" disabled={change.busy}
                onClick={() => change.run({ action: "open", id: p.id }).then(restart).catch(() => {})}>Open</button>}
            </span>
          </div>
        ))}
        {data.next !== data.open && (
          <div className="callout small row between wrap">
            <span>Another project opens when the app starts again.</span>
            {window.studio?.restart ? <button className="btn btn-sm" onClick={restart}>Restart now</button> : <span>Close the app and open it again.</span>}
          </div>
        )}
        <div><button className="btn" onClick={() => setNaming({ id: null, name: "" })}>New project</button></div>
      </div>
      {naming && (
        <Modal title={naming.id === null ? "New project" : "Rename the project"} onClose={() => setNaming(null)}
          actions={<><button className="btn" onClick={() => setNaming(null)}>Cancel</button>
            <button className="btn btn-primary" disabled={change.busy || !naming.name.trim()} onClick={save}>Save</button></>}>
          <Field label="Name" hint="For example its subject. A new project starts empty, with its own setup." full>
            <input type="text" maxLength={60} value={naming.name} onChange={(e) => setNaming({ ...naming, name: e.target.value })} />
          </Field>
        </Modal>
      )}
    </Section>
  );
}
