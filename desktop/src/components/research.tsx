// Research design: the framed question and design check, the sample-size calculator, and the field scan.
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { Badge, Empty, ErrorBox, Field, Loading, Section } from "./ui";
import { Icon } from "./Icon";
import { date, pkr, titleCase } from "../lib/format";
import { useAction, useData } from "../lib/hooks";
import { useProfile } from "../lib/profile";

// ------------------------------------------------------------------ types
export interface InputSpec { key: string; label: string; kind: "proportion" | "number" | "integer" | "bool"; default: number | boolean | null; min: number | null; max: number | null; open: boolean; help: string }
export interface MethodInfo { label: string; use: string; inputs: InputSpec[]; reference: string; cite: string; groups: string[]; adjusts: { design_effect: boolean; population: boolean } }
export interface ToolInfo { name: string; kind: "checklist" | "domains" | "judgement"; items: string[]; answers: string[]; reference: string; advice: string | null }
export interface Vocabulary {
  design: {
    question_types: Record<string, { label: string; group: string; example: string }>;
    designs: Record<string, { label: string; primary_data: boolean; what: string }>;
    measures: Record<string, string>; sampling: Record<string, string>; units: Record<string, string>; units_plural: Record<string, string>;
    measures_for: Record<string, string[]>; fit: Record<string, Record<string, "good" | "caution">>;
    needs_exposure: Record<string, string>; needs_comparator: Record<string, string>; needs_hypothesis: string[];
    sample_methods_for: Record<string, string[]>; sample_size_designs: string[]; needs_measurement: string[];
    reporting: Record<string, string>; help: Record<string, string>; verdicts: Record<string, string>;
  };
  sample_size: Record<string, MethodInfo>;
  appraisal: Record<string, ToolInfo>;
  provinces: string[]; region_label?: string; study_settings: Record<string, string>; map_dimensions: Record<string, string>;
  gap_types?: Record<string, { label: string; meaning: string; example: string }>;
}
export interface Issue { level: "missing" | "error" | "warning" | "info"; message: string; why: string; fix: string }
export interface Calc {
  method: string; label: string; inputs: Record<string, number | boolean>; groups: { name: string; n: number }[]; n_total: number;
  design_effect: number; cluster_size: number | null; clusters: number | null;
  steps: { label: string; formula: string; working: string; value: number }[]; notes: string[]; warnings: string[];
  reference: string; cite: string; writeup: string;
}
export interface SamplePlan { method: string; label: string; inputs: Record<string, number | boolean>; groups: { name: string; n: number }[]; n_total: number; design_effect: number; cluster_size: number | null; clusters: number | null; writeup: string; reference: string; warnings: string[]; calculated_at: string }
export interface CostLink { linked_items: number; fixed_pkr: { low: number; high: number }; per_sample_pkr: { low: number; high: number }; per_cluster_pkr: { low: number; high: number }; budget_pkr: number | null; affordable_samples: number | null; total_pkr: { low: number | null; high: number | null } | null; within_budget: boolean | null }
export type Verdict = "fits" | "caution" | "not_checked" | "does_not_fit" | "incomplete";
export interface FramingResponse {
  topic: string; framed: boolean; fields: Record<string, string | null>; sample_plan: SamplePlan | null;
  check: { verdict: Verdict; issues: Issue[]; sentence: string | null; missing: string[]; reporting_guideline: string | null };
  verdict: Verdict | null; verdict_note: string | null; suggested_methods: string[]; needs_sample_size: boolean;
  cost_link: CostLink; updated_at: string | null; updated_by: string | null;
}

export const VERDICT: Record<Verdict, { label: string; tone: string }> = {
  fits: { label: "Design suits the question type", tone: "tone-ok" }, caution: { label: "Design suits it, with cautions", tone: "tone-warn" },
  not_checked: { label: "Method not checked", tone: "tone-intermediate" },
  does_not_fit: { label: "Design does not fit", tone: "tone-bad" }, incomplete: { label: "Not fully framed", tone: "tone-intermediate" },
};

export function useVocabulary() {
  return useData<Vocabulary>(["research-vocabulary"], "/api/research/vocabulary");
}

const ISSUE_TONE: Record<Issue["level"], string> = { missing: "warn", error: "bad", warning: "warn", info: "" };
const ISSUE_LABEL: Record<Issue["level"], string> = { missing: "Missing", error: "Does not fit", warning: "Caution", info: "Note" };

export function IssueList({ issues }: { issues: Issue[] }) {
  const order: Issue["level"][] = ["error", "missing", "warning", "info"];
  const sorted = [...issues].sort((a, b) => order.indexOf(a.level) - order.indexOf(b.level));
  return (
    <div className="stack tight">
      {sorted.map((i, n) => (
        <div key={n} className={`callout ${ISSUE_TONE[i.level]} small`}>
          <strong>{ISSUE_LABEL[i.level]}:</strong> {i.message}
          {i.why && <div style={{ marginTop: 4 }}>{i.why}</div>}
          {i.fix && <div style={{ marginTop: 4 }}><em>What to do:</em> {i.fix}</div>}
        </div>
      ))}
    </div>
  );
}

// ------------------------------------------------------------------ question and design
const TEXT_FIELDS: { key: string; label: string; long?: boolean }[] = [
  { key: "population", label: "Population" }, { key: "setting", label: "Setting (where)" },
  { key: "time_frame", label: "Time frame" }, { key: "outcome", label: "Outcome" },
  { key: "outcome_measurement", label: "How the outcome is measured", long: true },
];

export function QuestionDesignTab({ code }: { code: string }) {
  const vocab = useVocabulary();
  const { data, isLoading, error } = useData<FramingResponse>(["framing", code], `/api/topics/${code}/framing`);
  const [f, setF] = useState<Record<string, string>>({});
  const [dirty, setDirty] = useState(false);
  useEffect(() => {
    if (data && !dirty) setF(Object.fromEntries(Object.entries(data.fields).map(([k, v]) => [k, v ?? ""])));
  }, [data, dirty]);
  const save = useAction((b: object) => api.put<FramingResponse>(`/api/topics/${code}/framing`, b), "Research question saved");
  if (isLoading || vocab.isLoading) return <Loading />;
  if (error || !data || !vocab.data) return <ErrorBox error={error ?? vocab.error} />;
  const v = vocab.data.design;
  const t = f.question_type || "";
  const set = (k: string) => (e: { target: { value: string } }) => { setF({ ...f, [k]: e.target.value }); setDirty(true); };
  const help = (k: string) => v.help[k];
  const fitOf = (d: string): "good" | "caution" | "no" | null => (t ? v.fit[t]?.[d] ?? "no" : null);
  const measuresFirst = t ? [...(v.measures_for[t] ?? []), ...Object.keys(v.measures).filter((m) => !(v.measures_for[t] ?? []).includes(m))] : Object.keys(v.measures);
  const submit = () => save.run(Object.fromEntries(Object.entries(f).map(([k, val]) => [k, val]))).then(() => setDirty(false), () => {});
  const groups = Array.from(new Set(Object.values(v.question_types).map((q) => q.group)));
  const check = data.check;
  return (
    <div className="split">
      <div className="stack">
        <div className="callout small">
          A topic is ranked only when its question is framed and the design can answer it. Work through the fields from the top;
          the check on the right updates when you save. Ask the research chat to help fill them, with sources.
        </div>
        <div className="card">
          <div className="form-grid">
            <Field label="Question type" hint={t ? <>Example: {v.question_types[t]?.example}</> : help("question_type")} full>
              <select value={f.question_type ?? ""} onChange={set("question_type")}>
                <option value="">Choose…</option>
                {groups.map((g) => (
                  <optgroup key={g} label={g}>
                    {Object.entries(v.question_types).filter(([, q]) => q.group === g).map(([k, q]) => <option key={k} value={k}>{q.label}</option>)}
                  </optgroup>
                ))}
              </select>
            </Field>
            {TEXT_FIELDS.map((x) => (
              <Field key={x.key} label={x.label} hint={help(x.key)} full={x.long}>
                <input type="text" value={f[x.key] ?? ""} onChange={set(x.key)} />
              </Field>
            ))}
            {(t in v.needs_exposure || f.exposure) && (
              <Field label={t in v.needs_exposure ? `Exposure: ${v.needs_exposure[t]}` : "Exposure"} hint={help("exposure")}>
                <input type="text" value={f.exposure ?? ""} onChange={set("exposure")} />
              </Field>
            )}
            {(t in v.needs_comparator || f.comparator) && (
              <Field label={t in v.needs_comparator ? `Comparator: ${v.needs_comparator[t]}` : "Comparator"} hint={help("comparator")}>
                <input type="text" value={f.comparator ?? ""} onChange={set("comparator")} />
              </Field>
            )}
            <Field label="Measure (the number the study will produce)" hint={help("measure")} full>
              <select value={f.measure ?? ""} onChange={set("measure")}>
                <option value="">Choose…</option>
                {measuresFirst.map((m) => <option key={m} value={m}>{t && !(v.measures_for[t] ?? []).includes(m) ? "✗ " : ""}{v.measures[m]}</option>)}
              </select>
            </Field>
            {(v.needs_hypothesis.includes(t) || f.hypothesis) && (
              <Field label="Hypothesis" hint={help("hypothesis")} full>
                <textarea value={f.hypothesis ?? ""} onChange={set("hypothesis")} style={{ minHeight: 56 }} />
              </Field>
            )}
            <Field label="Study design" hint={f.design ? v.designs[f.design]?.what : help("design")} full>
              <select value={f.design ?? ""} onChange={set("design")}>
                <option value="">Choose…</option>
                {Object.entries(v.designs).sort(([a], [b]) => rank(fitOf(a)) - rank(fitOf(b))).map(([k, d]) => (
                  <option key={k} value={k}>{fitOf(k) === "good" ? "✓ " : fitOf(k) === "caution" ? "⚠ " : fitOf(k) === "no" ? "✗ " : ""}{d.label}</option>
                ))}
              </select>
            </Field>
            <Field label="Unit (one observation)" hint={help("unit")}>
              <select value={f.unit ?? ""} onChange={set("unit")}>
                <option value="">Choose…</option>
                {Object.entries(v.units).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
              </select>
            </Field>
            <Field label="Sampling" hint={help("sampling")}>
              <select value={f.sampling ?? ""} onChange={set("sampling")}>
                <option value="">Choose…</option>
                {Object.entries(v.sampling).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
              </select>
            </Field>
            <Field label="Secondary questions (optional)" full>
              <textarea value={f.secondary ?? ""} onChange={set("secondary")} style={{ minHeight: 48 }} />
            </Field>
          </div>
          <div className="row" style={{ marginTop: 14 }}>
            <span className="small muted">{t ? "✓ fits · ⚠ needs care · ✗ cannot answer this question type" : "Choose a question type to see which designs fit."}</span>
            <span className="spacer" />
            {dirty && <button className="btn btn-ghost" onClick={() => setDirty(false)}>Discard</button>}
            <button className="btn btn-primary" disabled={!dirty || save.busy} onClick={submit}>Save and check</button>
          </div>
        </div>
      </div>
      <div className="stack">
        <div className="card">
          <div className="kicker">The check</div>
          <div style={{ marginTop: 10 }}>
            {data.framed ? <Badge tone={VERDICT[check.verdict].tone} dot>{VERDICT[check.verdict].label}</Badge> : <Badge>Not framed yet</Badge>}
          </div>
          {data.framed && <div className="small muted" style={{ marginTop: 8 }}>{titleCase(v.verdicts[check.verdict])}.</div>}
          {check.sentence && <div className="serif" style={{ fontSize: 18, margin: "14px 0 4px" }}>{check.sentence}</div>}
          {check.reporting_guideline && <div className="small muted">Reporting guideline: {check.reporting_guideline}</div>}
          {data.updated_at && <div className="tiny muted" style={{ marginTop: 6 }}>Saved {date(data.updated_at)}</div>}
          {dirty && <div className="callout warn small" style={{ marginTop: 10 }}>Unsaved changes: the check below is for the saved version.</div>}
        </div>
        {data.framed ? <IssueList issues={check.issues} /> : <Empty title="Nothing framed yet">Start with the question type. Each field explains itself underneath.</Empty>}
        {data.needs_sample_size && (
          <div className="card small">
            <div className="strong">Sample size</div>
            {data.sample_plan ? <div style={{ marginTop: 4 }}>{data.sample_plan.n_total} {f.unit ? v.units_plural[f.unit] : "units"} · {data.sample_plan.label}. See the Sample size tab.</div>
              : <div className="muted" style={{ marginTop: 4 }}>This design collects new data, so it needs a sample-size calculation (Sample size tab).</div>}
          </div>
        )}
      </div>
    </div>
  );
}

function rank(fit: string | null): number {
  return fit === "good" ? 0 : fit === "caution" ? 1 : fit === "no" ? 2 : 0;
}

// ------------------------------------------------------------------ sample size
function defaults(m: MethodInfo, saved?: Record<string, number | boolean>): Record<string, string> {
  return Object.fromEntries(m.inputs.map((i) => {
    const val = saved && i.key in saved ? saved[i.key] : i.default;
    return [i.key, val === null || val === undefined ? "" : String(val)];
  }));
}

export function SampleSizeTab({ code }: { code: string }) {
  const vocab = useVocabulary();
  const { data, isLoading, error } = useData<FramingResponse>(["framing", code], `/api/topics/${code}/framing`);
  const [method, setMethod] = useState<string>("");
  const [inputs, setInputs] = useState<Record<string, string>>({});
  const [result, setResult] = useState<Calc | null>(null);
  const [calcError, setCalcError] = useState<string | null>(null);
  const saved = data?.sample_plan;
  useEffect(() => {
    if (!vocab.data || !data || method) return;
    const m = saved?.method ?? data.suggested_methods[0] ?? "proportion";
    setMethod(m);
    setInputs(defaults(vocab.data.sample_size[m], saved?.method === m ? saved.inputs : undefined));
  }, [vocab.data, data, method, saved]);
  const save = useAction((b: object) => api.put<FramingResponse>(`/api/topics/${code}/sample-plan`, b), "Sample size saved on the topic");
  const clear = useAction(() => api.del(`/api/topics/${code}/sample-plan`), "Sample plan removed");
  const payload = useMemo(() => {
    const m = vocab.data?.sample_size[method];
    if (!m) return {};
    return Object.fromEntries(m.inputs.filter((i) => inputs[i.key] !== undefined && inputs[i.key] !== "")
      .map((i) => [i.key, i.kind === "bool" ? inputs[i.key] === "true" : Number(inputs[i.key])]));
  }, [inputs, method, vocab.data]);
  if (isLoading || vocab.isLoading) return <Loading />;
  if (error || !data || !vocab.data) return <ErrorBox error={error ?? vocab.error} />;
  const methods = vocab.data.sample_size;
  const m = methods[method];
  const unit = data.fields.unit;
  const calculate = () => {
    setCalcError(null);
    api.post<Calc>("/api/research/sample-size", { method, inputs: payload, unit }).then(setResult, (e: Error) => { setResult(null); setCalcError(e.message); });
  };
  const choose = (k: string) => { setMethod(k); setInputs(defaults(methods[k], saved?.method === k ? saved.inputs : undefined)); setResult(null); setCalcError(null); };
  const suggested = data.suggested_methods;
  const link = data.cost_link;
  return (
    <div className="split">
      <div className="stack">
        {!data.framed && <div className="callout warn small">Frame the question first (Question & design tab): the methods that suit it are listed first.</div>}
        {data.framed && !data.needs_sample_size && <div className="callout small">This design does not collect new data, so no sample size is required. You can still calculate one.</div>}
        <div className="card">
          <Field label="Method" hint={m?.use}>
            <select value={method} onChange={(e) => choose(e.target.value)}>
              {suggested.length > 0 && <optgroup label="Suits this question">{suggested.map((k) => <option key={k} value={k}>{methods[k].label}</option>)}</optgroup>}
              <optgroup label={suggested.length ? "Other methods" : "Methods"}>
                {Object.entries(methods).filter(([k]) => !suggested.includes(k)).map(([k, x]) => <option key={k} value={k}>{x.label}</option>)}
              </optgroup>
            </select>
          </Field>
          {m && (
            <div className="form-grid" style={{ marginTop: 12 }}>
              {m.inputs.map((i) => (
                <Field key={i.key} label={i.label} hint={i.help}>
                  {i.kind === "bool" ? (
                    <select value={inputs[i.key] ?? ""} onChange={(e) => setInputs({ ...inputs, [i.key]: e.target.value })}>
                      <option value="true">Yes</option><option value="false">No</option>
                    </select>
                  ) : (
                    <input type="number" step={i.kind === "integer" ? 1 : "any"} value={inputs[i.key] ?? ""} placeholder={i.default === null ? "optional" : undefined}
                      onChange={(e) => setInputs({ ...inputs, [i.key]: e.target.value })} />
                  )}
                </Field>
              ))}
            </div>
          )}
          <div className="row" style={{ marginTop: 14 }}>
            <span className="small muted">Proportions as fractions: 0.05 means 5%. Take each value from a published study and keep the reference.</span>
            <span className="spacer" />
            <button className="btn" onClick={calculate}>Calculate</button>
            <button className="btn btn-primary" disabled={save.busy}
              onClick={() => save.run({ method, inputs: payload }).then((r) => { setResult(null); return r; }, () => {})}>Save on topic</button>
          </div>
          {calcError && <div className="callout bad small" style={{ marginTop: 10 }}>{calcError}</div>}
        </div>
        {result && <CalcResult c={result} title="Result (not saved)" />}
      </div>
      <div className="stack">
        {saved ? (
          <>
            <CalcSummary plan={saved} unitLabel={unit ? vocab.data.design.units_plural[unit] : undefined} />
            <div className="card small">
              <div className="strong">Cost and budget</div>
              {link.linked_items ? (
                <div className="stack tight" style={{ marginTop: 6 }}>
                  <div>Per sample: {pkr(link.per_sample_pkr.high)}{link.per_cluster_pkr.high ? <> · per cluster: {pkr(link.per_cluster_pkr.high)}</> : null} · fixed: {pkr(link.fixed_pkr.high)}</div>
                  {link.total_pkr && <div>Total (high): <strong>{pkr(link.total_pkr.high)}</strong> {link.within_budget === false ? <Badge tone="tone-bad">over the budget</Badge> : link.within_budget ? <Badge tone="tone-ok">within the budget</Badge> : null}</div>}
                  {link.affordable_samples !== null && <div>The budget of {pkr(link.budget_pkr)} pays for at most <strong>{link.affordable_samples}</strong> samples at the high prices{saved.n_total > link.affordable_samples ? `, ${saved.n_total - link.affordable_samples} fewer than this plan needs` : ""}.</div>}
                </div>
              ) : <div className="muted" style={{ marginTop: 6 }}>No cost line follows the sample size yet. In the Cost tab, set lines such as tests or sample collection to "per sample", so the cost and the budget check follow this plan.</div>}
            </div>
            <button className="btn btn-ghost btn-sm" disabled={clear.busy} onClick={() => { if (confirm("Remove the saved sample plan? Linked cost lines keep their last quantity.")) clear.run(undefined).catch(() => {}); }}>Remove saved plan</button>
          </>
        ) : <Empty title="No sample size saved">Calculate one on the left and save it on the topic.</Empty>}
      </div>
    </div>
  );
}

function CalcSummary({ plan, unitLabel }: { plan: SamplePlan; unitLabel?: string }) {
  return (
    <div className="card">
      <div className="kicker">Saved sample size</div>
      <div className="score-big" style={{ marginTop: 8 }}>{plan.n_total}<small> {unitLabel ?? "units"}</small></div>
      <div className="small muted">{plan.groups.length > 1 ? plan.groups.map((g) => `${g.n} ${g.name.toLowerCase()}`).join(" + ") + " · " : ""}{plan.label}
        {plan.clusters ? ` · ${plan.clusters} clusters of ${plan.cluster_size}` : ""}{plan.design_effect > 1 ? ` · design effect ${plan.design_effect}` : ""}</div>
      <div className="prose small" style={{ marginTop: 10 }}>{plan.writeup}</div>
      <div className="tiny muted" style={{ marginTop: 6 }}>{plan.reference}</div>
      {plan.warnings.map((w, i) => <div key={i} className="callout warn small" style={{ marginTop: 8 }}>{w}</div>)}
    </div>
  );
}

export function CalcResult({ c, title }: { c: Calc; title: string }) {
  return (
    <div className="card">
      <div className="kicker">{title}</div>
      <div className="score-big" style={{ marginTop: 8 }}>{c.n_total}</div>
      {c.groups.length > 1 && <div className="small">{c.groups.map((g) => `${g.n} ${g.name.toLowerCase()}`).join(" + ")}</div>}
      {c.clusters && <div className="small">{c.clusters} clusters of {c.cluster_size}</div>}
      {c.warnings.map((w, i) => <div key={i} className="callout warn small" style={{ marginTop: 8 }}>{w}</div>)}
      <div className="table-wrap" style={{ marginTop: 12 }}>
        <table className="table">
          <thead><tr><th>Step</th><th>Formula</th><th>With your numbers</th><th className="num">Value</th></tr></thead>
          <tbody>
            {c.steps.map((s, i) => (
              <tr key={i}><td className="small">{s.label}</td><td className="mono tiny">{s.formula}</td><td className="mono tiny">{s.working}</td><td className="num small">{s.value}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      {c.notes.map((n, i) => <div key={i} className="small muted" style={{ marginTop: 6 }}>{n}</div>)}
      <div className="panel small" style={{ marginTop: 10 }}><div className="kicker">For the synopsis</div>{c.writeup}</div>
      <div className="tiny muted" style={{ marginTop: 6 }}>{c.reference}</div>
    </div>
  );
}

// ------------------------------------------------------------------ who's working on it
interface Person { id: string; name: string; orcid: string | null; institution: string | null; country: string | null; works_in_query: number; works_total: number | null; h_index: number | null; other_affiliations: string[]; url: string }
interface Scan {
  query: string; from_year: number; to_year: number; total: number; home_total: number; country: string;
  countries: { code: string; name: string; works: number }[];
  institutions: { id: string; name: string; type: string | null; works: number; url: string }[];
  home_authors: Person[]; abroad_authors: Person[];
  recent_home: { title: string; year: number; date: string | null; doi: string | null; url: string }[];
  notes: string[]; fetched_at: string; fetched_by: string;
}

function openExternal(url: string) {
  if (window.studio?.openExternal) void window.studio.openExternal(url);
  else window.open(url, "_blank", "noopener");
}

export function FieldScanTab({ code, defaultQuery }: { code: string; defaultQuery: string | null }) {
  const { data, isLoading } = useData<Scan | null>(["field-scan", code], `/api/topics/${code}/field-scan`);
  const [query, setQuery] = useState(defaultQuery ?? "");
  const [years, setYears] = useState(5);
  const plain = useProfile()?.plain;
  const run = useAction(() => api.post<Scan>(`/api/topics/${code}/field-scan`, { query: query || null, years }), "Field scan done");
  if (isLoading) return <Loading />;
  return (
    <div className="stack">
      <div className="card">
        <div className="form-grid">
          <Field label="OpenAlex query" hint={`Title and abstract search; AND, OR, quotes and brackets work. Empty uses the topic's ${plain ? "own" : "core"} query.`} full>
            <input type="text" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={plain ? '"online learning" AND (schools OR universities)' : "brucellosis AND (cattle OR buffalo)"} />
          </Field>
          <Field label="Years back"><input type="number" min={1} max={30} value={years} onChange={(e) => setYears(Number(e.target.value))} /></Field>
        </div>
        <div className="row" style={{ marginTop: 12 }}>
          <span className="small muted">About 8 requests to OpenAlex. Use it for supervisor and PhD fit, and to check nobody has just published your study.</span>
          <span className="spacer" />
          <button className="btn btn-primary" disabled={run.busy || (!query && !defaultQuery)} onClick={() => run.run(undefined).catch(() => {})}>
            {run.busy ? "Scanning…" : data ? "Scan again" : "Scan"}</button>
        </div>
      </div>
      {!data ? <Empty title="No scan yet">Run a scan to see who works on this topic in your country and abroad.</Empty> : (
        <>
          <div className="small muted">“{data.query}”, {data.from_year}–{data.to_year}: {data.total} works worldwide, {data.home_total} with an author in your country. Scanned {date(data.fetched_at)}.</div>
          <div className="grid grid-2">
            <Section title="Newest papers from your country" aside="The scoop check">
              {data.recent_home.length ? <div className="stack tight">{data.recent_home.map((w, i) => (
                <div key={i} className="panel small"><a href="#" onClick={(e) => { e.preventDefault(); openExternal(w.doi ?? w.url); }}>{w.title}</a><div className="muted">{w.date ?? w.year}</div></div>
              ))}</div> : <div className="muted small">None in these years.</div>}
            </Section>
            <Section title="Institutions in your country">
              <PeopleTable rows={data.institutions.map((i) => ({ key: i.id, name: i.name, sub: i.type ?? "", n: i.works, url: i.url }))} />
            </Section>
            <Section title="Researchers in your country" aside="Possible collaborators, or competition">
              <PeopleTable rows={data.home_authors.map((a) => personRow(a))} />
            </Section>
            <Section title="Researchers abroad" aside="People to read; later, possible PhD supervisors">
              <PeopleTable rows={data.abroad_authors.map((a) => personRow(a, true))} />
            </Section>
          </div>
          <Section title="Countries">
            <div className="row wrap" style={{ gap: 8 }}>{data.countries.map((c) => <Badge key={c.code} tone={c.code === data.country ? "tone-accent" : ""}>{c.name} {c.works}</Badge>)}</div>
          </Section>
          <div className="stack tight">{data.notes.map((n, i) => <div key={i} className="tiny muted">{n}</div>)}</div>
        </>
      )}
    </div>
  );
}

function personRow(a: Person, showCountry = false) {
  const sub = [a.institution, showCountry ? a.country : null, a.h_index !== null ? `h-index ${a.h_index}` : null].filter(Boolean).join(" · ")
    + (a.other_affiliations.length ? ` (also ${a.other_affiliations.join(", ")})` : "");
  return { key: a.id, name: a.name, sub, n: a.works_in_query, url: a.url };
}

function PeopleTable({ rows }: { rows: { key: string; name: string; sub: string; n: number; url: string }[] }) {
  if (!rows.length) return <div className="muted small">None found.</div>;
  return (
    <div className="table-wrap">
      <table className="table">
        <thead><tr><th>Name</th><th className="num">Matching works</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.key}>
            <td><a href="#" onClick={(e) => { e.preventDefault(); openExternal(r.url); }}>{r.name}</a> <Icon name="external" size={12} />{r.sub && <div className="tiny muted">{r.sub}</div>}</td>
            <td className="num">{r.n}</td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}

export function FramingBadge({ code }: { code: string }) {
  const { data } = useData<FramingResponse>(["framing", code], `/api/topics/${code}/framing`);
  if (!data) return null;
  if (!data.framed) return <Badge>Question not framed</Badge>;
  return <Badge tone={VERDICT[data.check.verdict].tone} dot title={data.verdict_note ?? undefined}>{VERDICT[data.check.verdict].label}</Badge>;
}

export function TopicLink({ code }: { code: string }) {
  return <Link to={`/topics/${code}`} className="mono">{code}</Link>;
}
