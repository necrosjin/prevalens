import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useNavigate } from "react-router-dom";
import { qs } from "../api/client";
import type { Framework, Paper, TopicRow } from "../api/types";
import { Icon } from "./Icon";
import { useData } from "../lib/hooks";
import { useProfile } from "../lib/profile";

type Hit = { kind: string; code: string; title: string; to: string };

const CODE = /^(T-\d+|P-\d+|S-\d+|D-\d+|G-\d+|[A-Z]{2,5}-[SIL])$/i;

function codeTarget(code: string, plain?: boolean): Hit | null {
  const c = code.toUpperCase();
  if (c.startsWith("T-")) return { kind: "Topic", code: c, title: "Open topic", to: `/topics/${c}` };
  if (c.startsWith("P-")) return { kind: "Paper", code: c, title: "Open paper", to: `/papers/${c}` };
  if (c.startsWith("D-")) return { kind: "Decision", code: c, title: "Decision log", to: "/decisions" };
  if (c.startsWith("S-")) return { kind: "Search", code: c, title: "Search log", to: "/searches" };
  if (c.startsWith("G-") || plain) return null;
  return { kind: "Cell", code: c, title: "Disease-map cell", to: `/map/${c}` };
}

/** Ctrl+K (or the sidebar button): jump to a topic, paper or cell by code or words. */
export function QuickSearch() {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setOpen(true); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  return (
    <>
      <button className="qs-btn" onClick={() => setOpen(true)} title="Search (Ctrl+K)">
        <Icon name="search" size={15} />
        <span className="nav-text">Search</span>
        <span className="qs-kbd nav-text">Ctrl K</span>
      </button>
      {open && <Palette onClose={() => setOpen(false)} />}
    </>
  );
}

function Palette({ onClose }: { onClose: () => void }) {
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  const [sel, setSel] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const nav = useNavigate();
  const plain = useProfile()?.plain;
  useEffect(() => { input.current?.focus(); }, []);
  useEffect(() => { const t = setTimeout(() => setDebounced(q.trim()), 180); return () => clearTimeout(t); }, [q]);
  const words = debounced.length >= 2 && !CODE.test(debounced) ? debounced : null;
  const topics = useData<TopicRow[]>(["qs-topics", words], words ? `/api/topics${qs({ text: words })}` : null);
  const papers = useData<Paper[]>(["qs-papers", words], words ? `/api/papers${qs({ text: words, limit: 8 })}` : null);
  const fw = useData<Framework>(["framework"], "/api/framework");

  const hits: Hit[] = useMemo(() => {
    const out: Hit[] = [];
    if (CODE.test(q.trim())) {
      const h = codeTarget(q.trim(), plain);
      if (h) out.push(h);
    }
    if (words) {
      const lw = words.toLowerCase();
      for (const c of fw.data?.cells ?? []) {
        if (`${c.examples} ${c.system_name}`.toLowerCase().includes(lw)) {
          out.push({ kind: "Cell", code: c.code, title: `${c.system_name}, ${c.tier_label}: ${c.examples}`, to: `/map/${c.code}` });
        }
      }
      for (const t of (topics.data ?? []).slice(0, 8)) out.push({ kind: "Topic", code: t.code, title: t.title, to: `/topics/${t.code}` });
      for (const p of papers.data ?? []) out.push({ kind: "Paper", code: p.code, title: p.title, to: `/papers/${p.code}` });
    }
    return out.slice(0, 16);
  }, [q, words, topics.data, papers.data, fw.data, plain]);

  useEffect(() => { setSel(0); }, [hits.length]);
  const go = (h: Hit | undefined) => { if (h) { onClose(); nav(h.to); } };

  return createPortal(
    <div className="modal-backdrop" style={{ placeItems: "start center", paddingTop: "12vh" }}
      onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal" style={{ width: "min(640px, 100%)", padding: 0 }} role="dialog" aria-label="Quick search">
        <div className="row" style={{ padding: "14px 18px", borderBottom: "1px solid var(--line)" }}>
          <Icon name="search" />
          <input ref={input} value={q} onChange={(e) => setQ(e.target.value)} placeholder={plain ? "Topic or paper: words or a code like T-004, P-0012" : "Topic, paper or cell: words or a code like T-004, P-0012, GI-I"}
            style={{ border: 0, boxShadow: "none", padding: 4, fontSize: 16 }}
            onKeyDown={(e) => {
              if (e.key === "Escape") onClose();
              else if (e.key === "ArrowDown") { e.preventDefault(); setSel((s) => Math.min(s + 1, hits.length - 1)); }
              else if (e.key === "ArrowUp") { e.preventDefault(); setSel((s) => Math.max(s - 1, 0)); }
              else if (e.key === "Enter") go(hits[sel]);
            }} />
        </div>
        <div style={{ maxHeight: "52vh", overflowY: "auto", padding: 6 }}>
          {hits.length === 0 ? (
            <div className="small muted" style={{ padding: "14px 14px" }}>
              {q.trim().length < 2 ? "Type at least two letters, or a code." : topics.isFetching || papers.isFetching ? "Searching…" : "Nothing found."}
            </div>
          ) : hits.map((h, i) => (
            <div key={`${h.kind}${h.code}`} onMouseEnter={() => setSel(i)} onClick={() => go(h)}
              className="row" style={{ padding: "9px 12px", borderRadius: 8, cursor: "pointer", background: i === sel ? "var(--surface-2)" : undefined }}>
              <span className="tiny muted" style={{ width: 62 }}>{h.kind}</span>
              <span className="mono small" style={{ width: 64 }}>{h.code}</span>
              <span className="small clamp-2" style={{ flex: 1 }}>{h.title}</span>
            </div>
          ))}
        </div>
      </div>
    </div>,
    document.body,
  );
}
