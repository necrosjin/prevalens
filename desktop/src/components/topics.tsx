import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { Framework, TopicCard, TopicRow } from "../api/types";
import { Badge, Field, Meter, Modal } from "./ui";
import { GATE, TOPIC_STATUS, currency, kpkr, score, splitCodes, tierTone, titleCase } from "../lib/format";
import { useAction, useData } from "../lib/hooks";
import { useProfile } from "../lib/profile";

export function TopicTile({ t, tierLabel }: { t: TopicRow; tierLabel?: string }) {
  const nav = useNavigate();
  const anchors = [t.cell, ...t.lens_items].filter(Boolean) as string[];
  return (
    <div className={`card clickable topic-card ${t.status === "dropped" ? "is-dropped" : ""}`} onClick={() => nav(`/topics/${t.code}`)}
      role="link" tabIndex={0} onKeyDown={(e) => { if (e.key === "Enter") nav(`/topics/${t.code}`); }}>
      <div className="row wrap" style={{ gap: 6 }}>
        <span className="code">{t.code}</span>
        <span className="spacer" />
        {t.tier && <Badge tone={tierTone(t.tier)}>{tierLabel || titleCase(t.tier)}</Badge>}
        <Badge tone={GATE[t.gate].tone} dot>{GATE[t.gate].label}</Badge>
      </div>
      <h3 className="card-title clamp-2">{t.title}</h3>
      <div className="small muted clamp-2">{[t.system, t.design].filter(Boolean).join(" · ")}</div>
      {anchors.length > 0 && <div className="topic-anchors" title="What the topic is built on">
        {anchors.slice(0, 5).map((a) => <span key={a} className="mono">{a}</span>)}{anchors.length > 5 && <span>+{anchors.length - 5}</span>}</div>}
      <div className="foot">
        {t.point_score !== null ? (
          <>
            <span className="topic-score">{score(t.point_score)}</span>
            <div style={{ flex: 1 }}><Meter value={t.point_score} /></div>
          </>
        ) : (
          <span style={{ flex: 1 }} className="nowrap" title={`${t.scored} of ${t.criteria} criteria scored`}>
            <span className="scored">{Array.from({ length: t.criteria }, (_, i) => <i key={i} className={i < t.scored ? "on" : ""} />)}</span>
            <span className="muted" style={{ marginLeft: 8 }}>{t.scored}/{t.criteria} scored</span>
          </span>
        )}
        {t.cost_band && <span title={`${currency()} ${kpkr(t.cost_low_pkr)}–${kpkr(t.cost_high_pkr)}`.trim()}>{t.cost_band} cost</span>}
        {t.awaiting_review > 0 && <Badge tone="tone-accent">{t.awaiting_review} to review</Badge>}
        {t.status !== "idea" && <Badge tone={t.status === "dropped" ? "tone-bad" : ""}>{TOPIC_STATUS[t.status]}</Badge>}
      </div>
    </div>
  );
}

const EMPTY = {
  title: "", research_question: "", pathogen: "", host_species: "", study_design: "", route: "",
  ai_gis_component: "", sample_availability: "", sample_source: "", sample_cost_pkr: "", duration_months: "",
  cost_low_pkr: "", cost_high_pkr: "", notes: "", reason: "",
};

export function NewTopicModal({ onClose, cell: presetCell }: { onClose: () => void; cell?: string }) {
  const plain = useProfile()?.plain;
  const fw = useData<Framework>(["framework"], "/api/framework");
  const [cell, setCell] = useState(presetCell ?? "");
  const [items, setItems] = useState("");
  const [f, setF] = useState(EMPTY);
  const nav = useNavigate();
  const add = useAction((b: object) => api.post<TopicCard>("/api/topics", b), (t) => `Created ${t.code}`);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const cells = fw.data?.cells ?? [];
  const chosen = cells.find((c) => c.code === cell);
  const needsOverride = !!chosen && chosen.status !== "promising" && !splitCodes(items).length;
  const num = (v: string) => (v === "" ? null : Number(v));
  const submit = () => add.run({
    cell: cell || null, lens_items: splitCodes(items), title: f.title, research_question: f.research_question || null, pathogen: f.pathogen || null,
    host_species: f.host_species || null, study_design: f.study_design || null, route: f.route || null,
    ai_gis_component: f.ai_gis_component || null, sample_availability: f.sample_availability || null,
    sample_source: f.sample_source || null, sample_cost_pkr: num(f.sample_cost_pkr), duration_months: num(f.duration_months),
    cost_low_pkr: num(f.cost_low_pkr), cost_high_pkr: num(f.cost_high_pkr), notes: f.notes || null,
    reason: needsOverride ? f.reason : undefined,
  }).then((t) => { onClose(); nav(`/topics/${t.code}`); }, () => {});
  const promising = cells.filter((c) => c.status === "promising");
  const others = cells.filter((c) => c.status !== "promising");
  return (
    <Modal wide title="New topic" subtitle={plain ? "Write a title and a research question in plain words. Scores, feasibility checks and costs are added on the topic's page."
      : "A topic is built on a promising disease-map cell, a promising lens item, or both. Scores, gate checks and costs are added on the topic's page."}
      onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={(!plain && !cell && !splitCodes(items).length) || f.title.trim().length < 5 || (needsOverride && !f.reason.trim()) || add.busy}
          onClick={submit}>Create topic</button>
      </>}>
      <div className="form-grid">
        {!plain && <>
        <Field label="Topic-map cell" full hint={promising.length ? undefined : "No cell is promising yet. Mark cells on the topic map first, or override with a reason."}>
          <select value={cell} onChange={(e) => setCell(e.target.value)}>
            <option value="">No cell (use lens items)</option>
            {promising.length > 0 && <optgroup label="Promising">
              {promising.map((c) => <option key={c.code} value={c.code}>{c.code} · {c.system_name}, {c.tier_label}: {c.examples}</option>)}
            </optgroup>}
            <optgroup label="Not promising (needs a reason)">
              {others.map((c) => <option key={c.code} value={c.code}>{c.code} · {c.system_name}, {c.tier_label}: {c.examples}</option>)}
            </optgroup>
          </select>
        </Field>
        <Field label="Lens items" full hint={<>Codes from <a href="#/lenses">Topic lenses</a>, e.g. CR-01, GR-02. Tip: the lens page can build a topic idea for you.</>}>
          <input type="text" value={items} onChange={(e) => setItems(e.target.value)} placeholder="CR-01, ME-01" />
        </Field>
        </>}
        {needsOverride && (
          <Field label="Why create a topic in this cell anyway?" full hint="Recorded in the history as your override.">
            <textarea value={f.reason} onChange={set("reason")} style={{ minHeight: 56 }} />
          </Field>
        )}
        <Field label="Title" full><input type="text" value={f.title} onChange={set("title")} /></Field>
        <Field label="Research question" full><textarea value={f.research_question} onChange={set("research_question")} style={{ minHeight: 56 }} /></Field>
        {!plain && <>
        <Field label="Pathogen or disease"><input type="text" value={f.pathogen} onChange={set("pathogen")} /></Field>
        <Field label="Host species"><input type="text" value={f.host_species} onChange={set("host_species")} /></Field>
        <Field label="Study design"><input type="text" value={f.study_design} onChange={set("study_design")} /></Field>
        <Field label="Route">
          <select value={f.route} onChange={set("route")}>
            <option value="">—</option><option value="data">Data (records, mapping, modelling)</option>
            <option value="field">Field (samples, surveys)</option><option value="lab">Lab</option><option value="mixed">Mixed</option>
          </select>
        </Field>
        <Field label="Methods or skills component (e.g. GIS, AI, sequencing)" full><input type="text" value={f.ai_gis_component} onChange={set("ai_gis_component")} /></Field>
        <Field label="Sample availability">
          <select value={f.sample_availability} onChange={set("sample_availability")}>
            <option value="">—</option><option value="easy">Easy</option><option value="moderate">Moderate</option><option value="hard">Hard</option>
          </select>
        </Field>
        <Field label="Sample source"><input type="text" value={f.sample_source} onChange={set("sample_source")} /></Field>
        <Field label={`Cost per sample (${currency() || "amount"})`}><input type="number" value={f.sample_cost_pkr} onChange={set("sample_cost_pkr")} /></Field>
        </>}
        <Field label="Duration (months)"><input type="number" value={f.duration_months} onChange={set("duration_months")} /></Field>
        <Field label={`Total cost, low (${currency() || "amount"})`} hint="Rough estimate until you add a breakdown"><input type="number" value={f.cost_low_pkr} onChange={set("cost_low_pkr")} /></Field>
        <Field label={`Total cost, high (${currency() || "amount"})`}><input type="number" value={f.cost_high_pkr} onChange={set("cost_high_pkr")} /></Field>
        <Field label="Notes" full><textarea value={f.notes} onChange={set("notes")} /></Field>
      </div>
    </Modal>
  );
}
