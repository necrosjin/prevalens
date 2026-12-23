import { useState } from "react";
import { Link } from "react-router-dom";
import { api, openExternal } from "../api/client";
import type { Opportunity, OpportunityList } from "../api/types";
import { Badge, Empty, ErrorBox, Field, Loading, Modal, PageHeader } from "../components/ui";
import { Icon } from "../components/Icon";
import { currency, pkr, splitCodes } from "../lib/format";
import { useAction, useData } from "../lib/hooks";
import { useProfile } from "../lib/profile";

const STATUS_TONE: Record<string, string> = {
  watching: "", preparing: "tone-warn", submitted: "tone-accent", secured: "tone-ok", unsuccessful: "tone-bad", closed: "",
};

export function daysLeftText(days: number | null): string {
  if (days === null) return "";
  if (days < 0) return `closed ${-days} day${days === -1 ? "" : "s"} ago`;
  if (days === 0) return "closes today";
  return `${days} day${days === 1 ? "" : "s"} left`;
}

const OPEN = new Set(["watching", "preparing", "submitted"]);

/** Soonest deadline first; open ones without a deadline next; finished ones (secured, unsuccessful, closed) last. */
function order(a: Opportunity, b: Opportunity): number {
  const rank = (o: Opportunity) => (!OPEN.has(o.status) ? 2 : o.deadline && (o.days_left ?? 0) >= 0 ? 0 : 1);
  return rank(a) - rank(b) || (a.deadline ?? "9999").localeCompare(b.deadline ?? "9999") || a.code.localeCompare(b.code);
}

export function OpportunitiesPage() {
  const plain = useProfile()?.plain;
  const [archived, setArchived] = useState(false);
  const [kind, setKind] = useState("");
  const [status, setStatus] = useState("");
  const { data, isLoading, error } = useData<OpportunityList>(["opportunities", archived], `/api/opportunities${archived ? "?archived=1" : ""}`);
  const [editing, setEditing] = useState<Opportunity | "new" | null>(null);
  const items = [...(data?.items ?? [])].sort(order);
  const shown = items.filter((o) => (!kind || o.kind === kind) && (!status || o.status === status));
  const count = (k: "kind" | "status", v: string) => items.filter((o) => o[k] === v).length;
  const next = items.find((o) => OPEN.has(o.status) && o.days_left != null && o.days_left >= 0);
  const secured = items.filter((o) => o.status === "secured").reduce((n, o) => n + (o.amount_pkr ?? 0), 0);
  return (
    <div className="page">
      <PageHeader kicker="Topics · Opportunities" title="Funding, calls and deadlines"
        subtitle={`Grants, scholarships, conferences, calls for papers${plain ? " and training" : ", training and lab access"} that could support a topic. Link each one to the topics it fits. Funding you mark secured raises that topic's budget ceiling; deadlines in the next two months show on the Overview.`}
        actions={<button className="btn btn-primary" onClick={() => setEditing("new")}><Icon name="plus" size={15} />Add opportunity</button>} />
      {isLoading ? <Loading /> : error ? <ErrorBox error={error} /> : !items.length ? (
        <Empty title="No opportunities yet" action={<button className="btn" onClick={() => setEditing("new")}>Add the first one</button>}>
          Add a grant, scholarship or conference you have seen, or ask the research chat to look for some (it must give the
          link, and only you can mark funding secured).</Empty>
      ) : (
        <>
          <div className="opp-summary card">
            <div><span className="kicker">Next deadline</span>
              {next ? <><strong className={next.days_left! <= 14 ? "deadline-soon" : ""}>{daysLeftText(next.days_left)}</strong>
                <span className="small muted clamp-1">{next.title}</span></> : <strong className="muted">None coming up</strong>}</div>
            <div><span className="kicker">Open</span><strong>{items.filter((o) => OPEN.has(o.status)).length}</strong><span className="small muted">watching, preparing or submitted</span></div>
            <div><span className="kicker">Secured</span><strong>{secured ? pkr(secured) : count("status", "secured")}</strong><span className="small muted">{count("status", "secured")} secured</span></div>
          </div>
          <div className="paper-filters card">
            <div className="chip-group">
              <span className="filter-label">Status</span>
              <button className={`chip ${status === "" ? "on" : ""}`} onClick={() => setStatus("")}>Any</button>
              {Object.entries(data!.statuses).map(([k, v]) => count("status", k) > 0 && (
                <button key={k} className={`chip ${status === k ? "on" : ""}`} onClick={() => setStatus(status === k ? "" : k)}>{v} {count("status", k)}</button>))}
              <span className="spacer" />
              <label className="check small"><input type="checkbox" checked={archived} onChange={(e) => setArchived(e.target.checked)} />Show archived</label>
            </div>
            <div className="chip-group">
              <span className="filter-label">Kind</span>
              <button className={`chip ${kind === "" ? "on" : ""}`} onClick={() => setKind("")}>Any</button>
              {Object.entries(data!.kinds).map(([k, v]) => count("kind", k) > 0 && (
                <button key={k} className={`chip ${kind === k ? "on" : ""}`} onClick={() => setKind(kind === k ? "" : k)}>{v} {count("kind", k)}</button>))}
            </div>
          </div>
          {!shown.length ? <Empty title="Nothing matches">Try another filter.</Empty> : (
            <div className="opp-list">
              {shown.map((o) => <OppLine key={o.code} o={o} onEdit={() => setEditing(o)} />)}
            </div>
          )}
        </>
      )}
      {editing && data && <OpportunityModal list={data} existing={editing === "new" ? undefined : editing} onClose={() => setEditing(null)} />}
    </div>
  );
}

function OppLine({ o, onEdit }: { o: Opportunity; onEdit: () => void }) {
  const d = o.deadline ? new Date(o.deadline + "T00:00:00") : null;
  const soon = o.days_left != null && o.days_left >= 0 && o.days_left <= 14 && OPEN.has(o.status);
  return (
    <div className={`opp card ${o.archived ? "is-archived" : ""} ${!OPEN.has(o.status) ? "is-done" : ""}`}>
      <div className={`opp-date ${soon ? "soon" : ""}`}>
        {d ? <><span className="opp-day">{d.getDate()}</span><span className="opp-month">{d.toLocaleString("en-GB", { month: "short", year: "numeric" })}</span>
          {o.days_left != null && OPEN.has(o.status) && <span className="opp-left">{daysLeftText(o.days_left)}</span>}</>
          : <span className="opp-month">No deadline</span>}
      </div>
      <div className="opp-main">
        <div className="row wrap" style={{ gap: 6 }}>
          <Badge>{o.kind_label}</Badge>
          <Badge tone={STATUS_TONE[o.status]}>{o.status_label}</Badge>
          <span className="mono tiny muted">{o.code}</span>
        </div>
        <div className="opp-title">{o.title}</div>
        {o.provider && <div className="small muted">{o.provider}</div>}
        {o.eligibility && <div className="small ink-2 clamp-2">{o.eligibility}</div>}
        <div className="row wrap small" style={{ gap: 8 }}>
          <span className="muted">For</span>
          {o.topics.length ? o.topics.map((t) => <Link key={t} className="mono" to={`/topics/${t}`}>{t}</Link>) : <span className="muted">no topic linked yet</span>}
        </div>
      </div>
      <div className="opp-side">
        {o.amount_pkr !== null && <span className="opp-amount">{pkr(o.amount_pkr)}</span>}
        <div className="row" style={{ gap: 6 }}>
          {o.url && <button className="btn btn-sm" onClick={() => openExternal(o.url!)}><Icon name="external" size={13} />Open</button>}
          <button className="btn btn-sm btn-ghost" onClick={onEdit} title="Edit"><Icon name="edit" size={14} />Edit</button>
        </div>
      </div>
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
