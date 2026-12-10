import { useState } from "react";
import { api } from "../api/client";
import type { Question } from "../api/types";
import { Badge, Empty, ErrorBox, Field, Loading, Modal, PageHeader, Section } from "../components/ui";
import { Icon } from "../components/Icon";
import { date } from "../lib/format";
import { useAction, useData } from "../lib/hooks";

const GROUPS: { status: Question["status"]; title: string }[] = [
  { status: "open", title: "Open" }, { status: "later", title: "Later" }, { status: "done", title: "Answered" },
];

export function QuestionsPage() {
  const { data, isLoading, error } = useData<Question[]>(["questions"], "/api/questions");
  const [adding, setAdding] = useState(false);
  const [resolving, setResolving] = useState<Question | null>(null);
  const move = useAction((b: { id: number; status: string }) => api.patch(`/api/questions/${b.id}`, { status: b.status }), "Moved");
  return (
    <div className="page">
      <PageHeader kicker="Records · Open questions" title="What still needs an answer"
        actions={<button className="btn btn-primary" onClick={() => setAdding(true)}><Icon name="plus" size={15} />Add question</button>} />
      {isLoading ? <Loading /> : error ? <ErrorBox error={error} /> : GROUPS.map((g) => {
        const rows = (data ?? []).filter((q) => q.status === g.status);
        return (
          <Section key={g.status} title={g.title} aside={`${rows.length}`}>
            {!rows.length ? <Empty title={g.status === "done" ? "Nothing answered yet" : "None"} /> : (
              <div className="stack tight">
                {rows.map((q) => (
                  <div key={q.id} className="card flat row top">
                    <span className="serif muted" style={{ fontSize: 18, width: 34 }}>{q.id}</span>
                    <div style={{ flex: 1 }}>
                      <div>{q.question}</div>
                      <div className="row small muted" style={{ marginTop: 4 }}>
                        {q.owner && <Badge>{q.owner}</Badge>}
                        {q.answer && <span className="ink-2">Answer ({date(q.resolved_at)}): {q.answer}</span>}
                      </div>
                    </div>
                    {q.status !== "done" && <>
                      <button className="btn btn-sm btn-ghost" onClick={() => move.run({ id: q.id, status: q.status === "open" ? "later" : "open" }).catch(() => {})}>
                        {q.status === "open" ? "Later" : "Reopen"}</button>
                      <button className="btn btn-sm" onClick={() => setResolving(q)}>Answer</button>
                    </>}
                  </div>
                ))}
              </div>
            )}
          </Section>
        );
      })}
      {adding && <AddQuestion onClose={() => setAdding(false)} />}
      {resolving && <Resolve q={resolving} onClose={() => setResolving(null)} />}
    </div>
  );
}

function AddQuestion({ onClose }: { onClose: () => void }) {
  const [f, setF] = useState({ question: "", owner: "You", status: "open" });
  const save = useAction((b: object) => api.post("/api/questions", b), "Question added");
  return (
    <Modal title="Add a question" onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!f.question.trim() || save.busy} onClick={() => save.run(f).then(onClose, () => {})}>Add</button>
      </>}>
      <div className="form-grid">
        <Field label="Question" full><textarea value={f.question} onChange={(e) => setF({ ...f, question: e.target.value })} /></Field>
        <Field label="Who answers it"><input type="text" value={f.owner} onChange={(e) => setF({ ...f, owner: e.target.value })} /></Field>
        <Field label="When">
          <select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}><option value="open">Now</option><option value="later">Later</option></select>
        </Field>
      </div>
    </Modal>
  );
}

function Resolve({ q, onClose }: { q: Question; onClose: () => void }) {
  const [answer, setAnswer] = useState("");
  const save = useAction((b: object) => api.post(`/api/questions/${q.id}/resolve`, b), "Answered");
  return (
    <Modal title={`Answer question ${q.id}`} subtitle={q.question} onClose={onClose}
      actions={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn btn-primary" disabled={!answer.trim() || save.busy} onClick={() => save.run({ answer }).then(onClose, () => {})}>Save answer</button>
      </>}>
      <Field label="Answer"><textarea value={answer} onChange={(e) => setAnswer(e.target.value)} /></Field>
    </Modal>
  );
}
