import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { Meeting, Paper } from "../api/types";
import { Empty, Field, Loading, Modal, PageHeader, Section } from "../components/ui";
import { Icon } from "../components/Icon";
import { AddPaperModal } from "../components/papers";
import { date } from "../lib/format";
import { useAction, useData } from "../lib/hooks";
import { useProfile } from "../lib/profile";

export function SupervisorPage() {
  const meetings = useData<Meeting[]>(["meetings"], "/api/meetings");
  const pubs = useData<Paper[]>(["papers", "supervisor"], "/api/papers?tag=supervisor&limit=200");
  const [modal, setModal] = useState<null | "meeting" | "pub">(null);
  const [editing, setEditing] = useState<Meeting | null>(null);
  const nav = useNavigate();
  const profile = useProfile();
  return (
    <div className="page">
      <PageHeader kicker="Records · Supervisor" title={profile?.supervisor || "Your supervisor"}
        subtitle={`${[profile?.department, profile?.university].filter(Boolean).join(", ")}${profile?.department || profile?.university ? ". " : ""}Meeting notes, and your supervisor's publications for judging supervisor fit.${profile?.supervisor ? "" : " Add the name in Settings > Profile."}`} />
      <div className="split">
        <Section title="Meetings" aside={`${meetings.data?.length ?? 0}`}
          actions={<button className="btn btn-sm btn-primary" onClick={() => setModal("meeting")}><Icon name="plus" size={14} />Add meeting notes</button>}>
          {meetings.isLoading ? <Loading /> : !meetings.data?.length ? <Empty title="No meetings recorded" /> : (
            <div className="stack">
              {meetings.data.map((m) => (
                <div key={m.id} className="card">
                  <div className="row between"><h3 className="card-title">{m.title}</h3>
                    <span className="row"><span className="muted small">{date(m.held_on)}</span>
                      <button className="btn btn-sm btn-ghost" title="Edit" onClick={() => setEditing(m)}><Icon name="edit" size={14} /></button></span></div>
                  {m.attendees && <div className="small muted">{m.attendees}</div>}
                  {m.notes && <p className="prose small">{m.notes}</p>}
                  {m.action_items && <div className="panel small"><div className="strong">Action items</div><div className="prose">{m.action_items}</div></div>}
                </div>
              ))}
            </div>
          )}
        </Section>
        <Section title="Their publications" aside={`${pubs.data?.length ?? 0}`}
          actions={<button className="btn btn-sm" onClick={() => setModal("pub")}><Icon name="plus" size={14} />Add</button>}>
          {pubs.isLoading ? <Loading /> : !pubs.data?.length ? (
            <Empty title="None recorded">Papers tagged “supervisor” in the library appear here.</Empty>
          ) : (
            <div className="stack tight">
              {pubs.data.map((p) => (
                <div key={p.code} className="card flat clickable" onClick={() => nav(`/papers/${p.code}`)}>
                  <div className="small strong" style={{ fontWeight: 500 }}>{p.title}</div>
                  <div className="tiny muted">{[p.year, p.journal].filter(Boolean).join(" · ")}</div>
                </div>
              ))}
            </div>
          )}
        </Section>
      </div>
      {modal === "meeting" && <AddMeeting onClose={() => setModal(null)} />}
      {editing && <AddMeeting existing={editing} onClose={() => setEditing(null)} />}
      {modal === "pub" && <AddPaperModal presetTags="supervisor" onClose={() => setModal(null)} />}
    </div>
  );
}

function AddMeeting({ onClose, existing }: { onClose: () => void; existing?: Meeting }) {
  const profile = useProfile();
  const [f, setF] = useState({
    held_on: existing?.held_on ?? new Date().toISOString().slice(0, 10),
    title: existing?.title ?? `Meeting with ${profile?.supervisor || "supervisor"}`,
    attendees: existing?.attendees ?? [profile?.supervisor, profile?.student].filter(Boolean).join(", "), notes: existing?.notes ?? "", action_items: existing?.action_items ?? "",
  });
  const save = useAction((b: object) => (existing ? api.patch(`/api/meetings/${existing.id}`, b) : api.post("/api/meetings", b)), "Meeting saved");
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  return (
    <Modal wide title="Meeting notes" onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!f.title.trim() || save.busy} onClick={() => save.run(f).then(onClose, () => {})}>Save</button>
      </>}>
      <div className="form-grid">
        <Field label="Date"><input type="date" value={f.held_on} onChange={set("held_on")} /></Field>
        <Field label="Title"><input type="text" value={f.title} onChange={set("title")} /></Field>
        <Field label="Attendees" full><input type="text" value={f.attendees} onChange={set("attendees")} /></Field>
        <Field label="Notes" full><textarea value={f.notes} onChange={set("notes")} style={{ minHeight: 140 }} /></Field>
        <Field label="Action items" full><textarea value={f.action_items} onChange={set("action_items")} /></Field>
      </div>
    </Modal>
  );
}
