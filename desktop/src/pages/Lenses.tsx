import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, openExternal } from "../api/client";
import type { TopicStatus } from "../api/types";
import { Badge, Empty, ErrorBox, Field, KeyValues, Loading, Modal, PageHeader } from "../components/ui";
import { Icon } from "../components/Icon";
import { ROLE_LABEL, TOPIC_STATUS, splitCodes } from "../lib/format";
import { useAction, useData } from "../lib/hooks";
import { useProfile } from "../lib/profile";
import { useVocabulary } from "../components/research";

type ItemStatus = "to_verify" | "verified" | "promising" | "dropped";
interface Hint { role?: string; question_type?: string; design?: string; measure?: string; unit?: string }
interface Item {
  id: number; code: string; lens_key: string; name: string; description: string | null; why_it_matters: string | null;
  examples: string | null; framing_hint: Hint; status: ItemStatus; evidence_note: string | null; origin: "starter" | "added";
  archived: number; created_by: string; updated_at: string; topic_count: number; paper_count: number; source_count: number;
}
interface Lens { key: string; label: string; prefix: string; question: string; description: string; items: Item[]; status_counts: Record<ItemStatus, number> }
interface ItemDetail extends Item {
  lens: { key: string; label: string; question: string };
  papers: { code: string; title: string; year: number | null; evidence_type: string; role: string; note: string | null }[];
  sources: SourceLink[];
  topics: { code: string; title: string; status: TopicStatus }[];
}
interface SourceLink { code: string; kind: string; title: string; issuer: string | null; year: number | null; url: string | null; verified: number; role: string; note: string | null }
interface Source { code: string; kind: string; title: string; issuer: string | null; year: number | null; url: string | null; access: string | null; note: string | null; verified: number; created_by: string; link_count: number }
interface Idea {
  title: string; framing: Record<string, string>; anchors: string[]; why: string[]; context: string[]; notes: string[];
  existing_topics: { code: string; title: string }[]; can_create: boolean;
}

export const ITEM_STATUS: Record<ItemStatus, { label: string; tone: string; help: string }> = {
  to_verify: { label: "To verify", tone: "", help: "Not checked yet" },
  verified: { label: "Verified", tone: "tone-info", help: "Checked; real, but not chosen" },
  promising: { label: "Promising", tone: "tone-ok", help: "Checked and chosen: topics can be built on it" },
  dropped: { label: "Dropped", tone: "tone-bad", help: "Checked and rejected" },
};
const KINDS: Record<string, string> = { policy: "Policy or plan", priority_list: "Priority list", dataset: "Dataset", report: "Report",
  supervisor: "Supervisor's work", expert: "Expert advice", news: "News", other: "Other" };
const SOURCE_ROLES: Record<string, string> = { supports_need: "Shows the need", names_gap: "Names the gap", priority: "Makes it a priority",
  data_access: "Gives data access", method: "Method", context: "Background" };
const FIELD_LABEL: Record<string, string> = { question_type: "Question type", design: "Design", measure: "Measure", unit: "Unit",
  exposure: "Exposure", population: "Population", outcome: "Outcome", setting: "Setting" };

const STATUS_ORDER: ItemStatus[] = ["verified", "promising", "dropped", "to_verify"];

/** A thin bar showing how many items are verified, promising, dropped and still to check. */
function StatusBar({ counts }: { counts: Record<ItemStatus, number> }) {
  return (
    <div className="seg" aria-hidden="true">
      {STATUS_ORDER.map((k) => counts[k] > 0 && <span key={k} className={k === "to_verify" ? "to-verify" : k} style={{ flex: counts[k] }} />)}
    </div>
  );
}

export function LensesPage() {
  const { data, isLoading, error } = useData<{ lenses: Lens[]; status_counts: Record<ItemStatus, number> }>(["lenses"], "/api/lenses");
  const [tab, setTab] = useState<string>("");
  const [open, setOpen] = useState<string | null>(null);
  const [picked, setPicked] = useState<string[]>([]);
  const [text, setText] = useState("");
  const [only, setOnly] = useState<ItemStatus | "">("");
  const [modal, setModal] = useState<null | "idea" | "add" | "source">(null);
  if (isLoading) return <div className="page"><Loading /></div>;
  if (error || !data) return <div className="page"><ErrorBox error={error} /></div>;
  const current = tab || data.lenses[0]?.key || "sources";
  const lens = data.lenses.find((l) => l.key === current);
  const allItems = data.lenses.flatMap((l) => l.items);
  const toggle = (code: string) => setPicked(picked.includes(code) ? picked.filter((c) => c !== code) : [...picked, code]);
  const choose = (key: string) => { setTab(key); setOpen(null); setText(""); setOnly(""); };
  const words = text.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const items = (lens?.items ?? []).filter((it) => (!only || it.status === only)
    && words.every((w) => [it.code, it.name, it.description].join(" ").toLowerCase().includes(w)));
  const total = Object.values(data.status_counts).reduce((a, b) => a + b, 0);
  const checked = total - data.status_counts.to_verify;
  return (
    <div className="page lenses-page">
      <PageHeader kicker="Research" title="Topic lenses"
        subtitle="Seven more ways into a topic besides the topic map. Check each item as you would a cell. A topic can be built on any promising item, and the strongest often combine a cause, a group and a method."
        actions={<>
          <button className="btn" onClick={() => setModal("source")}><Icon name="plus" size={15} />Add a source</button>
          {lens && <button className="btn btn-primary" onClick={() => setModal("add")}><Icon name="plus" size={15} />Add item</button>}
        </>} />

      <div className="lens-overview card">
        <div className="lens-overview-text">
          <span className="stat-value">{checked}<span className="muted" style={{ fontSize: 18 }}> / {total}</span></span>
          <span className="small muted">items checked across all lenses</span>
        </div>
        <div style={{ flex: 1 }}>
          <StatusBar counts={data.status_counts} />
          <div className="seg-legend lens-legend">
            {STATUS_ORDER.map((k) => <span key={k}><i className={k === "to_verify" ? "to-verify" : k} />{ITEM_STATUS[k].label} <strong>{data.status_counts[k]}</strong></span>)}
          </div>
        </div>
      </div>

      <div className="lens-picker" role="tablist" aria-label="Lenses">
        {data.lenses.map((l) => {
          const n = l.items.length; const done = n - l.status_counts.to_verify;
          return (
            <button key={l.key} role="tab" aria-selected={current === l.key} className={`lens-tile ${current === l.key ? "active" : ""}`} onClick={() => choose(l.key)}>
              <span className="row between"><span className="lens-tile-name">{l.label}</span><span className="mono tiny muted">{l.prefix}</span></span>
              <StatusBar counts={l.status_counts} />
              <span className="tiny muted">{done} of {n} checked{l.status_counts.promising ? ` · ${l.status_counts.promising} promising` : ""}</span>
            </button>
          );
        })}
        <button role="tab" aria-selected={current === "sources"} className={`lens-tile ${current === "sources" ? "active" : ""}`} onClick={() => choose("sources")}>
          <span className="lens-tile-name">Other sources</span>
          <span className="tiny muted">Plans, priority lists, datasets and reports that are not papers</span>
        </button>
      </div>

      {current === "sources" ? <SourcesTab /> : lens && (
        <div className="lens-split">
          <div className="stack">
            <div className="callout small"><strong>{lens.question}</strong> {lens.description}</div>
            <div className="toolbar" style={{ marginBottom: 0 }}>
              <input type="search" className="search-input" placeholder={`Search ${lens.label.toLowerCase()}…`} value={text} onChange={(e) => setText(e.target.value)} />
              <div className="chip-group" role="group" aria-label="Show only">
                <button className={`chip ${only === "" ? "on" : ""}`} onClick={() => setOnly("")}>All {lens.items.length}</button>
                {(Object.keys(ITEM_STATUS) as ItemStatus[]).map((k) => lens.status_counts[k] > 0 && (
                  <button key={k} className={`chip ${only === k ? "on" : ""}`} onClick={() => setOnly(only === k ? "" : k)}>{ITEM_STATUS[k].label} {lens.status_counts[k]}</button>
                ))}
              </div>
            </div>
            <div className="tiny muted">Click an item to read it. Tick items in different lenses to combine them into a topic idea.</div>
            <div className="lens-list card">
              {items.length ? items.map((it) => (
                <div key={it.code} className={`lens-row ${open === it.code ? "open" : ""}`} onClick={() => setOpen(it.code)}
                  role="button" tabIndex={0} onKeyDown={(e) => { if (e.key === "Enter") setOpen(it.code); }}>
                  <label className="lens-pick" onClick={(e) => e.stopPropagation()} title="Use in a topic idea">
                    <input type="checkbox" checked={picked.includes(it.code)} onChange={() => toggle(it.code)} aria-label={`Use ${it.code} in a topic idea`} />
                  </label>
                  <div className="lens-row-main">
                    <div><span className="mono muted tiny">{it.code}</span> <span className="lens-row-name">{it.name}</span>
                      {it.origin === "added" && <span className="tiny muted"> · added</span>}</div>
                    {it.description && <div className="small muted clamp-1">{it.description}</div>}
                  </div>
                  <div className="lens-row-side">
                    {it.paper_count + it.source_count > 0 && <span className="tiny muted" title="Papers and sources linked"><Icon name="papers" size={12} /> {it.paper_count + it.source_count}</span>}
                    {it.topic_count > 0 && <span className="tiny muted" title="Topics built on it"><Icon name="topics" size={12} /> {it.topic_count}</span>}
                    <Badge tone={ITEM_STATUS[it.status].tone} dot>{ITEM_STATUS[it.status].label}</Badge>
                  </div>
                </div>
              )) : <div className="small muted" style={{ padding: 16 }}>No item matches.</div>}
            </div>
          </div>
          <div className="lens-detail">
            {open ? <ItemPanel code={open} /> : (
              <div className="card lens-empty">
                <Icon name="lens" size={28} />
                <div className="card-title">Pick an item</div>
                <div className="small muted">See what it is, why it could matter, and the evidence for it. Change its status when the papers or
                  sources say so.</div>
              </div>
            )}
          </div>
        </div>
      )}
      {picked.length > 0 && (
        <div className="idea-bar">
          <span className="strong nowrap">Topic idea from {picked.length} {picked.length === 1 ? "item" : "items"}</span>
          <div className="row wrap" style={{ gap: 6, flex: 1 }}>
            {picked.map((c) => {
              const it = allItems.find((i) => i.code === c);
              return <span key={c} className={`idea-chip ${it?.status === "promising" ? "promising" : ""}`} title={it?.name}>
                <span className="mono">{c}</span> {it?.name}<button onClick={() => toggle(c)} aria-label={`Remove ${c}`}>×</button></span>;
            })}
          </div>
          <button className="btn btn-ghost btn-sm" onClick={() => setPicked([])}>Clear</button>
          <button className="btn btn-primary" onClick={() => setModal("idea")}>Build topic idea</button>
        </div>
      )}
      {modal === "idea" && <IdeaModal items={picked} onClose={() => setModal(null)} />}
      {modal === "add" && lens && <AddItemModal lens={lens} onClose={() => setModal(null)} />}
      {modal === "source" && <AddSourceModal onClose={() => setModal(null)} />}
    </div>
  );
}

// ------------------------------------------------------------------ one item
function ItemPanel({ code }: { code: string }) {
  const { data: it, isLoading, error } = useData<ItemDetail>(["lens-item", code], `/api/lens-items/${code}`);
  const [modal, setModal] = useState<null | "status" | "notes" | "papers" | "source">(null);
  if (isLoading) return <Loading />;
  if (error || !it) return <ErrorBox error={error} />;
  const hint = Object.entries(it.framing_hint).filter(([k]) => k !== "role");
  return (
    <div className="stack">
      <div className="card">
        <div className="row"><span className="mono muted">{it.code}</span><span className="spacer" /><Badge tone={ITEM_STATUS[it.status].tone} dot>{ITEM_STATUS[it.status].label}</Badge></div>
        <h3 className="card-title" style={{ fontSize: 20, margin: "8px 0 12px" }}>{it.name}</h3>
        <KeyValues rows={[
          ["What it is", it.description], ["Why it could matter", it.why_it_matters], ["Example topics", it.examples],
          ["In a research question", hint.length ? hint.map(([k, v]) => `${FIELD_LABEL[k] ?? k}: ${String(v).replace(/_/g, " ")}`).join(" · ") : it.framing_hint.role ? `Usually the ${it.framing_hint.role}` : null],
          ["What the checking found", it.evidence_note],
        ]} />
        {it.origin === "starter" && it.status === "to_verify" && <div className="callout warn small" style={{ marginTop: 10 }}>A starter item: its text is a prompt, not evidence. Check it with papers or sources before marking it promising.</div>}
        <div className="row wrap" style={{ marginTop: 12, gap: 6 }}>
          <button className="btn btn-sm" onClick={() => setModal("status")}>Change status</button>
          <button className="btn btn-sm" onClick={() => setModal("notes")}><Icon name="edit" size={13} />Edit</button>
          <button className="btn btn-sm" onClick={() => setModal("papers")}><Icon name="link" size={13} />Link papers</button>
          <button className="btn btn-sm" onClick={() => setModal("source")}><Icon name="link" size={13} />Link a source</button>
        </div>
      </div>
      <div className="card small">
        <div className="kicker">Evidence</div>
        {it.papers.length + it.sources.length === 0 && <div className="muted" style={{ marginTop: 6 }}>No papers or sources yet.</div>}
        {it.papers.map((p) => <div key={p.code + p.role} style={{ marginTop: 6 }}><Link className="mono" to={`/papers/${p.code}`}>{p.code}</Link> {p.title} <Badge>{ROLE_LABEL[p.role as keyof typeof ROLE_LABEL] ?? p.role}</Badge></div>)}
        {it.sources.map((s) => <SourceLine key={s.code + s.role} s={s} />)}
      </div>
      <div className="card small">
        <div className="kicker">Topics built on it</div>
        {it.topics.length ? it.topics.map((t) => <div key={t.code} style={{ marginTop: 6 }}><Link className="mono" to={`/topics/${t.code}`}>{t.code}</Link> {t.title} <span className="muted">· {TOPIC_STATUS[t.status]}</span></div>)
          : <div className="muted" style={{ marginTop: 6 }}>None yet.</div>}
      </div>
      {modal === "status" && <StatusModal it={it} onClose={() => setModal(null)} />}
      {modal === "notes" && <NotesModal it={it} onClose={() => setModal(null)} />}
      {modal === "papers" && <LinkPapersModal it={it} onClose={() => setModal(null)} />}
      {modal === "source" && <LinkSourceModal target={{ item: it.code }} onClose={() => setModal(null)} />}
    </div>
  );
}

function SourceLine({ s }: { s: SourceLink }) {
  return (
    <div style={{ marginTop: 6 }}>
      <span className="mono">{s.code}</span> {s.url ? <a href="#" onClick={(e) => { e.preventDefault(); openExternal(s.url!); }}>{s.title}</a> : s.title}
      {s.issuer && <span className="muted"> · {s.issuer}{s.year ? `, ${s.year}` : ""}</span>} <Badge>{SOURCE_ROLES[s.role] ?? s.role}</Badge>
      {!s.verified && <Badge tone="tone-warn" title="Not yet checked against the source itself">not checked</Badge>}
    </div>
  );
}

function StatusModal({ it, onClose }: { it: ItemDetail; onClose: () => void }) {
  const [status, setStatus] = useState<ItemStatus>(it.status);
  const [reason, setReason] = useState("");
  const [note, setNote] = useState(it.evidence_note ?? "");
  const save = useAction((b: object) => api.patch(`/api/lens-items/${it.code}`, b), "Status changed");
  return (
    <Modal title={`Status of ${it.code}`} subtitle={it.name} onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={status === it.status || !reason.trim() || save.busy}
          onClick={() => save.run({ status, reason, evidence_note: note || null }).then(onClose, () => {})}>Save</button>
      </>}>
      <div className="stack">
        <div className="row wrap">
          {(Object.keys(ITEM_STATUS) as ItemStatus[]).map((k) => (
            <label key={k} className="check panel" style={{ flex: "1 1 40%" }}>
              <input type="radio" checked={status === k} onChange={() => setStatus(k)} />
              <span><strong>{ITEM_STATUS[k].label}</strong><br /><span className="small muted">{ITEM_STATUS[k].help}</span></span>
            </label>
          ))}
        </div>
        <Field label="Reason" hint="What the evidence showed. Recorded in the history."><textarea value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
        <Field label="What the checking found" hint="Kept on the item, e.g. which papers or sources."><textarea value={note} onChange={(e) => setNote(e.target.value)} /></Field>
      </div>
    </Modal>
  );
}

function NotesModal({ it, onClose }: { it: ItemDetail; onClose: () => void }) {
  const [f, setF] = useState({ name: it.name, description: it.description ?? "", why_it_matters: it.why_it_matters ?? "", examples: it.examples ?? "" });
  const save = useAction((b: object) => api.patch(`/api/lens-items/${it.code}`, b), "Item saved");
  const archive = useAction(() => api.patch(`/api/lens-items/${it.code}`, { archived: !it.archived }), it.archived ? "Restored" : "Archived");
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  return (
    <Modal wide title={`Edit ${it.code}`} onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={() => archive.run(undefined).then(onClose, () => {})} title="Hide it from the lists; nothing is deleted">{it.archived ? "Restore" : "Archive"}</button>
        <span className="spacer" />
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={f.name.trim().length < 3 || save.busy} onClick={() => save.run(f).then(onClose, () => {})}>Save</button>
      </>}>
      <div className="form-grid">
        <Field label="Name" full><input type="text" value={f.name} onChange={set("name")} /></Field>
        <Field label="What it is" full><textarea value={f.description} onChange={set("description")} /></Field>
        <Field label="Why it could matter" full><textarea value={f.why_it_matters} onChange={set("why_it_matters")} /></Field>
        <Field label="Example topics" full><textarea value={f.examples} onChange={set("examples")} /></Field>
      </div>
    </Modal>
  );
}

function LinkPapersModal({ it, onClose }: { it: ItemDetail; onClose: () => void }) {
  const [codes, setCodes] = useState("");
  const [role, setRole] = useState("supports_need");
  const [note, setNote] = useState("");
  const save = useAction((b: object) => api.post(`/api/lens-items/${it.code}/papers`, b), "Papers linked");
  return (
    <Modal title={`Link papers to ${it.code}`} subtitle="Use paper codes from the library, e.g. P-0012." onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!splitCodes(codes).length || save.busy}
          onClick={() => save.run({ papers: splitCodes(codes), role, note: note || null }).then(onClose, () => {})}>Link</button>
      </>}>
      <div className="stack">
        <Field label="Paper codes"><input type="text" value={codes} onChange={(e) => setCodes(e.target.value)} placeholder="P-0003, P-0012" /></Field>
        <Field label="How the papers bear on it">
          <select value={role} onChange={(e) => setRole(e.target.value)}>{Object.entries(ROLE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
        </Field>
        <Field label="Note (optional)"><input type="text" value={note} onChange={(e) => setNote(e.target.value)} /></Field>
      </div>
    </Modal>
  );
}

export function LinkSourceModal({ target, onClose }: { target: { item?: string; topic?: string }; onClose: () => void }) {
  const sources = useData<Source[]>(["sources"], "/api/sources");
  const [code, setCode] = useState("");
  const [role, setRole] = useState("supports_need");
  const [note, setNote] = useState("");
  const [adding, setAdding] = useState(false);
  const plain = useProfile()?.plain;
  const save = useAction((b: object) => api.post(`/api/sources/${code}/links`, b), "Source linked");
  if (adding) return <AddSourceModal onClose={() => setAdding(false)} />;
  return (
    <Modal title={`Link a source to ${target.item ?? target.topic}`} subtitle="Sources that are not papers: plans, priority lists, datasets, reports." onClose={onClose}
      actions={<>
        {plain && <button className="btn" onClick={() => setAdding(true)}><Icon name="plus" size={15} />Add a source</button>}
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!code || save.busy} onClick={() => save.run({ ...target, role, note: note || null }).then(onClose, () => {})}>Link</button>
      </>}>
      <div className="stack">
        {sources.data && !sources.data.length ? <div className="callout small">No sources yet. Add one with "Add a source"{plain ? " below" : " on the Topic lenses page"}.</div> : (
          <Field label="Source">
            <select value={code} onChange={(e) => setCode(e.target.value)}>
              <option value="">Choose…</option>
              {(sources.data ?? []).map((s) => <option key={s.code} value={s.code}>{s.code} · {s.title}</option>)}
            </select>
          </Field>
        )}
        <Field label="Role"><select value={role} onChange={(e) => setRole(e.target.value)}>{Object.entries(SOURCE_ROLES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
        <Field label="Note (optional)" hint="For a plan or list, the part that matters (a page or section)."><input type="text" value={note} onChange={(e) => setNote(e.target.value)} /></Field>
      </div>
    </Modal>
  );
}

function AddItemModal({ lens, onClose }: { lens: Lens; onClose: () => void }) {
  const [f, setF] = useState({ name: "", description: "", why_it_matters: "", examples: "" });
  const add = useAction((b: object) => api.post<{ code: string }>(`/api/lenses/${lens.key}/items`, b), (r) => `Added ${r.code}`);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const role = ({ causes: "exposure", groups: "population", health_system: "setting", data: "data", methods: "method", cost: "economic" } as Record<string, string>)[lens.key] ?? "context";
  return (
    <Modal wide title={`Add to ${lens.label}`} subtitle={lens.question} onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={f.name.trim().length < 3 || add.busy}
          onClick={() => add.run({ ...f, framing_hint: { role } }).then(onClose, () => {})}>Add</button>
      </>}>
      <div className="form-grid">
        <Field label="Name" full><input type="text" value={f.name} onChange={set("name")} /></Field>
        <Field label="What it is" full><textarea value={f.description} onChange={set("description")} /></Field>
        <Field label="Why it could matter" full><textarea value={f.why_it_matters} onChange={set("why_it_matters")} /></Field>
        <Field label="Example topics" full><textarea value={f.examples} onChange={set("examples")} /></Field>
      </div>
    </Modal>
  );
}

// ------------------------------------------------------------------ sources
function SourcesTab() {
  const { data, isLoading } = useData<Source[]>(["sources"], "/api/sources");
  const check = useAction((b: { code: string; verified: boolean }) => api.patch(`/api/sources/${b.code}`, { verified: b.verified }), "Saved");
  if (isLoading) return <Loading />;
  if (!data?.length) return <Empty title="No other sources yet">Plans, priority lists, datasets and reports that support a lens item or topic. Add one with "Add a source".</Empty>;
  return (
    <div className="table-wrap">
      <table className="table">
        <thead><tr><th>Code</th><th>Source</th><th>Kind</th><th>Linked</th><th>Checked</th></tr></thead>
        <tbody>{data.map((s) => (
          <tr key={s.code}>
            <td className="mono">{s.code}</td>
            <td>{s.url ? <a href="#" onClick={(e) => { e.preventDefault(); openExternal(s.url!); }}>{s.title}</a> : s.title}
              <div className="small muted">{[s.issuer, s.year].filter(Boolean).join(", ")}{s.access ? ` · access: ${s.access}` : ""}</div>
              {s.note && <div className="small">{s.note}</div>}
              <div className="tiny muted">added</div></td>
            <td className="small">{KINDS[s.kind] ?? s.kind}</td>
            <td className="num">{s.link_count}</td>
            <td><label className="check small"><input type="checkbox" checked={!!s.verified} onChange={(e) => check.run({ code: s.code, verified: e.target.checked }).catch(() => {})} />checked against the source</label></td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}

function AddSourceModal({ onClose }: { onClose: () => void }) {
  const [f, setF] = useState({ kind: "policy", title: "", issuer: "", year: "", url: "", access: "", note: "" });
  const add = useAction((b: object) => api.post<{ code: string }>("/api/sources", b), (r) => `Added ${r.code}`);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  return (
    <Modal wide title="Add a source" subtitle="Something that is not a paper: a national plan, a priority list, a dataset, a report, your supervisor's work." onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={f.title.trim().length < 4 || add.busy}
          onClick={() => add.run({ ...f, year: f.year ? Number(f.year) : null }).then(onClose, () => {})}>Add</button>
      </>}>
      <div className="form-grid">
        <Field label="Kind"><select value={f.kind} onChange={set("kind")}>{Object.entries(KINDS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
        <Field label="Year"><input type="number" value={f.year} onChange={set("year")} /></Field>
        <Field label="Title" full><input type="text" value={f.title} onChange={set("title")} /></Field>
        <Field label="Issued or held by"><input type="text" value={f.issuer} onChange={set("issuer")} /></Field>
        <Field label="Link" hint="Where it can be checked (https://…)"><input type="text" value={f.url} onChange={set("url")} /></Field>
        <Field label="Access (for datasets)" full hint="Who holds it and how to get permission"><input type="text" value={f.access} onChange={set("access")} /></Field>
        <Field label="Note" full><textarea value={f.note} onChange={set("note")} /></Field>
      </div>
    </Modal>
  );
}

// ------------------------------------------------------------------ topic idea
function IdeaModal({ items, onClose }: { items: string[]; onClose: () => void }) {
  const [outcome, setOutcome] = useState("");
  const [place, setPlace] = useState("");
  const [cell, setCell] = useState("");
  const [idea, setIdea] = useState<Idea | null>(null);
  const [title, setTitle] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const nav = useNavigate();
  const vocab = useVocabulary().data?.design;
  const label = (k: string, v: string): string => {
    if (!vocab) return v.replace(/_/g, " ");
    if (k === "question_type") return vocab.question_types[v]?.label ?? v;
    if (k === "design") return vocab.designs[v]?.label ?? v;
    if (k === "measure") return vocab.measures[v] ?? v;
    if (k === "unit") return vocab.units[v] ?? v;
    return v;
  };
  const create = useAction((b: object) => api.post<{ code: string }>("/api/ideas/create", b), (r) => `Created ${r.code}`);
  const preview = () => {
    setErr(null);
    api.post<Idea>("/api/ideas/preview", { items, outcome: outcome || null, place: place || null, cell: cell || null })
      .then((r) => { setIdea(r); setTitle(r.title); }, (e: Error) => setErr(e.message));
  };
  return (
    <Modal wide title="Build a topic idea" subtitle={`From ${items.join(", ")}. Nothing is saved until you press Create.`} onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn" onClick={preview}>{idea ? "Update draft" : "Draft it"}</button>
        <button className="btn btn-primary" disabled={!idea || !idea.can_create || title.trim().length < 5 || create.busy}
          title={idea && !idea.can_create ? "Needs at least one promising item or a promising cell" : undefined}
          onClick={() => create.run({ items, title, outcome: outcome || null, place: place || null, cell: cell || null })
            .then((r) => { onClose(); nav(`/topics/${r.code}`); }, () => {})}>Create topic</button>
      </>}>
      <div className="stack">
        <div className="form-grid">
          <Field label="Outcome" hint="The disease, infection or result you would measure, e.g. ESBL E. coli carriage"><input type="text" value={outcome} onChange={(e) => setOutcome(e.target.value)} /></Field>
          <Field label="Place" hint="e.g. a province, a district or a group of farms"><input type="text" value={place} onChange={(e) => setPlace(e.target.value)} /></Field>
          <Field label="Disease-map cell (optional)" hint="e.g. GI-I, if the topic also fits a cell"><input type="text" value={cell} onChange={(e) => setCell(e.target.value.toUpperCase())} /></Field>
        </div>
        {err && <div className="callout bad small">{err}</div>}
        {idea && (
          <>
            <Field label="Title (edit it into your own words)"><input type="text" value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
            <div className="card small">
              <div className="kicker">The research question would start as</div>
              <KeyValues rows={Object.entries(idea.framing).map(([k, v]) => [FIELD_LABEL[k] ?? k, label(k, v)])} />
              <div className="tiny muted" style={{ marginTop: 6 }}>You finish it on the topic's Question & design tab, where the design check runs.</div>
            </div>
            {idea.why.length > 0 && <div className="small"><div className="kicker">Why these items</div>{idea.why.map((w, i) => <div key={i} style={{ marginTop: 4 }}>{w}</div>)}</div>}
            {idea.existing_topics.length > 0 && <div className="callout warn small">Already a topic with these items: {idea.existing_topics.map((t) => `${t.code} ${t.title}`).join("; ")}.</div>}
            {idea.notes.map((n, i) => <div key={i} className={`callout ${i === 0 && !idea.can_create ? "warn" : ""} small`}>{n}</div>)}
          </>
        )}
      </div>
    </Modal>
  );
}

export function LensChips({ items }: { items: { code: string; name: string; status: string }[] }) {
  if (!items.length) return null;
  return <span className="row wrap" style={{ gap: 4 }}>{items.map((i) => <Badge key={i.code} tone={i.status === "promising" ? "tone-ok" : ""} title={i.name}>{i.code} {i.name}</Badge>)}</span>;
}

