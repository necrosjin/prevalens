import { useEffect, useState, type FormEvent } from "react";
import { Link, useLocation } from "react-router-dom";
import { api } from "../api/client";
import { helpFor, onShowHelp, showHelp, type HelpPart } from "../lib/help";
import { useToast } from "../lib/hooks";
import { Icon } from "./Icon";
import { useOfflineModel } from "./offlineModel";
import { Modal } from "./ui";

/** The help as plain text for the offline model, which also gets the text on the screen. */
const asText = (h: HelpPart) => [h.what, h.can.length && `You can: ${h.can.join(" ")}`,
  h.steps?.length && `First steps: ${h.steps.map((s, i) => `${i + 1}. ${s}`).join(" ")}`,
  h.know.length && `Good to know: ${h.know.join(" ")}`].filter(Boolean).join(" ");

/** The text on the screen for a question: the open tab's or the section's own part of the page, else the whole page. */
function screenText(part: string) {
  const main = document.querySelector<HTMLElement>("main");
  if (!main) return "";
  const head = [...main.querySelectorAll(".section-title")].find((h) => h.firstChild?.textContent === part);
  let text = (head?.closest<HTMLElement>("section") ?? main).innerText;
  const bar = main.querySelector<HTMLElement>(".tabs")?.innerText;
  if (!head && part && bar && text.includes(bar)) text = text.slice(text.indexOf(bar) + bar.length);       // only what is under the tab bar
  return text.replace(/\s+/g, " ").trim();
}

/** Help for the page, tab or section you are on, one click away in the menu. With the offline model it also answers questions. */
export function PageHelp() {
  const [part, setPart] = useState<string | null>(null);              // null: closed; "": the whole page; else a tab or section
  const { data: model } = useOfflineModel();
  const { pathname } = useLocation();
  useEffect(() => onShowHelp(setPart), []);
  useEffect(() => setPart(null), [pathname]);
  return (
    <>
      <button className="qs-btn help-btn" onClick={() => showHelp()} title="Help with this page">
        <Icon name="questions" size={15} />
        <span>{model?.state === "ready" ? "Ask AI" : "Help"}</span>
      </button>
      {part !== null && <HelpPanel key={part} part={part} onPart={setPart} onClose={() => setPart(null)} />}
    </>
  );
}

function Points({ title, items = [], numbered = false }: { title: string; items?: string[]; numbered?: boolean }) {
  if (!items.length) return null;
  const List = numbered ? "ol" : "ul";
  return (
    <section>
      <h4 className="help-head">{title}</h4>
      <List className="help-list">{items.map((x) => <li key={x}>{x}</li>)}</List>
    </section>
  );
}

function HelpPanel({ part, onPart, onClose }: { part: string; onPart: (part: string) => void; onClose: () => void }) {
  const page = helpFor(useLocation().pathname);
  const partHelp = page.parts?.[part];
  const help = partHelp ?? page;
  const title = partHelp ? `${page.title}: ${part}` : page.title;
  const { data: model } = useOfflineModel();
  const toast = useToast();
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [reply, setReply] = useState<{ question: string; answer: string } | null>(null);
  const ask = async (q: string) => {
    if (!q.trim() || busy) return;
    setBusy(true);
    try {
      const r = await api.post<{ answer: string }>("/api/offline-model/explain", { page: title, text: asText(help), question: q.trim(), screen: screenText(part) });
      setReply({ question: q.trim(), answer: r.answer });
    } catch (err) {
      toast((err as Error).message, "error");
    } finally {
      setBusy(false);
    }
  };
  const send = (e: FormEvent) => { e.preventDefault(); void ask(question); };
  return (
    <Modal title={title} subtitle={help.what} onClose={onClose}>
      <div className="stack">
        {model?.state === "ready" ? (
          <form className="help-ask stack tight" onSubmit={send}>
            <h4 className="help-head">Ask AI about this {partHelp ? "part" : "page"}</h4>
            <div className="chip-group">
              {help.ask.map((q) => <button type="button" className="chip" key={q} disabled={busy} onClick={() => void ask(q)}>{q}</button>)}
            </div>
            <div className="row">
              <input type="search" style={{ flex: 1 }} aria-label="Your question" placeholder="Or type your own question" maxLength={300}
                value={question} onChange={(e) => setQuestion(e.target.value)} />
              <button className="btn btn-primary" disabled={busy || !question.trim()}>{busy ? "Reading…" : "Ask"}</button>
            </div>
            <div aria-live="polite">
              {busy && !reply && <div className="small muted">Reading the help and this page…</div>}
              {reply && (
                <div className="card stack tight">
                  <div className="small muted">{reply.question}</div>
                  <div>{reply.answer}</div>
                  <div className="tiny muted">From the offline model. It read the help below and this page. It can be wrong: check numbers on the page itself.</div>
                </div>
              )}
            </div>
          </form>
        ) : model?.supported ? (
          <div className="help-ask small">Want to ask questions here? Download the offline model
            in <Link to="/settings" onClick={onClose}>Settings</Link>.</div>
        ) : null}
        <Points title="What you can do here" items={help.can} />
        <Points title="First steps" items={help.steps} numbered />
        <Points title="Good to know" items={help.know} />
        {partHelp ? <div><button className="link-btn small" onClick={() => onPart("")}>About the whole page: {page.title}</button></div>
          : page.parts && (
            <section>
              <h4 className="help-head">Help for each part of this page</h4>
              <div className="chip-group">
                {Object.keys(page.parts).map((name) => <button className="chip" key={name} onClick={() => onPart(name)}>{name}</button>)}
              </div>
            </section>
          )}
      </div>
    </Modal>
  );
}
