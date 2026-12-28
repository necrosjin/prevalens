import { useEffect, useState, type FormEvent } from "react";
import { Link, useLocation } from "react-router-dom";
import { api } from "../api/client";
import { helpFor, OPEN_HELP, type PageHelp as Help } from "../lib/help";
import { useToast } from "../lib/hooks";
import { Icon } from "./Icon";
import { useOfflineModel } from "./offlineModel";
import { Modal } from "./ui";

/** What the offline model reads to answer a question: this page's help and nothing of the student's work. */
const asText = (h: Help) => [h.what, h.can.length && `You can: ${h.can.join(" ")}`,
  h.steps.length && `First steps: ${h.steps.map((s, i) => `${i + 1}. ${s}`).join(" ")}`,
  h.know.length && `Good to know: ${h.know.join(" ")}`].filter(Boolean).join(" ");

/** Help for the page you are on, one click away in the menu. With the offline model it also answers questions. */
export function PageHelp() {
  const [open, setOpen] = useState(false);
  const { data: model } = useOfflineModel();
  useEffect(() => {
    const show = () => setOpen(true);
    window.addEventListener(OPEN_HELP, show);
    return () => window.removeEventListener(OPEN_HELP, show);
  }, []);
  return (
    <>
      <button className="qs-btn help-btn" onClick={() => setOpen(true)} title="Help with this page">
        <Icon name="questions" size={15} />
        <span>{model?.state === "ready" ? "Ask AI" : "Help"}</span>
      </button>
      {open && <HelpPanel onClose={() => setOpen(false)} />}
    </>
  );
}

function Points({ title, items, numbered = false }: { title: string; items: string[]; numbered?: boolean }) {
  if (!items.length) return null;
  const List = numbered ? "ol" : "ul";
  return (
    <section>
      <h4 className="help-head">{title}</h4>
      <List className="help-list">{items.map((x) => <li key={x}>{x}</li>)}</List>
    </section>
  );
}

function HelpPanel({ onClose }: { onClose: () => void }) {
  const help = helpFor(useLocation().pathname);
  const { data: model } = useOfflineModel();
  const toast = useToast();
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [reply, setReply] = useState<{ question: string; answer: string } | null>(null);
  const ask = async (q: string) => {
    if (!q.trim() || busy) return;
    setBusy(true);
    try {
      const r = await api.post<{ answer: string }>("/api/offline-model/explain", { page: help.title, text: asText(help), question: q.trim() });
      setReply({ question: q.trim(), answer: r.answer });
    } catch (err) {
      toast((err as Error).message, "error");
    } finally {
      setBusy(false);
    }
  };
  const send = (e: FormEvent) => { e.preventDefault(); void ask(question); };
  return (
    <Modal title={help.title} subtitle={help.what} onClose={onClose}>
      <div className="stack">
        {model?.state === "ready" ? (
          <form className="help-ask stack tight" onSubmit={send}>
            <h4 className="help-head">Ask AI about this page</h4>
            <div className="chip-group">
              {help.ask.map((q) => <button type="button" className="chip" key={q} disabled={busy} onClick={() => void ask(q)}>{q}</button>)}
            </div>
            <div className="row">
              <input type="search" style={{ flex: 1 }} aria-label="Your question about this page" placeholder="Or type your own question" maxLength={300}
                value={question} onChange={(e) => setQuestion(e.target.value)} />
              <button className="btn btn-primary" disabled={busy || !question.trim()}>{busy ? "Reading…" : "Ask"}</button>
            </div>
            <div aria-live="polite">
              {busy && !reply && <div className="small muted">Reading the help for this page…</div>}
              {reply && (
                <div className="card stack tight">
                  <div className="small muted">{reply.question}</div>
                  <div>{reply.answer}</div>
                  <div className="tiny muted">From the offline model, which reads only the help below, not your work. It can be wrong.</div>
                </div>
              )}
            </div>
          </form>
        ) : model?.supported ? (
          <div className="help-ask small">Want to ask questions about a page? Download the offline model
            in <Link to="/settings" onClick={onClose}>Settings</Link>.</div>
        ) : null}
        <Points title="What you can do here" items={help.can} />
        <Points title="First steps" items={help.steps} numbered />
        <Points title="Good to know" items={help.know} />
      </div>
    </Modal>
  );
}
