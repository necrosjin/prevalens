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

/** The first start: download the offline model, or work without it. Closing it asks again on the next start. */
export function FirstChoice() {
  const { data } = useOfflineModel();
  const [later, setLater] = useState(false);
  const download = useModelAction("Downloading. You can carry on; Settings shows how far it is.");
  const manual = useModelAction();
  if (!data || later || !data.supported || data.choice || data.state !== "absent") return null;
  const busy = download.busy || manual.busy;
  return (
    <Modal title="How do you want to use the app?" subtitle="You can change this later in Settings." onClose={() => setLater(true)}>
      <div className="stack">
        <button className="card choice" disabled={busy} onClick={() => download.run("download").catch(() => {})}>
          <strong>Download the offline model (1.6 GB)</strong>
          {["Fills the aim, method and findings of more of your papers.", "Answers your questions about any page (Ask AI in the menu).",
            "Runs on this computer. Your papers are not sent anywhere.", "Needs about 3 GB of free memory while it works.",
            "It can be wrong. Check what it gives you."].map((x) => <span className="small muted" key={x}>• {x}</span>)}
        </button>
        <button className="card choice" disabled={busy} onClick={() => manual.run("manual").catch(() => {})}>
          <strong>Use the app manually</strong>
          {["No download.", "Everything else works the same.", "Simple word rules fill what they can, and you write the rest."]
            .map((x) => <span className="small muted" key={x}>• {x}</span>)}
        </button>
      </div>
    </Modal>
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
