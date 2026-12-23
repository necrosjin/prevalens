import { useState } from "react";
import { api } from "../api/client";
import type { GapMetricsView, Level, NoveltyCheck } from "../api/types";
import { Badge, Field, Meter, Modal } from "./ui";
import { Icon } from "./Icon";
import { ago, date } from "../lib/format";
import { useAction } from "../lib/hooks";
import { useProfile } from "../lib/profile";

export const LEVEL_TONE: Record<Level, string> = { high: "tone-ok", medium: "tone-warn", low: "tone-bad" };
export const LEVEL_LABEL: Record<Level, string> = { high: "High", medium: "Medium", low: "Low" };

export function ConfidenceBadge({ level, title }: { level: Level; title?: string }) {
  return <Badge tone={LEVEL_TONE[level]} title={title}>{LEVEL_LABEL[level]}</Badge>;
}

const COUNT_LABELS: [string, string][] = [
  ["total", "All works"], ["pk", "With an author in your country"], ["south_asia", "With an author in your world region"],
  ["recent5", "Last 5 years"], ["prior5", "The 5 before"], ["reviews_recent", "Reviews, last 5 years"],
  ["preprints_recent", "Preprints, last 2 years"], ["method", "With your methods"],
];

/** OpenAlex counts and the novelty signal for a topic or a cell, with a refresh form. */
export function GapMetricsCard({ target, metrics, noveltyScore }: {
  target: { topic?: string; cell?: string }; metrics: GapMetricsView | null; noveltyScore?: number | null;
}) {
  const [editing, setEditing] = useState(false);
  const [disputing, setDisputing] = useState(false);
  const path = target.topic ? `/api/topics/${target.topic}/gap-metrics` : `/api/cells/${target.cell}/gap-metrics`;
  const dispute = useAction((b: object) => api.post<GapMetricsView>(`${path}/dispute`, b), "Saved");
  const refresh = useAction((b: object) => api.post<GapMetricsView>(path, b), "Counts fetched from OpenAlex");
  const gap = metrics?.novelty_signal != null && noveltyScore != null ? Math.abs(noveltyScore - metrics.novelty_signal) : null;
  return (
    <div className="card stack">
      <div className="row between">
        <div className="kicker">Publication counts · OpenAlex</div>
        <div className="row">
          {metrics && <button className="btn btn-sm" disabled={refresh.busy} onClick={() => refresh.run({}).catch(() => {})}>
            {refresh.busy ? "Fetching…" : "Refresh"}</button>}
          <button className="btn btn-sm btn-ghost" onClick={() => setEditing(true)}><Icon name="edit" size={14} />{metrics ? "Query" : "Set query"}</button>
        </div>
      </div>
      {!metrics ? (
        <div className="small muted">No counts yet. Give an OpenAlex query (titles and abstracts; AND, OR, quotes work) to see how crowded
          this is, globally and in your country.</div>
      ) : (
        <>
          <div className="panel small">
            <div className="muted tiny">Query that produced these counts (titles and abstracts)</div>
            <div className="mono" style={{ marginTop: 2, wordBreak: "break-word" }}>{metrics.query_core}</div>
            {metrics.query_method && <div className="mono muted tiny" style={{ marginTop: 4 }}>Methods: {metrics.query_method}</div>}
          </div>
          {(metrics.query_warnings ?? []).map((w) => <div key={w} className="callout warn small">{w}</div>)}
          {metrics.disputed && (
            <div className="callout bad small"><strong>Disputed.</strong> {metrics.dispute_reason}
              <div className="tiny muted" style={{ marginTop: 4 }}>Marked {ago(metrics.disputed_at ?? "")}. The ranking does not use a disputed signal.</div></div>
          )}
          {metrics.no_score ? <div className="callout warn small">{metrics.no_score}</div> : metrics.novelty_signal != null && (
          <div className="row" style={{ alignItems: "flex-end", gap: 18, opacity: metrics.disputed ? 0.55 : 1 }}>
            <div>
              <div className="score-big" style={{ fontSize: 34, textDecoration: metrics.disputed ? "line-through" : undefined }}>
                {metrics.novelty_signal}<small> / 5</small></div>
              <div className="small muted">novelty signal{metrics.disputed ? " (disputed)" : ", one source"}</div>
            </div>
            <div style={{ flex: 1 }}>
              <div className="small ink-2" style={{ marginBottom: 4 }}>Saturation {Math.round((metrics.saturation ?? 0) * 100)}%</div>
              <Meter value={(metrics.saturation ?? 0) * 100} />
            </div>
          </div>)}
          {gap != null && gap >= 2 && (
            <div className="callout warn small">Your novelty score ({noveltyScore}) is {gap} away from this signal. Explain the difference
              in the score's justification, or reconsider the query or the score. Until then novelty confidence drops a level.</div>
          )}
          <div style={{ display: "grid", gridTemplateColumns: "1fr auto", gap: "4px 14px", fontSize: 13 }}>
            {COUNT_LABELS.map(([k, label]) => metrics.counts[k] != null && (
              <div key={k} style={{ display: "contents" }}><span className="muted">{label}</span><span className="strong" style={{ textAlign: "right" }}>{metrics.counts[k]!.toLocaleString("en-US")}</span></div>
            ))}
          </div>
          <div className="row between">
            <div className="tiny muted">Fetched {ago(metrics.fetched_at)}. One source only: check it across sources before trusting it.</div>
            {metrics.novelty_signal == null && !metrics.no_score ? null : metrics.disputed
              ? <button className="btn btn-sm btn-ghost" disabled={dispute.busy} onClick={() => dispute.run({ disputed: false }).catch(() => {})}>Clear dispute</button>
              : <button className="btn btn-sm btn-ghost" onClick={() => setDisputing(true)}>Mark disputed</button>}
          </div>
        </>
      )}
      {disputing && <DisputeModal busy={dispute.busy} onClose={() => setDisputing(false)}
        onSave={(reason) => dispute.run({ reason, disputed: true }).then(() => setDisputing(false), () => {})} />}
      {editing && <QueryModal metrics={metrics} onClose={() => setEditing(false)}
        onSave={(b) => refresh.run(b).then(() => setEditing(false), () => {})} busy={refresh.busy} />}
    </div>
  );
}

function QueryModal({ metrics, onClose, onSave, busy }: { metrics: GapMetricsView | null; onClose: () => void; onSave: (b: object) => void; busy: boolean }) {
  const [core, setCore] = useState(metrics?.query_core ?? "");
  const [method, setMethod] = useState(metrics?.query_method ?? "");
  const plain = useProfile()?.plain;
  return (
    <Modal title="OpenAlex query" subtitle={`Matched against titles and abstracts. Make it as specific as the topic${plain ? "" : ": pathogen, host, setting"}.`}
      onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!core.trim() || busy} onClick={() => onSave({ core, method: method || null })}>
          {busy ? "Fetching…" : "Save and fetch"}</button>
      </>}>
      <div className="stack">
        <Field label="Core query" hint={plain ? 'Example: "online learning" AND (schools OR universities)' : 'Example: salmonella AND poultry AND (market OR "live bird")'}>
          <input type="text" value={core} onChange={(e) => setCore(e.target.value)} />
        </Field>
        {!plain && <Field label="With your methods (e.g. GIS, AI, sequencing)" hint={'Example: salmonella AND poultry AND (GIS OR spatial OR "machine learning")'}>
          <input type="text" value={method} onChange={(e) => setMethod(e.target.value)} />
        </Field>}
      </div>
    </Modal>
  );
}

function DisputeModal({ onClose, onSave, busy }: { onClose: () => void; onSave: (reason: string) => void; busy: boolean }) {
  const [reason, setReason] = useState("");
  return (
    <Modal title="Mark the novelty signal disputed" onClose={onClose}
      subtitle="Use this when other sources contradict it. The counts stay as they are; the ranking stops using the signal."
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!reason.trim() || busy} onClick={() => onSave(reason)}>Mark disputed</button>
      </>}>
      <Field label="Why" hint="Which source disagrees and by how much, for example the cross-source check N-002">
        <textarea value={reason} onChange={(e) => setReason(e.target.value)} />
      </Field>
    </Modal>
  );
}

/** The latest cross-source novelty check (run from the research chat with check_novelty). */
export function NoveltyCheckCard({ check }: { check: NoveltyCheck }) {
  return (
    <div className="card stack" style={{ marginTop: 12 }}>
      <div className="row between">
        <div className="kicker">Novelty across sources · {check.code}</div>
        <span className="tiny muted">{date(check.created_at)}</span>
      </div>
      <div className={`callout small ${check.disagreement.length || !check.sources.some((s) => s.comparable && s.total) ? "warn" : ""}`}>{check.headline}</div>
      <div className="mono tiny" style={{ wordBreak: "break-word" }}>{check.query}</div>
      <table className="table" style={{ fontSize: 12.5 }}>
        <thead><tr><th>Source</th><th className="num">Works</th><th className="num">{check.home.country ?? "Home"}</th><th className="num">Region</th></tr></thead>
        <tbody>
          {check.sources.map((s) => (
            <tr key={s.key} title={s.scope}>
              <td>{s.source}{!s.comparable && <span className="muted tiny"> (not compared)</span>}</td>
              {s.status === "ok" ? <>
                <td className="num">{s.total?.toLocaleString("en-US") ?? "—"}</td>
                <td className="num">{s.home_total ?? "—"}</td>
                <td className="num">{s.region_total ?? "—"}</td>
              </> : <td colSpan={3} className="small" style={{ color: "var(--bad)" }}>{s.error}</td>}
            </tr>
          ))}
        </tbody>
      </table>
      {check.disagreement.length > 1 && <ul className="small" style={{ margin: 0, paddingLeft: 18 }}>
        {check.disagreement.slice(1).map((d) => <li key={d}>{d}</li>)}</ul>}
      {check.sources.every((s) => s.status !== "ok")
        ? <div className="small" style={{ color: "var(--bad)" }}>No source answered, so this check has no result and its searches do
            not count as disconfirmation. Run the check again.</div>
        : <div className="tiny muted">{check.overlap.union} different records among the first results; {check.overlap.in_every_source} in every
            compared source. {check.overlap.note}</div>}
      <div className="tiny muted">Not machine-queryable: {check.not_machine_queryable.map((m) =>
        `${m.source} (last manual sweep ${m.last_manual_sweep ? date(m.last_manual_sweep) : "never"})`).join("; ")}.</div>
    </div>
  );
}
