import { useState } from "react";
import { qs } from "../api/client";
import type { Change } from "../api/types";
import { Empty, ErrorBox, Loading, PageHeader } from "../components/ui";
import { dateTime } from "../lib/format";
import { describe, useData } from "../lib/hooks";

export function HistoryPage() {
  const [actor, setActor] = useState("");
  const [entity, setEntity] = useState("");
  const { data, isLoading, error } = useData<Change[]>(["history", actor, entity], `/api/history${qs({ actor, entity, limit: 500 })}`);
  return (
    <div className="page">
      <PageHeader kicker="Studio · History" title="Who changed what, and why"
        subtitle="Every write is recorded, whether made in the app, through the research chat or by the import. Nothing is deleted." />
      <div className="toolbar">
        <select value={actor} onChange={(e) => setActor(e.target.value)}>
          <option value="">Everyone</option><option value="me">You</option><option value="claude">Claude</option><option value="import">Import</option>
        </select>
        <select value={entity} onChange={(e) => setEntity(e.target.value)}>
          <option value="">Everything</option>
          {["topic", "score", "gate_result", "cost_breakdown", "paper", "gap", "evidence_link", "search", "cell", "decision", "open_question", "setting", "weight_set", "criterion", "phase", "meeting"].map((e) =>
            <option key={e} value={e}>{e.replace(/_/g, " ")}</option>)}
        </select>
        <span className="spacer" />
        {data && <span className="muted small">{data.length} changes</span>}
      </div>
      {isLoading ? <Loading /> : error ? <ErrorBox error={error} /> : !data?.length ? <Empty title="No changes match" /> : (
        <div className="stack tight">{data.map((c) => <ChangeRow key={c.id} c={c} />)}</div>
      )}
    </div>
  );
}

export function ChangeRow({ c }: { c: Change }) {
  const [open, setOpen] = useState(false);
  const keys = [...new Set([...Object.keys(c.before ?? {}), ...Object.keys(c.after ?? {})])];
  return (
    <div className="card flat" style={{ padding: "10px 14px" }}>
      <div className="row" style={{ cursor: keys.length ? "pointer" : "default" }} onClick={() => setOpen(!open)}>
        <span style={{ flex: 1 }}>{describe(c)}</span>
        {c.source && <span className="small muted">from {c.source}</span>}
        <span className="small muted nowrap">{dateTime(c.at)}</span>
      </div>
      {c.reason && <div className="small ink-2" style={{ marginTop: 6 }}>Reason: {c.reason}</div>}
      {open && keys.length > 0 && (
        <div className="diff" style={{ marginTop: 10 }}>
          {keys.map((k) => (
            <div key={k} style={{ display: "contents" }}>
              <span className="k">{k}</span>
              <span>
                {c.before && k in c.before && <span className="old">{fmt(c.before[k])}</span>}
                {c.before && k in c.before && c.after && k in c.after && " → "}
                {c.after && k in c.after && <span className="new">{fmt(c.after[k])}</span>}
              </span>
            </div>
          ))}
          <span className="k">via</span><span className="muted">{c.channel}{c.tool ? ` · ${c.tool}` : ""}</span>
        </div>
      )}
    </div>
  );
}

function fmt(v: unknown): string {
  if (v === null || v === undefined || v === "") return "∅";
  if (typeof v === "object") return JSON.stringify(v);
  return String(v);
}
