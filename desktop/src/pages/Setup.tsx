import { useMemo, useState } from "react";
import { api } from "../api/client";
import type { SetupInfo } from "../api/types";
import { ErrorBox, Field, Loading } from "../components/ui";
import { BrandMark } from "../components/Icon";
import { useAction } from "../lib/hooks";

/** First run for a new student: who you are, where you study, and your field. Everything else (the topic map,
 * the lenses, the scoring rules) is built from these answers. */
export function SetupPage({ info }: { info: SetupInfo | undefined }) {
  if (!info) return <div className="page"><Loading what="Opening Prevalens" /></div>;
  return <SetupForm info={info} />;
}

function SetupForm({ info }: { info: SetupInfo }) {
  const [f, setF] = useState({
    student: "", degree: "M.Phil", programme: "", university: "", department: "", supervisor: "", country: "",
    currency: "", field_pack: "", skills: "", goal: "", region_label: "Region", regions: "",
  });
  const [budget, setBudget] = useState("");
  const [email, setEmail] = useState("");
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const countries = useMemo(() => info.countries, [info.countries]);
  const chooseCountry = (code: string) => {
    const c = countries.find((x) => x.code === code);
    const sub = info.subnational[code];
    setF({ ...f, country: code, currency: c?.currency ?? "", region_label: sub?.label ?? "Region",
      regions: sub ? sub.regions.join("\n") : "" });
  };
  const save = useAction((b: object) => api.post("/api/setup", b), "Prevalens is set up");
  const ready = f.student.trim() && f.country && f.field_pack;
  const submit = () => save.run({
    profile: { ...f, regions: f.regions.split("\n").map((r) => r.trim()).filter(Boolean) },
    budget: budget === "" ? null : Number(budget), openalex_email: email || null,
  }).catch(() => {});
  return (
    <div className="setup">
      <div className="water" aria-hidden="true"><span /><span /><span /></div>
      <div className="page" style={{ maxWidth: 920, margin: "0 auto" }}>
        <div className="row" style={{ gap: 12, marginBottom: 8 }}><BrandMark /><span className="brand-name">Prevalens</span></div>
        <h1 className="title">Set up Prevalens for your thesis</h1>
        <p className="subtitle">Prevalens helps you choose a thesis topic you can defend: it keeps the papers you find, checks each
          idea against the evidence, the method and the budget, and ranks your topics openly. Tell it who you are, where you
          study and which field you work in. You can change everything except the field later, in Settings.</p>

        <section className="card stack" style={{ marginTop: 22 }}>
          <div className="kicker">1 · About you</div>
          <div className="form-grid">
            <Field label="Your name"><input type="text" value={f.student} onChange={set("student")} /></Field>
            <Field label="Degree"><select value={f.degree} onChange={set("degree")}>{info.degrees.map((d) => <option key={d}>{d}</option>)}</select></Field>
            <Field label="Programme" hint="For example MS Microbiology or M.Phil Zoology"><input type="text" value={f.programme} onChange={set("programme")} /></Field>
            <Field label="University"><input type="text" value={f.university} onChange={set("university")} /></Field>
            <Field label="Department"><input type="text" value={f.department} onChange={set("department")} /></Field>
            <Field label="Supervisor" hint="Leave blank if not assigned yet"><input type="text" value={f.supervisor} onChange={set("supervisor")} /></Field>
            <Field label="Your particular skills" hint="Used in the 'uses your skills' criterion, e.g. GIS, bioinformatics, field surveys">
              <input type="text" value={f.skills} onChange={set("skills")} /></Field>
            <Field label="Where you want to go next" hint="e.g. a PhD abroad, a job in industry"><input type="text" value={f.goal} onChange={set("goal")} /></Field>
          </div>
        </section>

        <section className="card stack" style={{ marginTop: 16 }}>
          <div className="kicker">2 · Where you study</div>
          <div className="form-grid">
            <Field label="Country" hint="Sets the currency, the 'research from your country' counts and the wording of the rules">
              <select value={f.country} onChange={(e) => chooseCountry(e.target.value)}>
                <option value="">Choose…</option>
                {countries.map((c) => <option key={c.code} value={c.code}>{c.name}</option>)}
              </select></Field>
            <Field label="Currency" hint="All costs are entered in this currency"><input type="text" value={f.currency} onChange={set("currency")} /></Field>
            <Field label="Thesis budget" hint="Optional: the most the research can cost. A topic passes the budget check when its high estimate fits.">
              <input type="number" value={budget} onChange={(e) => setBudget(e.target.value)} /></Field>
            <Field label="Name for regions" hint="Province, state, district or region"><input type="text" value={f.region_label} onChange={set("region_label")} /></Field>
            <Field label={`Your country's ${f.region_label.toLowerCase() || "region"}s`} full
              hint="One per line. Used to map where studies were done; leave empty to type them freely.">
              <textarea rows={4} value={f.regions} onChange={set("regions")} /></Field>
          </div>
        </section>

        <section className="stack" style={{ marginTop: 16 }}>
          <div className="kicker">3 · Your field</div>
          <p className="small muted" style={{ margin: 0 }}>The field gives you a topic map to check cell by cell and seven lenses worded for
            your subject, each with starter items to verify. Everything else works the same for every field.</p>
          <div className="grid grid-2">
            {info.packs.map((p) => (
              <button key={p.key} type="button" className={`card pack-card ${f.field_pack === p.key ? "selected" : ""}`}
                onClick={() => setF({ ...f, field_pack: p.key })} style={{ textAlign: "left", cursor: "pointer" }}>
                <div className="serif" style={{ fontSize: 19 }}>{p.label}</div>
                <div className="small muted" style={{ marginTop: 4 }}>{p.covers}</div>
                <div className="small" style={{ marginTop: 8 }}>{p.intro}</div>
                <div className="tiny muted" style={{ marginTop: 8 }}>Map: {p.map_title}</div>
              </button>
            ))}
          </div>
        </section>

        <section className="card stack" style={{ marginTop: 16 }}>
          <div className="kicker">4 · Contact email (optional)</div>
          <Field label="Contact email" hint="Optional: OpenAlex and Crossref answer faster when searches carry a contact email; it is sent only to them. Leave blank to skip.">
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        </section>

        {save.error && <div style={{ marginTop: 14 }}><ErrorBox error={save.error} /></div>}
        <div className="row" style={{ marginTop: 18, marginBottom: 40 }}>
          <button className="btn btn-primary" disabled={!ready || save.busy} onClick={submit}>Set up Prevalens</button>
          {!ready && <span className="small muted">Needs your name, country and field.</span>}
        </div>
      </div>
    </div>
  );
}
