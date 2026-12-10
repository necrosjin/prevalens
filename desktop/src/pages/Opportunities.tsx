import { useState } from "react";
import { Link } from "react-router-dom";
import { api, openExternal } from "../api/client";
import type { Opportunity, OpportunityList } from "../api/types";
import { Badge, Empty, ErrorBox, Field, Loading, Modal, PageHeader } from "../components/ui";
import { Icon } from "../components/Icon";
import { currency, date, pkr, splitCodes } from "../lib/format";
import { useAction, useData } from "../lib/hooks";

const STATUS_TONE: Record<string, string> = {
  watching: "", preparing: "tone-warn", submitted: "tone-accent", secured: "tone-ok", unsuccessful: "tone-bad", closed: "",
};

export function daysLeftText(days: number | null): string {
  if (days === null) return "";
  if (days < 0) return `closed ${-days} day${days === -1 ? "" : "s"} ago`;
  if (days === 0) return "closes today";
  return `${days} day${days === 1 ? "" : "s"} left`;
}

export function OpportunitiesPage() {
  const [archived, setArchived] = useState(false);
  const { data, isLoading, error } = useData<OpportunityList>(["opportunities", archived], `/api/opportunities${archived ? "?archived=1" : ""}`);
  const [editing, setEditing] = useState<Opportunity | "new" | null>(null);
  return (
    <div className="page">
      <PageHeader kicker="Topics · Opportunities" title="Funding, calls and deadlines"
        subtitle="Grants, scholarships, conferences, calls for papers, training and lab access that could support a topic. Link each one to the topics it fits. Funding you mark secured raises that topic's budget ceiling in the budget check; deadlines in the next two months show on the Overview."
        actions={<>
          <label className="check small"><input type="checkbox" checked={archived} onChange={(e) => setArchived(e.target.checked)} />Show archived</label>
          <button className="btn btn-primary" onClick={() => setEditing("new")}><Icon name="plus" size={15} />Add opportunity</button>
        </>} />
      {isLoading ? <Loading /> : error ? <ErrorBox error={error} /> : !data?.items.length ? (
        <Empty title="No opportunities yet">Add a grant, scholarship or conference you have seen, or ask the research chat to look for
          some (it must give the link, and only you can mark funding secured).</Empty>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Deadline</th><th>Opportunity</th><th>Kind</th><th className="num">Amount</th><th>Status</th><th>Topics</th><th /></tr></thead>
            <tbody>
              {data.items.map((o) => (
                <tr key={o.code} style={o.archived ? { opacity: 0.55 } : undefined}>
                  <td className="nowrap" style={{ width: 130 }}>
                    {o.deadline ? date(o.deadline) : <span className="muted">No deadline</span>}
                    {o.days_left !== null && o.status !== "secured" && (
                      <div className={`tiny ${o.days_left >= 0 && o.days_left <= 14 ? "deadline-soon" : "muted"}`}>{daysLeftText(o.days_left)}</div>)}
                  </td>
                  <td>
                    <div>{o.title}</div>
                    <div className="small muted">
                      <span className="mono">{o.code}</span>{o.provider && <> · {o.provider}</>}
                      {o.url && <> · <a href={o.url} onClick={(e) => { e.preventDefault(); openExternal(o.url!); }}>open link</a></>}
                    </div>
                    {o.eligibility && <div className="small" style={{ marginTop: 4 }}>{o.eligibility}</div>}
                  </td>
                  <td className="small">{o.kind_label}</td>
                  <td className="num nowrap">{o.amount_pkr !== null ? pkr(o.amount_pkr) : <span className="muted">—</span>}</td>
                  <td><Badge tone={STATUS_TONE[o.status]}>{o.status_label}</Badge></td>
                  <td className="small">{o.topics.length ? o.topics.map((t, i) => <span key={t}>{i > 0 && ", "}<Link className="mono" to={`/topics/${t}`}>{t}</Link></span>) : <span className="muted">none</span>}</td>
                  <td><button className="btn btn-sm btn-ghost" onClick={() => setEditing(o)} title="Edit"><Icon name="edit" size={14} /></button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {editing && data && <OpportunityModal list={data} existing={editing === "new" ? undefined : editing} onClose={() => setEditing(null)} />}
    </div>
  );
}

export function OpportunityModal({ list, existing, onClose, topic }: { list: OpportunityList; existing?: Opportunity; onClose: () => void; topic?: string }) {
  const [f, setF] = useState({
    title: existing?.title ?? "", kind: existing?.kind ?? "funding", provider: existing?.provider ?? "", url: existing?.url ?? "",
    amount_pkr: existing?.amount_pkr != null ? String(existing.amount_pkr) : "", deadline: existing?.deadline ?? "",
    status: existing?.status ?? "watching", eligibility: existing?.eligibility ?? "", notes: existing?.notes ?? "",
    topics: existing ? existing.topics.join(", ") : (topic ?? ""),
  });
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const save = useAction(async (b: Record<string, unknown>) => {
    const { topics, ...fields } = b as { topics: string[] } & Record<string, unknown>;
    if (!existing) return api.post("/api/opportunities", { ...fields, topics });
    await api.patch(`/api/opportunities/${existing.code}`, fields);
    for (const t of topics.filter((x) => !existing.topics.includes(x))) await api.post(`/api/opportunities/${existing.code}/topics`, { topic: t });
    for (const t of existing.topics.filter((x) => !topics.includes(x))) await api.post(`/api/opportunities/${existing.code}/topics`, { topic: t, unlink: true });
    return null;
  }, existing ? "Opportunity saved" : "Opportunity added");
  const archive = useAction(() => api.patch(`/api/opportunities/${existing!.code}`, { archived: !existing!.archived }), "Saved");
  return (
    <Modal title={existing ? `Edit ${existing.code}` : "Add an opportunity"} onClose={onClose} wide
      subtitle="Check the deadline, amount and eligibility on the provider's own page."
      actions={<>
        {existing && <button className="btn btn-ghost" onClick={() => archive.run(undefined).then(onClose, () => {})}>{existing.archived ? "Restore" : "Archive"}</button>}
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!f.title.trim() || save.busy}
          onClick={() => save.run({
            title: f.title, kind: f.kind, provider: f.provider || null, url: f.url || null,
            amount_pkr: f.amount_pkr === "" ? null : Number(f.amount_pkr), deadline: f.deadline || null, status: f.status,
            eligibility: f.eligibility || null, notes: f.notes || null, topics: splitCodes(f.topics),
          }).then(onClose, () => {})}>Save</button>
      </>}>
      <div className="form-grid">
        <Field label="Title" full><input type="text" value={f.title} onChange={set("title")} /></Field>
        <Field label="Kind"><select value={f.kind} onChange={set("kind")}>{Object.entries(list.kinds).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
        <Field label="Status" hint="Secured funding raises the budget ceiling of the linked topics">
          <select value={f.status} onChange={set("status")}>{Object.entries(list.statuses).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
        <Field label="Provider" hint="Funder, organiser or partner"><input type="text" value={f.provider} onChange={set("provider")} /></Field>
        <Field label="Link"><input type="text" value={f.url} onChange={set("url")} placeholder="https://" /></Field>
        <Field label={`Amount (${currency() || "your currency"})`}><input type="number" value={f.amount_pkr} onChange={set("amount_pkr")} /></Field>
        <Field label="Deadline"><input type="date" value={f.deadline} onChange={set("deadline")} /></Field>
        <Field label="Topics it could support" hint="Topic codes, e.g. T-003, T-007" full><input type="text" value={f.topics} onChange={set("topics")} /></Field>
        <Field label="Eligibility" full><textarea value={f.eligibility} onChange={set("eligibility")} /></Field>
        <Field label="Notes" full><textarea value={f.notes} onChange={set("notes")} /></Field>
      </div>
    </Modal>
  );
}
