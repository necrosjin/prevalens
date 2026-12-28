import { cloneElement, isValidElement, useEffect, useId, useRef, useState, type ReactElement, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useLocation } from "react-router-dom";
import { helpFor, isDetail, openTab, showHelp } from "../lib/help";
import { Icon } from "./Icon";

export function PageHeader({ kicker, title, subtitle, actions }: { kicker?: ReactNode; title: ReactNode; subtitle?: ReactNode; actions?: ReactNode }) {
  const { pathname } = useLocation();
  const intro = subtitle ?? (isDetail(pathname) ? null : helpFor(pathname).what);     // one line; the rest is in Help
  return (
    <header className="page-header">
      <div>
        {kicker && <div className="kicker">{kicker}</div>}
        <h1 className="title">{title}</h1>
        {intro && <p className="subtitle">{intro}</p>}
        <button className="link-btn small" onClick={() => showHelp("")}>How this page works</button>
      </div>
      {actions && <div className="row" style={{ justifyContent: "flex-end", flex: "none" }}>{actions}</div>}
    </header>
  );
}

/** Long text folds to a few lines with "Show more", so a page is not a wall of text. Short text is shown as it is. */
export function Long({ text, className = "" }: { text: string | null | undefined; className?: string }) {
  const [open, setOpen] = useState(false);
  if (!text) return null;
  if (text.length < 320) return <div className={className}>{text}</div>;
  return (
    <div className={className}>
      <div className={open ? "" : "clamp-3"}>{text}</div>
      <button className="link-btn small" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Show less" : "Show more"}</button>
    </div>
  );
}

export function Section({ title, aside, actions, children }: { title: ReactNode; aside?: ReactNode; actions?: ReactNode; children: ReactNode }) {
  const { pathname } = useLocation();
  const name = typeof title === "string" && helpFor(pathname).parts?.[title] ? title : null;      // a section with help of its own
  return (
    <section>
      <div className="row between">
        <h2 className="section-title">{title}
          {name && <button className="help-dot" title="How this part works" aria-label={`Help: ${name}`} onClick={() => showHelp(name)}>?</button>}
          {aside && <span className="aside">{aside}</span>}</h2>
        {actions && <div className="row" style={{ marginTop: 26 }}>{actions}</div>}
      </div>
      {children}
    </section>
  );
}

export function Badge({ tone = "", dot = false, children, title }: { tone?: string; dot?: boolean; children: ReactNode; title?: string }) {
  return <span className={`badge ${tone}`} title={title}>{dot && <span className="dot" />}{children}</span>;
}

export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="empty">
      <div className="serif">{title}</div>
      {children && <div className="small">{children}</div>}
      {action && <div style={{ marginTop: 14 }}>{action}</div>}
    </div>
  );
}

/** For the pages Claude fills: how to connect it. Nothing else in the app says so. */
export function ConnectClaude() {
  return <a href="https://github.com/necrosjin/prevalens#connect-claude-desktop-mcp" target="_blank" rel="noreferrer">How to connect Claude</a>;
}

export function Loading({ what = "Loading" }: { what?: string }) {
  return <div className="muted small" style={{ padding: "40px 0" }}>{what}…</div>;
}

export function ErrorBox({ error }: { error: unknown }) {
  const message = error instanceof Error ? error.message : String(error);
  return <div className="callout bad">{message}</div>;
}

export function Dots({ value, max = 5 }: { value: number | null; max?: number }) {
  if (value === null || value === undefined) return <span className="muted">—</span>;
  return (
    <span className="dots" title={`${value} of ${max}`}>
      {Array.from({ length: max }, (_, i) => {
        const cls = value >= i + 1 ? "on" : value >= i + 0.5 ? "half" : "";
        return <i key={i} className={cls} />;
      })}
    </span>
  );
}

export function Meter({ value, max = 100 }: { value: number | null; max?: number }) {
  const pct = value == null ? 0 : Math.max(0, Math.min(100, (value / max) * 100));
  return <div className="meter"><span style={{ width: `${pct}%` }} /></div>;
}

export function Modal({ title, subtitle, onClose, children, actions, wide = false }: {
  title: ReactNode; subtitle?: ReactNode; onClose: () => void; children: ReactNode; actions?: ReactNode; wide?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    const first = ref.current?.querySelector<HTMLElement>("input, select, textarea");
    first?.focus();
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return createPortal(
    <div className="modal-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className={`modal ${wide ? "wide" : ""}`} ref={ref} role="dialog" aria-modal="true">
        <div className="row between top">
          <div>
            <h3 className="modal-title">{title}</h3>
            {subtitle && <p className="modal-sub">{subtitle}</p>}
          </div>
          <button className="btn btn-ghost btn-icon" onClick={onClose} aria-label="Close"><Icon name="x" /></button>
        </div>
        {!subtitle && <div style={{ height: 12 }} />}
        {children}
        {actions && <div className="modal-actions">{actions}</div>}
      </div>
    </div>,
    document.body,
  );
}

export function Field({ label, hint, children, full = false }: { label: ReactNode; hint?: ReactNode; children: ReactNode; full?: boolean }) {
  // The label and hint are tied to the control, so screen readers and clicks on the label find it.
  const auto = useId();
  const one = isValidElement(children) ? (children as ReactElement<{ id?: string; "aria-describedby"?: string }>) : null;
  const id = one?.props.id ?? auto;
  const control = one ? cloneElement(one, { id, "aria-describedby": hint ? `${id}-hint` : one.props["aria-describedby"] }) : children;
  return (
    <div className={`field ${full ? "full" : ""}`}>
      <label htmlFor={one ? id : undefined}>{label}</label>
      {control}
      {hint && <div className="hint" id={`${id}-hint`}>{hint}</div>}
    </div>
  );
}

/** A text box that offers a suggestion while it is empty: Tab or the button takes it, and typing replaces it. For any field. */
export function Suggested({ value, onChange, suggestion, from = "the abstract", rows = 4, id, ...rest }: {
  value: string; onChange: (v: string) => void; suggestion?: string | null; from?: string; rows?: number; id?: string; "aria-describedby"?: string;
}) {
  const hint = useId();
  const offer = !value && suggestion ? suggestion : null;
  return (
    <>
      <textarea id={id} rows={rows} value={value} placeholder={offer ?? undefined}
        aria-describedby={[rest["aria-describedby"], offer && hint].filter(Boolean).join(" ") || undefined}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => { if (offer && e.key === "Tab" && !e.shiftKey) { e.preventDefault(); onChange(offer); } }} />
      {offer && (
        <div id={hint} className="tiny muted row between">
          <span>Suggested from {from}, word for word. Press Tab to use it, or type your own.</span>
          <button type="button" className="link-btn" onClick={() => onChange(offer)}>Use it</button>
        </div>
      )}
    </>
  );
}

export function Tabs<T extends string>({ value, onChange, tabs }: { value: T; onChange: (v: T) => void; tabs: { id: T; label: ReactNode; count?: number }[] }) {
  const { pathname } = useLocation();
  const label = tabs.find((t) => t.id === value)?.label;
  const name = typeof label === "string" && helpFor(pathname).parts?.[label] ? label : null;      // the open tab, if it has help of its own
  useEffect(() => {
    openTab.name = name;
    return () => { openTab.name = null; };
  }, [name]);
  return (
    <>
      <div className="tabs" role="tablist">
        {tabs.map((t) => (
          <button key={t.id} role="tab" aria-selected={value === t.id} className={`tab ${value === t.id ? "active" : ""}`} onClick={() => onChange(t.id)}>
            {t.label}{t.count !== undefined && <span className="count">{t.count}</span>}
          </button>
        ))}
      </div>
      {name && <div className="tab-help"><button className="link-btn small" onClick={() => showHelp(name)}>How this tab works</button></div>}
    </>
  );
}

export function KeyValues({ rows }: { rows: [ReactNode, ReactNode][] }) {
  return (
    <div style={{ display: "grid", gridTemplateColumns: "minmax(140px, max-content) 1fr", gap: "8px 18px", fontSize: 13.5 }}>
      {rows.map(([k, v], i) => (
        <div key={i} style={{ display: "contents" }}>
          <div className="muted">{k}</div>
          <div>{v === null || v === undefined || v === "" ? <span className="muted">—</span> : v}</div>
        </div>
      ))}
    </div>
  );
}
