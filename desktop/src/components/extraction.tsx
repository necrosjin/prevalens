// A paper's structured extraction and its critical appraisal (risk of bias).
import { useState } from "react";
import { api } from "../api/client";
import { Badge, Empty, ErrorBox, Field, KeyValues, Loading, Modal, Section } from "./ui";
import { Icon } from "./Icon";
import { date } from "../lib/format";
import { useAction, useData } from "../lib/hooks";
import { useVocabulary, type Vocabulary } from "./research";

type Rob = "low" | "moderate" | "high";
export interface ExtractionResponse {
  paper: string; title: string; year: number | null;
  extraction: Record<string, string | number | null> | null;
  prefill: Record<string, string>;
  derived: { proportion_pct?: number; wilson_low_pct?: number; wilson_high_pct?: number };
  warnings: string[];
  appraisal: null | {
    tool: string; overall: Rob | null; overall_source: "own" | "suggested" | null; reason: string | null;
    appraised_from: "full_text" | "abstract" | null; appraised_by: string; updated_at: string;
    answers: Record<string, string>; suggestion: { level: Rob | null; why: string };
  };
  suggested_tool: string; tool: string;
}

export const ROB: Record<Rob, { label: string; tone: string }> = {
  low: { label: "Low risk of bias", tone: "tone-ok" }, moderate: { label: "Moderate risk of bias", tone: "tone-warn" },
  high: { label: "High risk of bias", tone: "tone-bad" },
};
const ANSWER_LABEL: Record<string, string> = { yes: "Yes", no: "No", unclear: "Unclear", na: "N/A", low: "Low", high: "High", some_concerns: "Some concerns" };

export function PaperExtraction({ code }: { code: string }) {
  const vocab = useVocabulary();
  const { data, isLoading, error } = useData<ExtractionResponse>(["extraction", code], `/api/papers/${code}/extraction`);
  const [editing, setEditing] = useState(false);
  if (isLoading || vocab.isLoading) return <Loading />;
  if (error || !data || !vocab.data) return <ErrorBox error={error ?? vocab.error} />;
  const e = data.extraction;
  const v = vocab.data;
  const label = (map: Record<string, string>, k: unknown) => (typeof k === "string" ? map[k] ?? k : null);
  return (
    <>
      <Section title="Study details (extraction)"
        actions={<button className="btn btn-sm" onClick={() => setEditing(true)}><Icon name="edit" size={14} />{e ? "Edit" : "Extract"}</button>}>
        {e ? (
          <div className="card">
            <KeyValues rows={[
              ["Question", label(Object.fromEntries(Object.entries(v.design.question_types).map(([k, q]) => [k, q.label.split(":")[0]])), e.question_type)],
              ["Design", label(Object.fromEntries(Object.entries(v.design.designs).map(([k, d]) => [k, d.label])), e.design)],
              ["Where", [e.country, e.province, e.district].filter(Boolean).join(" · ") || null],
              ["Setting", label(v.study_settings, e.setting)], ["Host", e.host], ["Pathogen", e.pathogen],
              ["Sample and test", [e.sample_type, e.test].filter(Boolean).join(" · ") || null],
              ["Sampling", label(v.design.sampling, e.sampling)],
              ["Tested / positive", e.n !== null ? `${e.n}${e.n_positive !== null ? ` / ${e.n_positive}` : ""}` : null],
              ["Result", e.measure ? `${v.design.measures[e.measure as string]?.split(" (")[0]}: ${e.estimate === null ? "estimate not reported" : `${e.estimate}${isPct(e.measure) ? "%" : ""}`}${e.ci_low !== null || e.ci_high !== null ? ` (95% CI ${e.ci_low ?? "?"} to ${e.ci_high ?? "?"})` : ""}` : null],
              ["From the counts", data.derived.proportion_pct !== undefined ? `${data.derived.proportion_pct}% (Wilson 95% CI ${data.derived.wilson_low_pct} to ${data.derived.wilson_high_pct})` : null],
              ["Study period", e.period_start || e.period_end ? `${e.period_start ?? "?"}–${e.period_end ?? "?"}` : null],
              ["Risk factors", e.risk_factors], ["Limitations", e.limitations], ["Notes", e.notes],
              ["Read from", e.extracted_from === "full_text" ? "Full text" : e.extracted_from === "abstract" ? "Abstract only" : null],
            ]} />
          </div>
        ) : <Empty title="Not extracted yet">Record the design, place, host, pathogen, test and result so the paper appears on the evidence map.</Empty>}
        {data.warnings.map((w, i) => <div key={i} className="callout warn small" style={{ marginTop: 8 }}>{w}</div>)}
      </Section>
      <AppraisalSection data={data} vocab={v} />
      {editing && <ExtractionModal data={data} vocab={v} onClose={() => setEditing(false)} />}
    </>
  );
}

const PCT = ["prevalence", "cumulative_incidence", "proportion_resistant", "sensitivity_specificity", "knowledge_score"];
function isPct(m: unknown) { return typeof m === "string" && PCT.includes(m); }

const NUM = new Set(["n", "n_positive", "estimate", "ci_low", "ci_high", "period_start", "period_end"]);

function ExtractionModal({ data, vocab, onClose }: { data: ExtractionResponse; vocab: Vocabulary; onClose: () => void }) {
  const start = data.extraction ?? data.prefill;
  const keys = ["question_type", "design", "country", "province", "district", "setting", "host", "pathogen", "sample_type", "test",
    "sampling", "n", "n_positive", "measure", "estimate", "ci_low", "ci_high", "period_start", "period_end", "risk_factors",
    "limitations", "notes", "extracted_from"];
  const [f, setF] = useState<Record<string, string>>(() => Object.fromEntries(keys.map((k) => [k, start[k] === null || start[k] === undefined ? "" : String(start[k])])));
  const save = useAction((b: object) => api.put(`/api/papers/${data.paper}/extraction`, b), "Extraction saved");
  const set = (k: string) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const v = vocab.design;
  const submit = () => save.run(Object.fromEntries(keys.map((k) => [k, f[k] === "" ? "" : NUM.has(k) ? Number(f[k]) : f[k]]))).then(onClose, () => {});
  const select = (k: string, options: Record<string, string>) => (
    <select value={f[k]} onChange={set(k)}><option value="">—</option>{Object.entries(options).map(([o, l]) => <option key={o} value={o}>{l}</option>)}</select>
  );
  return (
    <Modal wide title={`Extract ${data.paper}`} subtitle={data.title} onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={save.busy} onClick={submit}>Save</button>
      </>}>
      <div className="form-grid">
        <Field label="Question type">{select("question_type", Object.fromEntries(Object.entries(v.question_types).map(([k, q]) => [k, q.label.split(":")[0]])))}</Field>
        <Field label="Design">{select("design", Object.fromEntries(Object.entries(v.designs).map(([k, d]) => [k, d.label])))}</Field>
        <Field label="Country"><input type="text" value={f.country} onChange={set("country")} placeholder="Country of the study" /></Field>
        <Field label={vocab.region_label ?? "Region"} hint={vocab.provinces.length ? `Several separated by ';'. ${vocab.provinces.join(", ")}` : "Several separated by ';'"}><input type="text" value={f.province} onChange={set("province")} /></Field>
        <Field label="District(s)"><input type="text" value={f.district} onChange={set("district")} /></Field>
        <Field label="Setting">{select("setting", vocab.study_settings)}</Field>
        <Field label="Host species" hint="Several separated by ';'"><input type="text" value={f.host} onChange={set("host")} /></Field>
        <Field label="Pathogen or disease" hint="Several separated by ';'"><input type="text" value={f.pathogen} onChange={set("pathogen")} /></Field>
        <Field label="Sample type"><input type="text" value={f.sample_type} onChange={set("sample_type")} placeholder="Serum, milk, faeces…" /></Field>
        <Field label="Test"><input type="text" value={f.test} onChange={set("test")} placeholder="RBPT, iELISA, PCR…" /></Field>
        <Field label="Sampling">{select("sampling", v.sampling)}</Field>
        <Field label="Measure">{select("measure", v.measures)}</Field>
        <Field label="Number tested"><input type="number" value={f.n} onChange={set("n")} /></Field>
        <Field label="Number positive"><input type="number" value={f.n_positive} onChange={set("n_positive")} /></Field>
        <Field label="Estimate" hint="Per cent for proportions (12.5 for 12.5%); the ratio itself for OR, RR, PR, HR"><input type="number" step="any" value={f.estimate} onChange={set("estimate")} /></Field>
        <Field label="95% CI, low"><input type="number" step="any" value={f.ci_low} onChange={set("ci_low")} /></Field>
        <Field label="95% CI, high"><input type="number" step="any" value={f.ci_high} onChange={set("ci_high")} /></Field>
        <Field label="Study period, from (year)"><input type="number" value={f.period_start} onChange={set("period_start")} /></Field>
        <Field label="Study period, to (year)"><input type="number" value={f.period_end} onChange={set("period_end")} /></Field>
        <Field label="Read from">
          <select value={f.extracted_from} onChange={set("extracted_from")}><option value="">—</option><option value="full_text">Full text</option><option value="abstract">Abstract only</option></select>
        </Field>
        <Field label="Risk factors found" full><textarea value={f.risk_factors} onChange={set("risk_factors")} style={{ minHeight: 48 }} /></Field>
        <Field label="Limitations the authors state" full><textarea value={f.limitations} onChange={set("limitations")} style={{ minHeight: 48 }} /></Field>
        <Field label="Notes" full><textarea value={f.notes} onChange={set("notes")} style={{ minHeight: 48 }} /></Field>
      </div>
    </Modal>
  );
}

function AppraisalSection({ data, vocab }: { data: ExtractionResponse; vocab: Vocabulary }) {
  const a = data.appraisal;
  const [tool, setTool] = useState(a?.tool ?? data.tool);
  const [answers, setAnswers] = useState<Record<string, string>>(a && a.tool === tool ? a.answers : {});
  const [from, setFrom] = useState<string>(a?.appraised_from ?? "");
  const [own, setOwn] = useState<string>(a?.overall_source === "own" ? a.overall ?? "" : "");
  const [reason, setReason] = useState(a?.reason ?? "");
  const [dirty, setDirty] = useState(false);
  const save = useAction((b: object) => api.put(`/api/papers/${data.paper}/appraisal`, b), "Appraisal saved");
  const t = vocab.appraisal[tool];
  const touch = () => setDirty(true);
  const submit = () => save.run({ tool, answers, appraised_from: from || null, overall: own || null, reason: reason || null })
    .then(() => setDirty(false), () => {});
  return (
    <Section title="Quality appraisal (risk of bias)"
      aside={a?.overall ? <Badge tone={ROB[a.overall].tone} dot>{ROB[a.overall].label}{a.overall_source === "suggested" ? " (suggested)" : ""}</Badge> : undefined}>
      <div className="card">
        <div className="form-grid">
          <Field label="Tool" hint={tool === data.suggested_tool ? "Chosen from the study design." : `The design suggests ${vocab.appraisal[data.suggested_tool]?.name}.`}>
            <select value={tool} onChange={(e) => { setTool(e.target.value); setAnswers({}); touch(); }}>
              {Object.entries(vocab.appraisal).map(([k, x]) => <option key={k} value={k}>{x.name}</option>)}
            </select>
          </Field>
          <Field label="Appraised from" hint="Most items need the methods section of the full text.">
            <select value={from} onChange={(e) => { setFrom(e.target.value); touch(); }}><option value="">—</option><option value="full_text">Full text</option><option value="abstract">Abstract only</option></select>
          </Field>
        </div>
        {t?.advice && <div className="callout small" style={{ marginTop: 10 }}>{t.advice}</div>}
        {t && t.items.length > 0 && (
          <div className="stack tight" style={{ marginTop: 12 }}>
            {t.items.map((q, i) => {
              const k = String(i + 1);
              return (
                <div key={k} className="row top" style={{ gap: 10 }}>
                  <span className="mono muted" style={{ width: 20 }}>{k}</span>
                  <span className="small" style={{ flex: 1 }}>{q}</span>
                  <div className="row" style={{ gap: 4 }}>
                    {t.answers.map((ans) => (
                      <button key={ans} className={`btn btn-sm ${answers[k] === ans ? "btn-primary" : ""}`}
                        onClick={() => { setAnswers({ ...answers, [k]: ans }); touch(); }}>{ANSWER_LABEL[ans] ?? ans}</button>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        )}
        {a?.suggestion && <div className="small muted" style={{ marginTop: 12 }}>Suggestion from the saved answers: {a.suggestion.level ? ROB[a.suggestion.level].label.toLowerCase() : "none yet"}. {a.suggestion.why}</div>}
        <div className="form-grid" style={{ marginTop: 12 }}>
          <Field label="Your overall judgement" hint="Leave empty to use the suggestion. A different judgement needs a reason.">
            <select value={own} onChange={(e) => { setOwn(e.target.value); touch(); }}>
              <option value="">Use the suggestion</option>
              {(["low", "moderate", "high"] as Rob[]).map((r) => <option key={r} value={r}>{ROB[r].label}</option>)}
            </select>
          </Field>
          <Field label="Reason"><input type="text" value={reason} onChange={(e) => { setReason(e.target.value); touch(); }} /></Field>
        </div>
        <div className="row" style={{ marginTop: 12 }}>
          {a && <span className="small muted row" style={{ gap: 6 }}>Saved {date(a.updated_at)}</span>}
          <span className="spacer" />
          <button className="btn btn-primary" disabled={!dirty || save.busy} onClick={submit}>Save appraisal</button>
        </div>
        <div className="tiny muted" style={{ marginTop: 8 }}>{t?.reference} Papers at high risk of bias count half in score confidence, moderate 0.8 (Settings).</div>
      </div>
    </Section>
  );
}
