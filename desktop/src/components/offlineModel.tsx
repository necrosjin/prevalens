import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { OfflineModel } from "../api/types";
import { useAction } from "../lib/hooks";
import { Modal, Section } from "./ui";

export function useOfflineModel() {
  return useQuery<OfflineModel>({ queryKey: ["offline-model"], queryFn: () => api.get<OfflineModel>("/api/offline-model"),
    refetchInterval: (q) => (q.state.data?.state === "downloading" ? 1500 : false) });
}

const useModelAction = (done?: string) => useAction((action: string) => api.post<OfflineModel>("/api/offline-model", { action }), done);

const percent = (m: OfflineModel) => Math.floor((100 * m.done) / m.total);

const connectClaude = () => api.post<{ message: string }>("/api/claude", {});
const CLAUDE = ["You need the Claude desktop app, installed and opened once.", "What Claude reads from the app is sent to Anthropic.",
  "After connecting, quit Claude completely and open it again."];

/** The first start: work with Claude, or with the offline model. Closing it asks again on the next start. */
export function FirstChoice() {
  const { data } = useOfflineModel();
  const [later, setLater] = useState(false);
  const download = useModelAction("Downloading. You can carry on; Settings shows how far it is.");
  const choose = useModelAction();
  const claude = useAction((_: void) => connectClaude(), (r) => r.message);
  if (!data || later || data.choice || data.state !== "absent") return null;
  const busy = download.busy || choose.busy || claude.busy;
  return (
    <Modal title="How do you want to use the app?" subtitle="You can change this later in Settings." onClose={() => setLater(true)}>
      <div className="stack">
        <button className="card choice" disabled={busy} onClick={() => claude.run().then(() => choose.run("claude")).catch(() => {})}>
          <strong>Use it with Claude</strong>
          {["Connects the Claude desktop app to this app in one click.", "Claude searches papers, suggests scores and explains. The app checks what it does.",
            ...CLAUDE].map((x) => <span className="small muted" key={x}>• {x}</span>)}
        </button>
        {data.supported && (
          <button className="card choice" disabled={busy} onClick={() => download.run("download").catch(() => {})}>
            <strong>Use the offline model (1.6 GB download)</strong>
            {["Fills the aim, method and findings of more of your papers.", "Answers your questions about any page (Ask AI in the menu).",
              "Runs on this computer. Your papers are not sent anywhere.", "Needs about 3 GB of free memory while it works.",
              "It can be wrong. Check what it gives you."].map((x) => <span className="small muted" key={x}>• {x}</span>)}
          </button>
        )}
        <div><button className="link-btn small" disabled={busy} onClick={() => choose.run("manual").catch(() => {})}>Not now. I will use the app by hand.</button></div>
      </div>
    </Modal>
  );
}

/** Connect the Claude desktop app later, or again after the app's folder moved. */
export function ClaudeSettings() {
  const claude = useAction((_: void) => connectClaude(), (r) => r.message);
  return (
    <Section title="Claude Desktop">
      <div className="card stack">
        <ul className="help-list small muted">
          <li>Optional. Connects the Claude desktop app to this app, so Claude can search papers and suggest scores.</li>
          {CLAUDE.map((x) => <li key={x}>{x}</li>)}
        </ul>
        <div><button className="btn" disabled={claude.busy} onClick={() => claude.run().catch(() => {})}>Connect Claude Desktop</button></div>
      </div>
    </Section>
  );
}

export function OfflineModelSettings() {
  const { data: m } = useOfflineModel();
  const act = useModelAction();
  const [removing, setRemoving] = useState(false);
  if (!m) return null;
  const run = (action: string) => act.run(action).catch(() => {});
  return (
    <Section title="Offline model">
      <div className="card stack">
        <ul className="help-list small muted">
          <li>Optional. MiniCPM5-2B, a small language model that runs on this computer.</li>
          <li>It fills blanks in the findings table with sentences from the abstract.</li>
          <li>It answers questions about any page (Ask AI in the menu).</li>
          <li>It is downloaded from Hugging Face, and the program that runs it (llama.cpp) from GitHub.</li>
        </ul>
        {!m.supported ? <div>It needs 64-bit Windows for now. The rest of the app works without it.</div>
          : m.state === "ready" ? <div className="row between wrap"><span>Downloaded and ready. Use it from any findings table, or from Ask AI in the menu.</span>
            <button className="btn btn-sm" disabled={act.busy} onClick={() => setRemoving(true)}>Remove</button></div>
          : m.state === "downloading" ? <div className="stack">
            <progress value={m.done} max={m.total} aria-label="Download of the offline model" style={{ width: "100%" }} />
            <div className="row between"><span className="small">{percent(m)}% of 1.6 GB</span>
              <button className="btn btn-sm" disabled={act.busy} onClick={() => run("pause")}>Pause</button></div></div>
          : <div><button className="btn" disabled={act.busy} onClick={() => run("download")}>
            {m.done ? `Continue the download (${percent(m)}% done)` : "Download (1.6 GB)"}</button></div>}
        {m.error && m.state === "absent" && <div className="callout small" role="alert">{m.error}</div>}
      </div>
      {removing && <Modal title="Remove the offline model?" subtitle="This deletes the 1.6 GB download from this computer. Sentences it already picked stay in the findings table." onClose={() => setRemoving(false)}
        actions={<><button className="btn btn-ghost" onClick={() => setRemoving(false)}>Cancel</button>
          <button className="btn btn-primary" onClick={() => { setRemoving(false); void run("remove"); }}>Remove</button></>}>{null}</Modal>}
    </Section>
  );
}
