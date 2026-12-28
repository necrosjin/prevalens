import { useEffect, useState, type ReactNode } from "react";
import { api } from "../api/client";
import type { Criterion, GateCheck, SettingsResponse } from "../api/types";
import { Badge, ErrorBox, Field, Loading, Modal, PageHeader, Section } from "../components/ui";
import { Icon } from "../components/Icon";
import { COLOURS, MENUS, applyLook, useAction, useData } from "../lib/hooks";
import { currency, date, pkr } from "../lib/format";
import { useProfile } from "../lib/profile";
import { CostBandsEditor, RankingSettingsEditor } from "../components/settingsExtra";
import { ClaudeSettings, OfflineModelSettings } from "../components/offlineModel";
import { ProjectsSettings } from "../components/projects";
import { ProfileSettings } from "../components/profileSettings";

export function SettingsPage() {
  const { data, isLoading, error } = useData<SettingsResponse>(["settings"], "/api/settings");
  const plain = useProfile()?.plain;
  if (isLoading) return <div className="page"><Loading /></div>;
  if (error || !data) return <div className="page"><ErrorBox error={error} /></div>;
  const parts: [string, string, ReactNode][] = [
    ["profile", "Profile", <ProfileSettings />],
    ["projects", "Projects", <ProjectsSettings />],
    ["weights", "Weights", <Weights s={data} />],
    plain ? ["budget", "Budget", <Budget s={data} />]
      : ["budget", "Budget and topic rules", <div className="grid grid-2"><Budget s={data} /><Rules s={data} /></div>],
    ["criteria", "Criteria and rubrics", <Criteria s={data} />],
    ["gate", "Feasibility gate", <Gates s={data} />],
    ["bands", "Cost bands", <CostBandsEditor s={data} />],
    ["ranking", "Ranking settings", <RankingSettingsEditor s={data} />],
    ["claude", "Claude Desktop", <ClaudeSettings />],
    ["model", "Offline model", <OfflineModelSettings />],
    ["appearance", "Appearance and OpenAlex", <div className="grid grid-2"><Appearance s={data} /><OpenAlex s={data} /></div>],
  ];
  const go = (id: string) => document.getElementById(`set-${id}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
  return (
    <div className="page settings-page">
      <PageHeader kicker="Studio · Settings" title="The rules topics are judged by"
         />
      <div className="settings-layout">
        <nav className="settings-nav" aria-label="Settings sections">
          {parts.map(([id, label]) => <button key={id} onClick={() => go(id)}>{label}</button>)}
        </nav>
        <div className="settings-body">
          {parts.map(([id, , el]) => <div key={id} id={`set-${id}`} className="settings-part">{el}</div>)}
        </div>
      </div>
    </div>
  );
}

function Weights({ s }: { s: SettingsResponse }) {
  const active = s.overview.weights;
  const criteria = s.criteria.filter((c) => c.active);
  const [w, setW] = useState<Record<string, number>>(() => Object.fromEntries(criteria.map((c) => [c.key, active.weights[c.key] ?? 0])));
  const [name, setName] = useState("");
  const total = Object.values(w).reduce((a, b) => a + (Number(b) || 0), 0);
  const changed = criteria.some((c) => (active.weights[c.key] ?? 0) !== w[c.key]);
  const save = useAction((b: object) => api.post("/api/weight-sets", b), (r) => (r ? "Weights saved" : null));
  const submit = (status: "proposed" | "approved") => save.run({
    name: name.trim() || (status === "approved" ? `Approved weights (${new Date().toISOString().slice(0, 10)})` : `Proposal (${new Date().toISOString().slice(0, 10)})`),
    status, weights: w,
  }).catch(() => {});
  return (
    <Section title="Weights" aside={<>{active.name} · <Badge tone={active.status === "approved" ? "tone-ok" : "tone-warn"}>{active.status === "approved" ? "Approved" : "Proposal, not approved"}</Badge></>}>
      <div className="card">
        <table className="table" style={{ marginBottom: 12 }}>
          <thead><tr><th>Criterion</th><th style={{ width: 130 }}>Weight</th><th style={{ width: 120 }} className="num">Share</th><th>Who scores it</th></tr></thead>
          <tbody>
            {criteria.map((c) => (
              <tr key={c.key}>
                <td><div className="strong">{c.label}</div><div className="small muted">{c.description}</div></td>
                <td><input type="number" min={0} value={w[c.key]} onChange={(e) => setW({ ...w, [c.key]: Number(e.target.value) })} /></td>
                <td className="num">{total ? `${((w[c.key] / total) * 100).toFixed(1)}%` : "—"}</td>
                <td className="small">{c.scored_by === "me" ? "You only" : "Claude or you"}{c.floor !== null && <span className="muted"> · minimum {c.floor}</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="row wrap">
          <span className={total === 100 ? "small muted" : "small"} style={{ color: total === 100 ? undefined : "var(--warn)" }}>
            Total {total}{total !== 100 && " (weights are scaled to 100 when scoring, but 100 is easier to read)"}
          </span>
          <span className="spacer" />
          <input type="text" placeholder="Name this set (optional)" value={name} onChange={(e) => setName(e.target.value)} style={{ width: 240 }} />
          <button className="btn" disabled={!changed || total <= 0 || save.busy} onClick={() => submit("proposed")}>Save as proposal</button>
          <button className="btn btn-primary" disabled={total <= 0 || save.busy} onClick={() => submit("approved")}><Icon name="check" size={15} />Approve these weights</button>
        </div>
      </div>
      <details style={{ marginTop: 10 }}>
        <summary className="small muted" style={{ cursor: "pointer" }}>Earlier weight sets ({s.weight_sets.length})</summary>
        <div className="stack tight" style={{ marginTop: 10 }}>
          {s.weight_sets.map((ws) => (
            <div key={ws.id} className="panel small row wrap">
              <span className="strong">{ws.name}</span>
              <Badge tone={ws.is_active ? "tone-accent" : ""}>{ws.is_active ? "Active" : ws.status}</Badge>
              <span className="muted">{date(ws.created_at)}</span>
              <span className="spacer" />
              <span className="muted">{Object.entries(ws.weights).map(([k, v]) => `${k} ${v}`).join(" · ")}</span>
            </div>
          ))}
        </div>
      </details>
    </Section>
  );
}

function Budget({ s }: { s: SettingsResponse }) {
  const b = s.values.budget ?? s.overview.budget;
  const [applies, setApplies] = useState(b.applies !== false);
  const [amount, setAmount] = useState(String(b.amount_pkr ?? ""));
  const [provisional, setProvisional] = useState(b.provisional);
  const [note, setNote] = useState(b.note ?? "");
  const save = useAction((value: object) => api.put("/api/settings/budget", { value }), "Budget saved");
  return (
    <Section title="Budget">
      <div className="card stack">
        <div className="row wrap" role="radiogroup" aria-label="Budget limit">
          <label className="check panel" style={{ flex: "1 1 260px" }}>
            <input type="radio" name="budget-applies" checked={applies} onChange={() => setApplies(true)} />
            <span><strong>My thesis has a budget limit</strong><br /><span className="small muted">The feasibility gate checks each topic's cost against it.</span></span>
          </label>
          <label className="check panel" style={{ flex: "1 1 260px" }}>
            <input type="radio" name="budget-applies" checked={!applies} onChange={() => setApplies(false)} />
            <span><strong>No budget limit applies</strong><br /><span className="small muted">The budget check is left out of the gate. Costs are still recorded.</span></span>
          </label>
        </div>
        {applies && <>
          <Field label={`Ceiling for the gate (${currency() || "amount"})`}
            hint={b.applies !== false && b.amount_pkr != null ? `Now ${pkr(b.amount_pkr)}. A topic passes the budget check when its high estimate is within this.`
              : "Leave it blank until you know it; cost is not checked until then."}>
            <input type="number" min={0} value={amount} onChange={(e) => setAmount(e.target.value)} />
          </Field>
          <label className="check"><input type="checkbox" checked={provisional} onChange={(e) => setProvisional(e.target.checked)} />Provisional (shown on every budget check)</label>
        </>}
        <Field label="Note"><input type="text" value={note} onChange={(e) => setNote(e.target.value)} /></Field>
        <div className="small muted">Cost bands: {(s.overview.cost_bands ?? []).map((cb) => `${cb.band} ${cb.max_pkr ? `under ${pkr(cb.max_pkr)}` : `over ${pkr(cb.min_pkr)}`}`).join(" · ")}</div>
        <div><button className="btn btn-primary" disabled={save.busy}
          onClick={() => save.run({ applies, amount_pkr: applies && amount.trim() !== "" ? Number(amount) : null, provisional, note: note || null })
            .catch(() => {})}>Save budget</button></div>
      </div>
    </Section>
  );
}

function Rules({ s }: { s: SettingsResponse }) {
  const [promising, setPromising] = useState(s.values.topic_rules?.require_promising_cell ?? true);
  const save = useAction((value: object) => api.put("/api/settings/topic_rules", { value }), "Rule saved");
  return (
    <Section title="Topic rules">
      <div className="card stack">
        <label className="check"><input type="checkbox" checked={promising} onChange={(e) => setPromising(e.target.checked)} />
          Topics need a promising cell or lens item</label>
        <div className="small muted">When on, a topic needs a promising disease-map cell or topic-lens item. You can override it with a reason; Claude cannot.</div>
        <div><button className="btn" disabled={promising === (s.values.topic_rules?.require_promising_cell ?? true) || save.busy}
          onClick={() => save.run({ require_promising_cell: promising }).catch(() => {})}>Save</button></div>
      </div>
    </Section>
  );
}

function Criteria({ s }: { s: SettingsResponse }) {
  const [editing, setEditing] = useState<Criterion | null>(null);
  return (
    <Section title="Criteria and rubrics" aside="what a 0, 1, 3 and 5 mean">
      <div className="grid grid-2">
        {s.criteria.map((c) => (
          <div key={c.key} className="card" style={{ opacity: c.active ? 1 : 0.55 }}>
            <div className="row between top">
              <h3 className="card-title">{c.label}</h3>
              <button className="btn btn-sm btn-ghost" onClick={() => setEditing(c)}><Icon name="edit" size={14} />Edit</button>
            </div>
            <div className="small muted" style={{ margin: "4px 0 10px" }}>
              {c.scored_by === "me" ? "You only" : "Claude or you"}{c.floor !== null ? ` · minimum ${c.floor}` : ""}{!c.active ? " · switched off" : ""}
            </div>
            <div className="rubric">
              {Object.entries(c.rubric).sort(([a], [b]) => Number(a) - Number(b)).map(([k, v]) => (
                <div key={k} style={{ display: "contents" }}><span className="step">{k}</span><span>{v}</span></div>
              ))}
            </div>
          </div>
        ))}
      </div>
      {editing && <EditCriterion c={editing} onClose={() => setEditing(null)} />}
    </Section>
  );
}

function EditCriterion({ c, onClose }: { c: Criterion; onClose: () => void }) {
  const [f, setF] = useState({ label: c.label, description: c.description ?? "", floor: c.floor === null ? "" : String(c.floor), scored_by: c.scored_by, active: !!c.active });
  const [rubric, setRubric] = useState<Record<string, string>>(() => Object.fromEntries(["0", "1", "2", "3", "4", "5"].map((k) => [k, c.rubric[k] ?? ""])));
  const save = useAction((b: object) => api.patch(`/api/criteria/${c.key}`, b), "Criterion saved");
  return (
    <Modal wide title={`Edit ${c.label}`} subtitle="Changing a rubric does not rescore existing topics; review their scores afterwards." onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!f.label.trim() || save.busy}
          onClick={() => save.run({ ...f, floor: f.floor === "" ? null : Number(f.floor), rubric }).then(onClose, () => {})}>Save</button>
      </>}>
      <div className="form-grid">
        <Field label="Label"><input type="text" value={f.label} onChange={(e) => setF({ ...f, label: e.target.value })} /></Field>
        <Field label="Minimum score to be ranked" hint="Empty for none"><input type="number" min={0} max={5} step={0.5} value={f.floor} onChange={(e) => setF({ ...f, floor: e.target.value })} /></Field>
        <Field label="Description" full><input type="text" value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field>
        <Field label="Who scores it">
          <select value={f.scored_by} onChange={(e) => setF({ ...f, scored_by: e.target.value as Criterion["scored_by"] })}>
            <option value="anyone">Claude or you</option><option value="me">You only</option>
          </select>
        </Field>
        <label className="check" style={{ alignSelf: "end" }}><input type="checkbox" checked={f.active} onChange={(e) => setF({ ...f, active: e.target.checked })} />In use</label>
        {["0", "1", "2", "3", "4", "5"].map((k) => (
          <Field key={k} label={`Rubric step ${k}`} full>
            <input type="text" value={rubric[k]} onChange={(e) => setRubric({ ...rubric, [k]: e.target.value })} placeholder={k === "2" || k === "4" ? "Optional: between the steps around it" : ""} />
          </Field>
        ))}
      </div>
    </Modal>
  );
}

function Gates({ s }: { s: SettingsResponse }) {
  const [editing, setEditing] = useState<GateCheck | null>(null);
  return (
    <Section title="Feasibility gate" aside="pass or fail, before any scoring">
      <div className="table-wrap">
        <table className="table">
          <tbody>
            {s.gate_checks.map((g) => (
              <tr key={g.key} style={{ opacity: g.active ? 1 : 0.55 }}>
                <td><div className="strong">{g.label}</div>{g.description && <div className="small muted">{g.description}</div>}</td>
                <td style={{ width: 150 }}><Badge>{g.mode === "computed" ? "Computed" : "Judged"}</Badge>{!g.active && <> <Badge tone="tone-warn">Off</Badge></>}</td>
                <td style={{ width: 90, textAlign: "right" }}><button className="btn btn-sm btn-ghost" onClick={() => setEditing(g)}>Edit</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {editing && <EditGate g={editing} onClose={() => setEditing(null)} />}
    </Section>
  );
}

function EditGate({ g, onClose }: { g: GateCheck; onClose: () => void }) {
  const [f, setF] = useState({ label: g.label, description: g.description ?? "", active: !!g.active });
  const save = useAction((b: object) => api.patch(`/api/gate-checks/${g.key}`, b), "Gate check saved");
  return (
    <Modal title="Edit gate check" onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!f.label.trim() || save.busy} onClick={() => save.run(f).then(onClose, () => {})}>Save</button>
      </>}>
      <div className="stack">
        <Field label="Check"><input type="text" value={f.label} onChange={(e) => setF({ ...f, label: e.target.value })} /></Field>
        <Field label="Description"><textarea value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field>
        <label className="check"><input type="checkbox" checked={f.active} onChange={(e) => setF({ ...f, active: e.target.checked })} />In use</label>
        {!f.active && <div className="callout warn small">Switching a check off means topics no longer need to pass it.</div>}
      </div>
    </Modal>
  );
}

function Appearance({ s }: { s: SettingsResponse }) {
  const saved = s.values.ui;
  const [ui, setUi] = useState(saved ?? {});
  useEffect(() => setUi(saved ?? {}), [saved]);
  const save = useAction((value: object) => api.put("/api/settings/ui", { value }));
  const choose = (change: object) => { const next = { ...ui, ...change }; setUi(next); applyLook(next); save.run(next).catch(() => {}); };
  const row = (key: "theme" | "colour" | "menu", label: string, options: Record<string, string>, fallback: string) => (
    <div role="radiogroup" aria-label={label}>
      <div className="label" style={{ marginBottom: 6 }}>{label}</div>
      <div className="row wrap">
        {Object.entries(options).map(([k, text]) => (
          <label key={k} className="check panel" style={{ flex: 1, whiteSpace: "nowrap" }}>
            <input type="radio" name={`look-${key}`} checked={(ui[key] ?? fallback) === k} onChange={() => choose({ [key]: k })} />
            {key === "colour" && <span className="swatch" data-colour={k} />}{text}
          </label>
        ))}
      </div>
    </div>
  );
  return (
    <Section title="Appearance">
      <div className="card stack loose">
        {row("theme", "Light or dark", { system: "Follow Windows", light: "Light", dark: "Dark" }, "system")}
        {row("colour", "Theme colour", COLOURS, "blue")}
        {row("menu", "Menu position", MENUS, "bottom")}
      </div>
    </Section>
  );
}

function OpenAlex({ s }: { s: SettingsResponse }) {
  const v = s.values.openalex ?? { enabled: true, email: "" };
  const plain = useProfile()?.plain;
  const [enabled, setEnabled] = useState(v.enabled);
  const [email, setEmail] = useState(v.email ?? "");
  const save = useAction((value: object) => api.put("/api/settings/openalex", { value }), "OpenAlex settings saved");
  return (
    <Section title="OpenAlex">
      <div className="card stack">
        <label className="check"><input type="checkbox" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} />Fetch publication counts{plain ? "" : " for gap metrics"}</label>
        <Field label="Contact email sent with requests" hint="OpenAlex serves identified callers faster."><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <div><button className="btn" disabled={save.busy} onClick={() => save.run({ enabled, email: email || null }).catch(() => {})}>Save</button></div>
      </div>
    </Section>
  );
}
