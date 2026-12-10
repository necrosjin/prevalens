import type { ReactNode } from "react";
import { api, openExternal, openPath } from "../api/client";
import type { Backup, Paths } from "../api/types";
import { Badge, Empty, Loading, PageHeader, Section } from "../components/ui";
import { dateTime } from "../lib/format";
import { Icon } from "../components/Icon";
import { useAction, useData, useToast } from "../lib/hooks";

export function DataPage() {
  const paths = useData<Paths>(["paths"], "/api/data/paths");
  const backups = useData<Backup[]>(["backups"], "/api/data/backups");
  const toast = useToast();
  const backup = useAction(() => api.post<{ path: string }>("/api/data/backup", { label: "manual" }), "Backup made");
  const exportAs = useAction((format: "json" | "csv") => api.post<{ path: string }>("/api/data/export", { format }), (r) => `Exported to ${r.path}`);
  const hub = useAction(() => api.post<{ unchanged: boolean }>("/api/data/hub"),
    (r) => (r.unchanged ? "Thesis Hub is already up to date" : "Thesis Hub rewritten from the database"));
  const open = async (p?: string) => {
    if (!p) return;
    const msg = await openPath(p);
    if (msg) toast(msg, "error");
  };
  const p = paths.data;
  return (
    <div className="page">
      <PageHeader kicker="Studio · Data and backups" title="Your data, safe and portable"
        subtitle="Everything lives in one database file inside Thesis\studio\data. It is backed up automatically each day (the last 14 are kept) and before any upgrade." />
      <div className="grid grid-3">
        <Tile title="Back up now" text="A full copy of the database, kept until you delete it." icon="data"
          action={<button className="btn btn-primary" disabled={backup.busy} onClick={() => backup.run(undefined).catch(() => {})}>Back up</button>} />
        <Tile title="Export" text="The whole database as one JSON file, or one spreadsheet-ready CSV per table." icon="external"
          action={<div className="row">
            <button className="btn" disabled={exportAs.busy} onClick={() => exportAs.run("json").catch(() => {})}>JSON</button>
            <button className="btn" disabled={exportAs.busy} onClick={() => exportAs.run("csv").catch(() => {})}>CSV</button>
            <button className="btn btn-ghost" onClick={() => open(p?.exports)}><Icon name="folder" size={15} />Open folder</button>
          </div>} />
        {p?.has_hub && <Tile title="Thesis Hub" text="The static one-page hub is rewritten from the database whenever the app closes. Rewrite it now, or open it." icon="overview"
          action={<div className="row">
            <button className="btn" disabled={hub.busy} onClick={() => hub.run(undefined).catch(() => {})}>Rewrite</button>
            <button className="btn btn-ghost" onClick={() => open(p?.hub_html)}><Icon name="external" size={15} />Open</button>
          </div>} />}
      </div>
      <BackupRoutine />
      <Section title="Folders">
        <div className="row wrap">
          <button className="btn" onClick={() => open(p?.thesis)}><Icon name="folder" size={15} />Data folder</button>
          <button className="btn" onClick={() => open(p?.papers)}><Icon name="folder" size={15} />Papers folder</button>
          <button className="btn" onClick={() => open(p?.backups)}><Icon name="folder" size={15} />Backups</button>
        </div>
      </Section>
      <Section title="Backups" aside={`${backups.data?.length ?? 0}`}>
        {backups.isLoading ? <Loading /> : !backups.data?.length ? <Empty title="No backups yet" /> : (
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>File</th><th className="num">Size</th><th>Made</th></tr></thead>
              <tbody>
                {backups.data.map((b) => (
                  <tr key={b.name}>
                    <td className="mono">{b.name}</td>
                    <td className="num">{(b.size / 1024).toFixed(0)} KB</td>
                    <td>{new Date(b.modified * 1000).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="small muted" style={{ marginTop: 10 }}>To restore a backup, close the app and copy the backup file over data\thesis_studio.db.</div>
      </Section>
    </div>
  );
}

interface RoutineStep { step: string; ok: boolean; skipped?: boolean; detail?: string }
interface RoutineStatus { at: string; finished: string; ok: boolean; steps: RoutineStep[] }
interface BackupStatus { last: RoutineStatus | null; task: string; time: string; offsite_url: string | null; offsite_ready: boolean }

function BackupRoutine() {
  const { data } = useData<BackupStatus>(["backup-status"], "/api/data/backup-status");
  const run = useAction(() => api.post<RoutineStatus>("/api/data/backup-routine"),
    (r) => (r.ok ? "Backup routine finished: all steps OK" : "Backup routine finished with a problem; see below"));
  const last = data?.last;
  const stale = last ? (Date.now() - new Date(last.at).getTime()) / 36e5 > 36 : true;
  return (
    <Section title="Daily backup routine" aside={data ? `every day at ${data.time}, by Windows Task Scheduler` : undefined}
      actions={<button className="btn btn-primary" disabled={run.busy} onClick={() => run.run(undefined).catch(() => {})}>
        {run.busy ? "Running…" : "Run it now"}</button>}>
      <div className="card stack">
        {!last ? (
          <div className="callout warn small">The routine has not run yet. Press "Run it now", or wait for the scheduled run.</div>
        ) : (
          <>
            <div className="row">
              <Badge tone={last.ok ? "tone-ok" : "tone-bad"} dot>{last.ok ? "All steps OK" : "Problem"}</Badge>
              <span className="small ink-2">Last run {dateTime(last.at)}</span>
              {stale && <Badge tone="tone-warn">more than a day and a half ago</Badge>}
            </div>
            <div className="stack tight">
              {last.steps.map((s) => (
                <div key={s.step} className="row small top">
                  <Badge tone={s.skipped ? "" : s.ok ? "tone-ok" : "tone-bad"}>{s.skipped ? "Skipped" : s.ok ? "OK" : "Failed"}</Badge>
                  <span className="strong" style={{ width: 140 }}>{s.step}</span>
                  <span className="ink-2" style={{ flex: 1 }}>{s.detail}</span>
                </div>
              ))}
            </div>
          </>
        )}
        <div className="small muted">
          Local copies are checked for integrity and kept 14 days, then weekly for 8 weeks, then monthly for a year.
          {data?.offsite_ready ? (
            <>
              The off-site copy is a readable snapshot pushed each day to your private git repository
              {data.offsite_url && <> (<button className="link-btn" onClick={() => openExternal(data.offsite_url!)}>open it</button>)</>}.
              Git keeps every day's version.
            </>
          ) : (
            <>An off-site copy is optional and not set up: the README explains how to add a private git repository for it.</>
          )}
          To restore, see the README ("Backups and restore").
        </div>
      </div>
    </Section>
  );
}

function Tile({ title, text, icon, action }: { title: string; text: string; icon: string; action: ReactNode }) {
  return (
    <div className="card stack" style={{ justifyContent: "space-between" }}>
      <div>
        <div className="row" style={{ color: "var(--accent)" }}><Icon name={icon} size={20} /></div>
        <h3 className="card-title" style={{ marginTop: 10 }}>{title}</h3>
        <p className="small ink-2" style={{ margin: "6px 0 0" }}>{text}</p>
      </div>
      <div>{action}</div>
    </div>
  );
}
