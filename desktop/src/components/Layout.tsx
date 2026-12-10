import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";
import { BrandMark, Icon } from "./Icon";
import { QuickSearch } from "./QuickSearch";
import { useData, useLiveUpdates } from "../lib/hooks";
import type { Status } from "../api/types";
import { mapName, useProfile } from "../lib/profile";

type Item = { to: string; label: string; icon: string; count?: number; soon?: string };

export function Layout({ children }: { children: ReactNode }) {
  const online = useLiveUpdates();
  const { data: s } = useData<Status>(["status"], "/api/status");
  const p = useProfile();
  const groups: { label?: string; items: Item[] }[] = [
    { items: [{ to: "/", label: "Overview", icon: "overview" }] },
    { label: "Research", items: [
      { to: "/plan", label: "Plan", icon: "plan" },
      { to: "/map", label: mapName(p), icon: "map" },
      { to: "/lenses", label: "Topic lenses", icon: "lens" },
      { to: "/papers", label: "Papers", icon: "papers", count: s?.counts.papers },
      { to: "/searches", label: "Search log", icon: "search", count: s?.counts.searches },
      { to: "/evidence-map", label: "Evidence map", icon: "evidence" },
    ] },
    { label: "Topics", items: [
      { to: "/topics", label: "Topics", icon: "topics", count: s?.counts.topics },
      { to: "/compare", label: "Compare", icon: "compare" },
      { to: "/ranking", label: "Ranking", icon: "ranking" },
      { to: "/opportunities", label: "Opportunities", icon: "decisions", count: s?.deadlines?.length || undefined },
    ] },
    { label: "Records", items: [
      { to: "/supervisor", label: "Supervisor", icon: "supervisor" },
      { to: "/decisions", label: "Decisions", icon: "decisions", count: s?.counts.decisions },
      { to: "/questions", label: "Open questions", icon: "questions", count: s?.counts.open_questions },
    ] },
    { label: "Studio", items: [
      { to: "/history", label: "History", icon: "history" },
      { to: "/settings", label: "Settings", icon: "settings" },
      { to: "/data", label: "Data and backups", icon: "data" },
      { to: "/writing", label: "Thesis writing", icon: "writing", soon: "Later" },
    ] },
  ];
  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <BrandMark />
          <div>
            <div className="brand-name">Prevalens</div>
            <div className="brand-sub">{[p?.programme || p?.degree, p?.university].filter(Boolean).join(" · ") || "Thesis topic studio"}</div>
          </div>
        </div>
        <QuickSearch />
        {groups.map((g, i) => (
          <nav className="nav" key={i} aria-label={g.label ?? "Main"}>
            {g.label && <div className="nav-label">{g.label}</div>}
            {g.items.map((it) => (
              <NavLink key={it.to} to={it.to} end={it.to === "/"} className={({ isActive }) => (isActive ? "active" : "")}>
                <Icon name={it.icon} />
                <span>{it.label}</span>
                {it.soon ? <span className="soon">{it.soon}</span> : it.count !== undefined ? <span className="count">{it.count}</span> : null}
              </NavLink>
            ))}
          </nav>
        ))}
        <div className="sidebar-foot">
          <span className={`live ${online ? "" : "off"}`}>{online ? "Data service connected" : "Data service offline"}</span>
          <span>{window.studio?.isElectron ? `Desktop app ${window.studio.version}` : "Browser preview"}</span>
        </div>
      </aside>
      <main className="main">{children}</main>
    </div>
  );
}
