import { useEffect, useState, type FormEvent } from "react";
import { Link, useLocation } from "react-router-dom";
import { api } from "../api/client";
import { useToast } from "../lib/hooks";
import { Icon } from "./Icon";
import { useOfflineModel } from "./offlineModel";
import { Modal } from "./ui";

/** What each page is for. The offline model answers questions from this text only, so a page that changes needs its text changed. */
const HELP: Record<string, [title: string, text: string]> = {
  "/": ["Overview", "This page shows where you are. At the top is your next step, and it changes as you work. Below it are counts of " +
    "your papers, topics and searches, your leading topics, the scores from Claude that wait for your review, topics with scores or " +
    "checks still open, deadlines in the next two months, and recent activity."],
  "/plan": ["Plan", "The phases of your topic work, from first ideas to an approved proposal. Each phase has a status (to do, next, " +
    "now or done), dates, the work to do and its output. The page shows the phase you are in now and your next step. Edit a phase " +
    "to change its status or dates."],
  "/map": ["Topic map", "A grid of places where a topic can come from. For a health field the rows are body systems and the columns " +
    "are severity. Each cell has a code and a status: to verify, verified, promising or dropped. Check a cell for its importance in " +
    "your country, how much research exists, where samples or data would come from, and what the tests cost. Then click the cell to " +
    "open it and set its status with a reason. A topic needs a promising cell here, or a promising item in Topic lenses. A dropped " +
    "cell stays on the map and can be brought back."],
  "/map/": ["A cell of the topic map", "One cell of the topic map. Edit notes to write what you found on importance or burden, " +
    "research volume, sample sources and test costs. Link papers to add evidence. Change status sets the cell to verified, " +
    "promising or dropped, and asks for a reason. The page also lists the topics built on this cell and the searches made for it."],
  "/lenses": ["Topic lenses", "Seven more ways into a topic besides the topic map: causes and risks, groups at risk, health system, " +
    "data sources, methods, cost and economics, priority lists and policy. Each lens has items. Check an item as you would a map " +
    "cell: link papers or other sources such as a national plan or a dataset, then set its status with a reason. Starter items are " +
    "only prompts; their text is not evidence. Build a topic idea drafts a title and a question from items you choose in different " +
    "lenses. The strongest topics often combine a cause, a group and a method."],
  "/papers": ["Papers", "Your library of papers. Search covers titles, abstracts, findings, authors and journals. The tab Staged, not " +
    "read yet holds search results you have not read. The tab Findings table puts the aim, method and findings of your papers side " +
    "by side; text taken from an abstract is marked, and the offline model can fill blanks. Add a paper by hand, or import a BibTeX, " +
    "RIS or PubMed file, for example from Zotero. The same paper is not added twice: it is matched by its DOI. Export gives BibTeX " +
    "or RIS."],
  "/papers/": ["A paper", "One paper. Its sections are: key findings, the abstract, the gaps the paper itself names, what it is linked " +
    "to (topics and map cells), and the searches that found it. You can edit the details, attach a PDF and record the gaps the paper " +
    "states. For the science fields there are also study details and a quality appraisal."],
  "/searches": ["Search log", "Every search is recorded here with the tool, the words used, the number of hits and what the search " +
    "was for. Searches made by Claude and by Find papers are added automatically. Add a search you ran yourself with Log search. A " +
    "disconfirmation search looks for work that already does your topic; it is flagged. The log shows what was searched. It does not " +
    "prove that a topic is new."],
  "/evidence-map": ["Evidence map", "The studies you extracted, counted in a grid. Choose what the rows and the columns show, or swap " +
    "them. An empty cell is a possible gap: no study in your library covers that combination. It is only a hint, because your " +
    "library does not hold all research."],
  "/topics": ["Topics", "Your candidate topics as cards, highest weighted score first; topics without scores come last. Each topic " +
    "must pass the feasibility gate and is scored on the weighted criteria. Use the search box and the filters to narrow the list. " +
    "New topic adds one. Click a card to open the topic."],
  "/topics/": ["A topic", "One topic in full, in tabs. Find papers searches the databases you tick with words from the title; tick the " +
    "results that fit to add them. Scores: seven criteria, each from 0 to 5 in half steps, with a written reason. Scores from Claude " +
    "are marked Unreviewed until you accept or reject them, and only you can score your interest. Gate: the feasibility checks; " +
    "unknown is never a pass. Cost: enter a breakdown, and the app compares it with your budget. Evidence: the papers linked to this " +
    "topic. Findings: the aim, method and findings of those papers side by side. Who's working on it: counts of published work from " +
    "OpenAlex. History: every change to this topic. For the science fields there are also Question & design and Sample size."],
  "/compare": ["Compare", "Up to three topics side by side. For every score you see the number, the reason, who gave it and the " +
    "papers behind it. Why not the others says where each other topic lost and where it was better. Use the top three picks the " +
    "three leading topics. Make finalist and the shortlist buttons change a topic's status. Export for supervisor saves one page " +
    "that you can send or print to PDF."],
  "/ranking": ["Ranking", "Only topics that pass every feasibility check and have every criterion scored are ranked. The weighted " +
    "score is out of 100. Robust ranking repeats the ranking 10,000 times with slightly changed weights and scores, and shows how " +
    "often each topic stays on top. Tipping points show the smallest change that would move a topic. A topic that is missing " +
    "something is shown under Provisional ranking, with a score range. Your judgement compares finalists in pairs. Saved rankings " +
    "keeps a copy of a ranking with a label."],
  "/opportunities": ["Opportunities", "Grants, scholarships, conferences, calls for papers and training that could support a topic. " +
    "Add opportunity records one, with its deadline. Link each one to the topics it fits. Funding that you mark as secured raises " +
    "that topic's budget ceiling. Deadlines in the next two months show on the Overview."],
  "/supervisor": ["Supervisor", "Notes of your meetings with your supervisor, and your supervisor's publications, which help you " +
    "judge supervisor fit. Add meeting notes records a meeting. Add your supervisor's name in Settings, under Profile."],
  "/decisions": ["Decisions", "Your decision log: what was settled, when and why. You can show it to your supervisor. Record decision " +
    "adds one with a title, the date and the reason. Search the log by any word. To fix a mistake, correct the decision; the old text " +
    "stays in the history. Claude records decisions here too, and reads the log before it suggests something that is already settled."],
  "/settings": ["Settings", "The rules your topics are judged by: profile, weights, budget and cost bands, criteria and rubrics, the " +
    "feasibility gate and ranking settings. Weights say how much each criterion counts; they start as a proposal until you approve " +
    "them. Change weights before you score, ideally with your supervisor. Only you can change these: Claude can read them but cannot " +
    "edit them. Here you also download or remove the offline model, choose light or dark, a theme colour, and put the menu at the " +
    "top, the bottom or the left."],
  "/data": ["Data and backups", "Everything lives in one database file. It is backed up automatically each day, the last 14 backups " +
    "are kept, and a backup is made before any upgrade."],
  "/writing": ["Thesis writing", "A later part of the app; it does nothing yet. It will build the synopsis and chapters from the " +
    "chosen topic, cite papers from your library, and keep notes beside each section."],
};

const pageKey = (path: string) => {
  const [first, second] = path.split("/").filter(Boolean);
  return `/${first ?? ""}${second ? "/" : ""}`;
};

/** Help for the page you are on (button in the menu, or F1). With the offline model, it also answers questions about the page. */
export function PageHelp() {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "F1") { e.preventDefault(); setOpen(true); } };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  return (
    <>
      <button className="qs-btn" onClick={() => setOpen(true)} title="Help with this page (F1)" aria-label="Help with this page">
        <Icon name="questions" size={15} />
        <span className="nav-text">Help</span>
        <span className="qs-kbd nav-text">F1</span>
      </button>
      {open && <HelpPanel onClose={() => setOpen(false)} />}
    </>
  );
}

function HelpPanel({ onClose }: { onClose: () => void }) {
  const [title, text] = HELP[pageKey(useLocation().pathname)] ?? HELP["/"];
  const { data: model } = useOfflineModel();
  const toast = useToast();
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [reply, setReply] = useState<{ question: string; answer: string } | null>(null);
  const ask = async (e: FormEvent) => {
    e.preventDefault();
    const q = question.trim();
    if (!q || busy) return;
    setBusy(true);
    try {
      const r = await api.post<{ answer: string }>("/api/offline-model/explain", { page: title, text, question: q });
      setReply({ question: q, answer: r.answer });
    } catch (err) {
      toast((err as Error).message, "error");
    } finally {
      setBusy(false);
    }
  };
  return (
    <Modal title={title} subtitle="What this page is for" onClose={onClose}>
      <p style={{ marginTop: 0 }}>{text}</p>
      {model?.state === "ready" ? (
        <form className="stack" onSubmit={ask}>
          <div className="row">
            <input type="search" style={{ flex: 1 }} aria-label="Ask about this page" placeholder="Ask about this page" maxLength={300}
              value={question} onChange={(e) => setQuestion(e.target.value)} />
            <button className="btn" disabled={busy || !question.trim()}>{busy ? "Reading…" : "Ask"}</button>
          </div>
          <div aria-live="polite">
            {reply && (
              <div className="card stack tight">
                <div className="small muted">{reply.question}</div>
                <div>{reply.answer}</div>
                <div className="tiny muted">Answered by the offline model from the text above. It does not see your work, and it can be wrong.</div>
              </div>
            )}
          </div>
        </form>
      ) : model?.supported ? (
        <p className="small muted" style={{ marginBottom: 0 }}>To ask questions about a page, download the offline model
          in <Link to="/settings" onClick={onClose}>Settings</Link>.</p>
      ) : null}
    </Modal>
  );
}
