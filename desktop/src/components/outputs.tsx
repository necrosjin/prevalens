import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { OpportunityList, TopicCard, TopicOutput } from "../api/types";
import { Badge, Empty, KeyValues, Section } from "./ui";
import { Icon } from "./Icon";
import { date, pkr } from "../lib/format";
import { useAction, useData } from "../lib/hooks";
import { OpportunityModal, daysLeftText } from "../pages/Opportunities";

const KINDS: Record<string, string> = {
  paper: "Research paper", review: "Review paper", conference: "Conference talk", poster: "Poster", dataset: "Dataset",
  code: "Code or tool", protocol: "Protocol", policy_brief: "Policy brief", thesis_chapter: "Thesis chapter", other: "Other",
};
const STATUSES = ["planned", "drafting", "submitted", "accepted", "published", "dropped"];

/** What the topic should produce beyond the thesis, and the funding and calls that could support it. */
export function OutputsFundingTab({ t }: { t: TopicCard }) {
  return (
    <div className="stack">
      <OutputsPlan t={t} />
      <Funding t={t} />
    </div>
  );
}

function OutputsPlan({ t }: { t: TopicCard }) {
  const blank = (): TopicOutput => ({ kind: "paper", title: "", target: "", due: "", status: "planned", notes: "" });
  const [items, setItems] = useState<TopicOutput[]>(() => t.outputs.map((o) => ({ ...o })));
  const [dirty, setDirty] = useState(false);
  const save = useAction((outputs: object[]) => api.put(`/api/topics/${t.code}/outputs`, { outputs }), "Outputs plan saved");
  const update = (i: number, patch: Partial<TopicOutput>) => { setItems(items.map((o, j) => (j === i ? { ...o, ...patch } : o))); setDirty(true); };
  return (
    <Section title="Outputs plan" aside="what the topic should produce beyond the thesis"
      actions={<>
        <button className="btn btn-sm" onClick={() => { setItems([...items, blank()]); setDirty(true); }}><Icon name="plus" size={14} />Add output</button>
        <button className="btn btn-sm btn-primary" disabled={!dirty || save.busy || items.some((o) => !o.title.trim())}
          onClick={() => save.run(items.map(({ kind, title, target, due, status, notes }) => ({ kind, title, target: target || null, due: due || null, status, notes: notes || null })))
            .then(() => setDirty(false), () => {})}>Save plan</button>
      </>}>
      <p className="small muted" style={{ marginTop: 0 }}>A topic that yields a paper, a dataset or a talk as well as the thesis is worth
        more to you and to a supervisor. The plan appears in the final-three report. Keep it realistic for one student.</p>
      {!items.length ? <Empty title="No outputs planned">Add the paper you would aim for, and anything else the work could produce.</Empty> : (
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Kind</th><th>Title</th><th>Journal, venue or audience</th><th>When</th><th>Status</th><th /></tr></thead>
            <tbody>
              {items.map((o, i) => (
                <tr key={i}>
                  <td style={{ width: 150 }}><select value={o.kind} onChange={(e) => update(i, { kind: e.target.value })}>{Object.entries(KINDS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></td>
                  <td><input type="text" value={o.title} onChange={(e) => update(i, { title: e.target.value })} /></td>
                  <td style={{ width: 200 }}><input type="text" value={o.target ?? ""} onChange={(e) => update(i, { target: e.target.value })} /></td>
                  <td style={{ width: 110 }}><input type="text" value={o.due ?? ""} onChange={(e) => update(i, { due: e.target.value })} placeholder="month 10" /></td>
                  <td style={{ width: 120 }}><select value={o.status} onChange={(e) => update(i, { status: e.target.value })}>{STATUSES.map((s) => <option key={s} value={s}>{s[0].toUpperCase() + s.slice(1)}</option>)}</select></td>
                  <td style={{ width: 44 }}><button className="btn btn-sm btn-ghost" title="Remove" onClick={() => { setItems(items.filter((_, j) => j !== i)); setDirty(true); }}><Icon name="x" size={14} /></button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Section>
  );
}

function Funding({ t }: { t: TopicCard }) {
  const list = useData<OpportunityList>(["opportunities", false], "/api/opportunities");
  const [adding, setAdding] = useState(false);
  const b = t.budget;
  return (
    <Section title="Funding and opportunities" aside={`${t.opportunities.length} linked`}
      actions={<button className="btn btn-sm" disabled={!list.data} onClick={() => setAdding(true)}><Icon name="plus" size={14} />Add for this topic</button>}>
      <div className="grid grid-2">
        <div className="card">
          <KeyValues rows={[
            ["Thesis budget", b.applies === false ? "No limit applies" : b.base !== null ? pkr(b.base) : "not set"],
            ["Secured funding for this topic", b.secured ? pkr(b.secured) : "none"],
            ["Ceiling used in the budget check", b.applies === false ? "No budget check" : b.total !== null ? <strong>{pkr(b.total)}</strong> : "not set"],
          ]} />
          <div className="small muted" style={{ marginTop: 10 }}>Only funding marked secured counts. If one grant is linked to several topics it
            counts for each, because only one topic will be chosen.</div>
        </div>
        <div className="stack">
          {!t.opportunities.length ? <Empty title="Nothing linked">Link grants, calls or conferences from the <Link to="/opportunities">Opportunities</Link> page.</Empty> :
            t.opportunities.map((o) => (
              <div className="panel" key={o.code}>
                <div className="row between"><strong>{o.title}</strong><Badge tone={o.status === "secured" ? "tone-ok" : ""}>{o.status_label}</Badge></div>
                <div className="small muted">{o.kind_label}{o.amount_pkr !== null && <> · {pkr(o.amount_pkr)}</>}{o.deadline && <> · {date(o.deadline)} ({daysLeftText(o.days_left)})</>}</div>
              </div>
            ))}
        </div>
      </div>
      {adding && list.data && <OpportunityModal list={list.data} topic={t.code} onClose={() => setAdding(false)} />}
    </Section>
  );
}
