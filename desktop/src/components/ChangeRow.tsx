// One row of the change log, as shown on a topic's History tab.
import { useState } from "react";
import type { Change } from "../api/types";
import { dateTime } from "../lib/format";
import { describe } from "../lib/hooks";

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
