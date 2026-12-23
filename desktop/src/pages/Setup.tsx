import { useMemo, useState } from "react";
import { api } from "../api/client";
import type { SetupInfo } from "../api/types";
import { ErrorBox, Field, Loading } from "../components/ui";
import { BrandMark, Icon } from "../components/Icon";
import { useAction } from "../lib/hooks";
import { productName as APP_NAME } from "../../package.json";

/** First run for a new student, in four short steps: who you are, where you study, your field, and an
 * optional contact email. Everything else (the topic map, the lenses, the scoring rules) is built from these. */
export function SetupPage({ info }: { info: SetupInfo | undefined }) {
  if (!info) return <div className="setup"><div className="page"><Loading what={`Opening ${APP_NAME}`} /></div></div>;
  return <SetupForm info={info} />;
}

const STEPS = [
  { title: "About you", note: "Your name, degree and supervisor" },
  { title: "Where you study", note: "Country, currency and budget" },
  { title: "Your field", note: "The subject you study" },
  { title: "Last step", note: "A contact email, then a summary" },
];

function SetupForm({ info }: { info: SetupInfo }) {
  const [f, setF] = useState({
    student: "", degree: "", programme: "", university: "", department: "", supervisor: "", country: "",
    currency: "", field_pack: "", skills: "", goal: "", region_label: "Region", regions: "",
  });
  const [budget, setBudget] = useState("");
  const [email, setEmail] = useState("");
  const [step, setStep] = useState(0);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const countries = useMemo(() => info.countries, [info.countries]);
  const country = countries.find((c) => c.code === f.country);
  const pack = info.packs.find((p) => p.key === f.field_pack);
  const chooseCountry = (code: string) => {
    const c = countries.find((x) => x.code === code);
    const sub = info.subnational[code];
    setF({ ...f, country: code, currency: c?.currency ?? "", region_label: sub?.label ?? "Region",
      regions: sub ? sub.regions.join("\n") : "" });
  };
  const save = useAction((b: object) => api.post("/api/setup", b), `${APP_NAME} is set up`);
  const done = [!!f.student.trim(), !!f.country, !!f.field_pack, true];
  const missing = ["your name", "your country", "your field", ""][step];
  const ready = done.every(Boolean);
  const submit = () => save.run({
    profile: { ...f, regions: f.regions.split("\n").map((r) => r.trim()).filter(Boolean) },
    budget: budget === "" ? null : Number(budget), openalex_email: email.trim() || null,
  }).catch(() => {});
  const next = () => (step < STEPS.length - 1 ? setStep(step + 1) : submit());

  return (
    <div className="setup">
      <div className="water" aria-hidden="true"><span /><span /><span /></div>
      <div className="setup-shell">
        <aside className="setup-intro">
          <div className="row" style={{ gap: 12 }}><BrandMark /><span className="brand-name">{APP_NAME}</span></div>
          <h1 className="title">Set up {APP_NAME} for your thesis</h1>
          <p className="subtitle">It keeps the papers you find, checks each topic idea against the evidence, the method
            and the budget, and ranks your topics openly. Four short steps; you can change everything except the field
            later in Settings.</p>
          <ol className="setup-steps">
            {STEPS.map((s, i) => (
              <li key={s.title} className={i === step ? "current" : done[i] && i < step ? "done" : ""}>
                <button type="button" onClick={() => setStep(i)} disabled={i > step && !done.slice(0, i).every(Boolean)}>
                  <span className="setup-step-mark">{done[i] && i < step ? <Icon name="check" size={13} /> : i + 1}</span>
                  <span><span className="strong">{s.title}</span><span className="tiny muted">{s.note}</span></span>
                </button>
              </li>
            ))}
          </ol>
        </aside>

        <main className="setup-card card" key={step}
          onKeyDown={(e) => { if (e.key === "Enter" && (e.target as HTMLElement).tagName === "INPUT" && done[step]) next(); }}>
          <div className="kicker">Step {step + 1} of {STEPS.length}</div>
          <h2 className="setup-heading">{STEPS[step].title}</h2>

          {step === 0 && (
            <div className="form-grid">
              <Field label="Your name *" full><input type="text" autoFocus value={f.student} onChange={set("student")} /></Field>
              <Field label="Degree"><select value={f.degree} onChange={set("degree")}><option value="">Choose…</option>{info.degrees.map((d) => <option key={d}>{d}</option>)}</select></Field>
              <Field label="Programme" hint="e.g. MS Microbiology, MA History"><input type="text" value={f.programme} onChange={set("programme")} /></Field>
              <Field label="University"><input type="text" value={f.university} onChange={set("university")} /></Field>
              <Field label="Department"><input type="text" value={f.department} onChange={set("department")} /></Field>
              <Field label="Supervisor" hint="Leave blank if not assigned yet" full><input type="text" value={f.supervisor} onChange={set("supervisor")} /></Field>
              <Field label="Your particular skills" hint="e.g. GIS, programming, field surveys"><input type="text" value={f.skills} onChange={set("skills")} /></Field>
              <Field label="Where you want to go next" hint="e.g. a PhD abroad, a job in industry"><input type="text" value={f.goal} onChange={set("goal")} /></Field>
            </div>
          )}

          {step === 1 && (
            <div className="form-grid">
              <Field label="Country *" hint="Sets the currency, the regions and the wording of the feasibility checks" full>
                <select value={f.country} autoFocus onChange={(e) => chooseCountry(e.target.value)}>
                  <option value="">Choose…</option>
                  {countries.map((c) => <option key={c.code} value={c.code}>{c.name}</option>)}
                </select></Field>
              <Field label="Currency" hint="Every cost is entered in this currency"><input type="text" value={f.currency} onChange={set("currency")} /></Field>
              <Field label={`Thesis budget${f.currency ? ` (${f.currency})` : ""}`} hint="Optional: the most the research can cost">
                <input type="number" min={0} value={budget} onChange={(e) => setBudget(e.target.value)} /></Field>
              <Field label="Name for regions" hint="Province, state, county or district"><input type="text" value={f.region_label} onChange={set("region_label")} /></Field>
              <div />
              <Field label={`Your country's ${f.region_label.toLowerCase() || "region"}s`} full
                hint="One per line. Leave empty to type them freely.">
                <textarea rows={4} value={f.regions} onChange={set("regions")} /></Field>
            </div>
          )}

          {step === 2 && (
            <div className="stack">
              <p className="small muted" style={{ margin: 0 }}>Most fields give you a topic map to check cell by cell, and seven lenses
                worded for your subject, each with starter items to verify. "Another subject" works without them. The field is fixed once work starts.</p>
              <div className="setup-packs">
                {info.packs.map((p) => (
                  <button key={p.key} type="button" className={`card pack-card ${f.field_pack === p.key ? "selected" : ""}`}
                    onClick={() => setF({ ...f, field_pack: p.key })} aria-pressed={f.field_pack === p.key}>
                    <span className="row between"><span className="pack-title">{p.label}</span>
                      {f.field_pack === p.key && <span className="pack-tick"><Icon name="check" size={13} /></span>}</span>
                    <span className="small muted">{p.covers}</span>
                    <span className="small">{p.intro}</span>
                    {p.map_title && <span className="tiny muted">Map: {p.map_title}</span>}
                  </button>
                ))}
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="stack">
              <Field label="Contact email (optional)"
                hint="OpenAlex and Crossref answer faster when searches carry a contact email; it is sent only to them. Leave blank to skip.">
                <input type="email" autoFocus value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
              <div className="setup-summary">
                <div className="kicker">Your setup</div>
                <dl>
                  <dt>Name</dt><dd>{f.student || "—"}{f.degree ? `, ${f.degree}` : ""}</dd>
                  <dt>Studying</dt><dd>{[f.programme, f.university].filter(Boolean).join(", ") || "—"}</dd>
                  <dt>Supervisor</dt><dd>{f.supervisor || "not assigned yet"}</dd>
                  <dt>Country</dt><dd>{country?.name ?? "—"}{f.currency ? ` · ${f.currency}` : ""}</dd>
                  <dt>Budget</dt><dd>{budget ? `${f.currency} ${Number(budget).toLocaleString("en-US")}`.trim() : "not set"}</dd>
                  <dt>Field</dt><dd>{pack?.label ?? "—"}</dd>
                </dl>
              </div>
            </div>
          )}

          {save.error && <div style={{ marginTop: 14 }}><ErrorBox error={save.error} /></div>}
          <div className="setup-actions">
            {step > 0 && <button className="btn btn-ghost" onClick={() => setStep(step - 1)}><Icon name="back" size={15} />Back</button>}
            <span className="spacer" />
            {!done[step] && <span className="small muted">Needs {missing}.</span>}
            {step < STEPS.length - 1
              ? <button className="btn btn-primary" disabled={!done[step]} onClick={next}>Continue<Icon name="expand" size={14} /></button>
              : <button className="btn btn-primary" disabled={!ready || save.busy} onClick={submit}>{save.busy ? "Setting up…" : `Set up ${APP_NAME}`}</button>}
          </div>
        </main>
      </div>
    </div>
  );
}
