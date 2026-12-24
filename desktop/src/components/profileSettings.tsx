import { useRef, useState } from "react";
import { api } from "../api/client";
import type { Profile, SetupInfo } from "../api/types";
import { Field, Modal, Section } from "./ui";
import { useAction, useData } from "../lib/hooks";

/** Settings > Profile: who you are and where you study. The field is fixed once the app is set up. */
export function ProfileSettings() {
  const prof = useData<Profile>(["profile"], "/api/profile");
  const setup = useData<SetupInfo>(["setup"], "/api/setup");
  if (!prof.data || !setup.data) return null;
  return <ProfileForm p={prof.data} info={setup.data} />;
}

function ProfileForm({ p, info }: { p: Profile; info: SetupInfo }) {
  const [f, setF] = useState({
    student: p.student, degree: p.degree, programme: p.programme, university: p.university, department: p.department,
    supervisor: p.supervisor, country: p.country, currency: p.currency, region_label: p.region_label, finish_by: p.finish_by,
    regions: p.regions.join("\n"), skills: p.skills, goal: p.goal,
  });
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const finish = useRef<HTMLInputElement>(null);            // a half-typed month has no value: say so, do not save it as "no date"
  const save = useAction((value: object) => api.put("/api/profile", { value }), "Profile saved");
  const field = info.packs.find((x) => x.key === p.field_pack);
  return (
    <Section title="Profile" aside="who you are and where you study">
      <div className="card stack">
        <div className="form-grid">
          <Field label="Your name"><input type="text" value={f.student} onChange={set("student")} /></Field>
          <Field label="Degree"><select value={f.degree} onChange={set("degree")}><option value="">Choose…</option>{info.degrees.map((d) => <option key={d}>{d}</option>)}</select></Field>
          <Field label={p.plain ? "Your subject" : "Programme"}><input type="text" value={f.programme} onChange={set("programme")} /></Field>
          <Field label="University"><input type="text" value={f.university} onChange={set("university")} /></Field>
          <Field label="Department"><input type="text" value={f.department} onChange={set("department")} /></Field>
          <Field label="Supervisor"><input type="text" value={f.supervisor} onChange={set("supervisor")} /></Field>
          <Field label="When must you finish?" hint="Each topic's duration is checked against it. Leave it empty if you are not sure yet.">
            <input ref={finish} type="month" value={f.finish_by} onChange={set("finish_by")} /></Field>
          <Field label="Where you want to go next"><input type="text" value={f.goal} onChange={set("goal")} /></Field>
          <Field label="What can you already use?" hint="Skills, data, archives, people" full>
            <textarea rows={3} value={f.skills} onChange={set("skills")} /></Field>
          <Field label="Country">
            <select value={f.country} onChange={set("country")}>{info.countries.map((c) => <option key={c.code} value={c.code}>{c.name}</option>)}</select></Field>
          <Field label="Currency" hint="Changing it does not convert amounts already entered"><input type="text" value={f.currency} onChange={set("currency")} /></Field>
          <Field label="Name for regions"><input type="text" value={f.region_label} onChange={set("region_label")} /></Field>
          <FieldChoice p={p} info={info} current={(p.plain && p.programme) || (field?.label ?? p.field_pack)} />
          <Field label={`${f.region_label || "Region"}s`} full hint={`One per line${p.plain ? "" : "; used for where studies were done on the evidence map"}`}>
            <textarea rows={4} value={f.regions} onChange={set("regions")} /></Field>
        </div>
        <div className="small muted">Criteria labels and gate wording were written from your profile at setup; edit them under Criteria
          and Feasibility gate below if your supervisor or university changes.</div>
        <div><button className="btn btn-primary" disabled={save.busy}
          onClick={() => finish.current?.reportValidity() && save.run({ ...f, regions: f.regions.split("\n").map((r) => r.trim()).filter(Boolean) }).catch(() => {})}>Save profile</button></div>
      </div>
    </Section>
  );
}

/** The field can change only while no work is built on it (no topics, nothing checked). */
function FieldChoice({ p, info, current }: { p: Profile; info: SetupInfo; current: string }) {
  const blockers = p.field_change_blockers ?? [];
  const [pick, setPick] = useState(p.field_pack);
  const [confirm, setConfirm] = useState(false);
  const change = useAction((field_pack: string) => api.post("/api/profile/field", { field_pack }), "Field changed");
  const target = info.packs.find((x) => x.key === pick);
  if (blockers.length) {
    return (
      <Field label="Field" hint={`Fixed now: ${blockers.join("; ")}. A different field needs a new database.`}>
        <input type="text" value={current} disabled /></Field>
    );
  }
  return (
    <Field label="Field" hint={`You can still change it: nothing has been built on ${p.plain ? "it" : "the map or lenses"} yet.`}>
      <div className="row" style={{ gap: 8 }}>
        <select value={pick} onChange={(e) => setPick(e.target.value)} style={{ flex: 1 }}>
          {info.packs.map((x) => <option key={x.key} value={x.key}>{x.label}</option>)}
        </select>
        <button className="btn" disabled={pick === p.field_pack} onClick={() => setConfirm(true)}>Change</button>
      </div>
      {confirm && target && (
        <Modal title={`Change the field to ${target.label}?`} onClose={() => setConfirm(false)}
          subtitle={p.plain || target.map_title === null
            ? `${target.map_title === null ? "This field has no topic map or lenses: the ones you have now are taken away." : "This field adds a topic map and lenses."} Papers, searches and settings stay. The wording of the criteria, checks and plan follows the new field.${target.map_title === null ? " Write your subject in the profile afterwards." : ""} What is replaced is kept in History.`
            : "The topic map and the lens items are replaced with this field's. Papers, searches, settings and scoring rules stay. The old map and lens items are kept in History."}
          actions={<>
            <button className="btn btn-ghost" onClick={() => setConfirm(false)}>Cancel</button>
            <button className="btn btn-primary" disabled={change.busy}
              onClick={() => change.run(pick).then(() => setConfirm(false), () => {})}>Change field</button>
          </>}>
          <div className="small">{target.intro}</div>
          <div className="small muted" style={{ marginTop: 8 }}>{target.map_title && `New map: ${target.map_title}. `}Restart the Claude app afterwards so that Claude sees the new {target.map_title ? "map" : "field"}.</div>
        </Modal>
      )}
    </Field>
  );
}
