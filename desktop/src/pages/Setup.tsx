import { useState, type FormEvent, type ReactNode } from "react";
import { api } from "../api/client";
import type { SetupInfo } from "../api/types";
import { ErrorBox, Field, Loading } from "../components/ui";
import { BrandMark } from "../components/Icon";
import { useAction } from "../lib/hooks";
import { productName as APP_NAME } from "../../package.json";

/** First run for a new student: five questions on one screen. Everything else (the topic map, the lenses, the
 * scoring rules) is built from the answers, and the rest of the profile can wait in Settings. */
export function SetupPage({ info }: { info: SetupInfo | undefined }) {
  if (!info) return <div className="setup"><div className="page"><Loading what={`Opening ${APP_NAME}`} /></div></div>;
  return <SetupForm info={info} />;
}

const DEGREES = ["Bachelor's", "Master's", "PhD"];
// Subjects with no topic map or method check of their own: the student writes each topic in their own words.
const SUBJECTS = ["Agriculture", "Anthropology", "Architecture", "Art and design", "Business and management", "Chemistry", "Civil engineering",
  "Communication and media", "Computer science", "Economics", "Education", "Electrical engineering", "English language and literature",
  "Environmental science", "Finance and accounting", "Geography", "History", "International relations", "Islamic studies", "Law", "Linguistics",
  "Mathematics", "Mathematics education", "Mechanical engineering", "Medicine (clinical)", "Nursing", "Pharmacy", "Philosophy", "Physics",
  "Political science", "Psychology", "Public administration", "Social work", "Sociology", "Statistics", "Urdu language and literature"];          // Settings also lists the names used before

function SetupForm({ info }: { info: SetupInfo }) {
  const [f, setF] = useState({ field_pack: "", programme: "", degree: "", country: "", finish_by: "", skills: "" });
  const [unsure, setUnsure] = useState(false);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const pack = info.packs.find((p) => p.key === f.field_pack);
  const other = pack?.map_title === null;                   // a subject with no topic map: picked from the list, or named
  const general = info.packs.find((p) => p.map_title === null);
  const [subject, setSubject] = useState("");               // the list's value: a field's key, "subject:<name>" or "other"
  const choose = (v: string) => {
    setSubject(v);
    const named = v.startsWith("subject:");
    setF({ ...f, field_pack: named || v === "other" ? general?.key ?? "" : v, programme: named ? v.slice(8) : "" });
  };
  const save = useAction((b: object) => api.post("/api/setup", b), `${APP_NAME} is set up`);
  const missing = [(!pack || (other && !f.programme.trim())) && "your subject", !f.degree && "your degree", !f.country && "your country"]
    .filter(Boolean);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const sub = info.subnational[f.country];
    save.run({ profile: { ...f, programme: other ? f.programme : "", ...(sub && { region_label: sub.label, regions: sub.regions }) } })
      .catch(() => {});
  };

  return (
    <div className="setup">
      <div className="water" aria-hidden="true"><span /><span /><span /></div>
      <div className="setup-shell">
        <header className="setup-intro">
          <div className="row" style={{ gap: 12 }}><BrandMark /><span className="brand-name">{APP_NAME}</span></div>
          <h1 className="title">Five questions, then you start</h1>
          <p className="subtitle">{APP_NAME} keeps the papers you find, checks each topic idea, and ranks your topics openly.
            Your name, supervisor, budget and the rest can wait in Settings. You can change every answer there, but the
            subject only until you start work on it.</p>
        </header>

        <form className="setup-card card" onSubmit={submit}>
          <Question n={1} title="What is your subject?">
            <select aria-label="Your subject" value={subject} onChange={(e) => choose(e.target.value)}>
              <option value="">Choose your subject…</option>
              <optgroup label="With a topic map and a method check">
                {info.packs.filter((p) => p.map_title !== null).map((p) => <option key={p.key} value={p.key}>{p.label}</option>)}
              </optgroup>
              {general && (
                <optgroup label="Other subjects">
                  {SUBJECTS.map((x) => <option key={x} value={`subject:${x}`}>{x}</option>)}
                  <option value="other">Another subject (type its name)</option>
                </optgroup>
              )}
            </select>
            {pack && <p className="small muted" style={{ margin: "8px 0 0" }}>{other ? pack.intro : pack.covers}</p>}
            {subject === "other" && <Field label="Which subject?">
              <input type="text" value={f.programme} onChange={set("programme")} placeholder="For example Development studies" /></Field>}
          </Question>

          <Question n={2} title="Which degree is the thesis for?">
            <div className="row wrap">
              {DEGREES.map((d) => (
                <label key={d} className="check panel">
                  <input type="radio" name="degree" value={d} checked={f.degree === d} onChange={set("degree")} />{d}
                </label>
              ))}
            </div>
          </Question>

          <Question n={3} title="Which country do you study in?" id="setup-country">
            <select id="setup-country" value={f.country} onChange={set("country")}>
              <option value="">Choose…</option>
              {info.countries.map((c) => <option key={c.code} value={c.code}>{c.name}</option>)}
            </select>
          </Question>

          <Question n={4} title="When must you finish?" id="setup-finish"
            hint="The month is enough. Without it, the app does not check whether a topic fits the time you have.">
            <div className="row wrap">
              <input id="setup-finish" type="month" value={f.finish_by} disabled={unsure} onChange={set("finish_by")}
                min={new Date().toISOString().slice(0, 7)} aria-describedby="setup-finish-hint" />
              <label className="check"><input type="checkbox" checked={unsure}
                onChange={(e) => { setUnsure(e.target.checked); setF({ ...f, finish_by: "" }); }} />Not sure yet</label>
            </div>
          </Question>

          <Question n={5} title="What can you already use?" id="setup-skills"
            hint="Skills, data, archives, people. If you leave it empty, nothing checks whether a topic builds on what you have.">
            <textarea id="setup-skills" rows={3} value={f.skills} onChange={set("skills")} aria-describedby="setup-skills-hint" />
          </Question>

          {save.error && <ErrorBox error={save.error} />}
          <div className="setup-actions">
            <span className="small muted" role="status">{missing.length > 0 && `Still needed: ${missing.join(", ")}.`}</span>
            <span className="spacer" />
            <button type="submit" className="btn btn-primary" disabled={missing.length > 0 || save.busy}>{save.busy ? "Setting up…" : "Start"}</button>
          </div>
        </form>
      </div>
    </div>
  );
}

/** One numbered question. id is its control, when it has only one, so that its title is the label. */
function Question({ n, title, id, hint, children }: { n: number; title: string; id?: string; hint?: string; children: ReactNode }) {
  return (
    <fieldset className="setup-question">
      <legend><span className="setup-number" aria-hidden="true">{n}</span>{id ? <label htmlFor={id}>{title}</label> : title}</legend>
      {children}
      {hint && <div className="small muted" id={`${id}-hint`}>{hint}</div>}
    </fieldset>
  );
}
