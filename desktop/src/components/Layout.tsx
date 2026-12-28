import { useEffect, useState, type ReactNode } from "react";
import { NavLink } from "react-router-dom";
import { BrandMark, Icon } from "./Icon";
import { PageHelp } from "./helper";
import { useProjects } from "./projects";
import { QuickSearch } from "./QuickSearch";
import { useData, useLiveUpdates } from "../lib/hooks";
import type { SetupInfo, Status } from "../api/types";
import { mapName, useProfile } from "../lib/profile";
import { productName as APP_NAME } from "../../package.json";

type Item = { to: string; label: string; icon: string; count?: number; soon?: string };

const COLLAPSED_KEY = "prevalens.sidebar.collapsed";

/** The menu folds down to icons (button at its end, or Ctrl+B); the choice is remembered. */
function useCollapsed(): [boolean, () => void] {
  const [collapsed, setCollapsed] = useState(() => {
    try { return localStorage.getItem(COLLAPSED_KEY) === "1"; } catch { return false; }
  });
  const toggle = () => setCollapsed((c) => {
    try { localStorage.setItem(COLLAPSED_KEY, c ? "0" : "1"); } catch { /* private mode */ }
    return !c;
  });
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "b") { e.preventDefault(); toggle(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  return [collapsed, toggle];
}

export function Layout({ children }: { children: ReactNode }) {
  const online = useLiveUpdates();
  const { data: s } = useData<Status>(["status"], "/api/status");
  const { data: setup } = useData<SetupInfo>(["setup"], "/api/setup");
  const p = useProfile();
  const [collapsed, toggle] = useCollapsed();
  const { data: projects } = useProjects();
  const project = projects && projects.projects.length > 1 ? projects.projects.find((x) => x.open)?.name : null;   // shown once there are several
  const groups: { label?: string; items: Item[] }[] = [
    { items: [{ to: "/", label: "Overview", icon: "overview" }] },
    { label: "Research", items: [
      { to: "/plan", label: "Plan", icon: "plan" },
      ...(p?.plain ? [] : [{ to: "/map", label: mapName(p), icon: "map" }, { to: "/lenses", label: "Topic lenses", icon: "lens" }]),
      { to: "/papers", label: "Papers", icon: "papers", count: s?.counts.papers },
      { to: "/searches", label: "Search log", icon: "search", count: s?.counts.searches },
      ...(p?.plain ? [] : [{ to: "/evidence-map", label: "Evidence map", icon: "evidence" }]),
    ] },
    { label: "Topics", items: [
      { to: "/topics", label: "Topics", icon: "topics", count: s?.counts.topics },
      { to: "/compare", label: "Compare", icon: "compare" },
      { to: "/ranking", label: "Ranking", icon: "ranking" },
      { to: "/opportunities", label: "Opportunities", icon: "opportunities", count: s?.deadlines?.length || undefined },
    ] },
    { label: "Records", items: [
      { to: "/supervisor", label: "Supervisor", icon: "supervisor" },
      { to: "/decisions", label: "Decisions", icon: "decisions", count: s?.counts.decisions },
    ] },
    { label: "Studio", items: [
      { to: "/settings", label: "Settings", icon: "settings" },
      ...(setup?.features?.data_page ? [{ to: "/data", label: "Data and backups", icon: "data" }] : []),
      { to: "/writing", label: "Thesis writing", icon: "writing", soon: "Later" },
    ] },
  ];
  return (
    <div className={`app ${collapsed ? "collapsed" : ""}`}>
      <div className="water" aria-hidden="true"><span /><span /><span /></div>
      <aside className="sidebar">
        <div className="brand" title={APP_NAME}>
          <BrandMark />
          <div className="nav-text">
            <div className="brand-name">{APP_NAME}</div>
            <div className="brand-sub">{project ?? ([p?.studies, p?.university].filter(Boolean).join(" · ") || "Thesis topic studio")}</div>
          </div>
        </div>
        <QuickSearch />
        <PageHelp />
        {groups.map((g, i) => (
          <nav className="nav" key={i} aria-label={g.label ?? "Main"}>
            {g.label && <div className="nav-label"><span className="nav-text">{g.label}</span></div>}
            {g.items.map((it) => (
              <NavLink key={it.to} to={it.to} end={it.to === "/"} title={it.label}
                className={({ isActive }) => (isActive ? "active" : "")}>
                <Icon name={it.icon} />
                <span className="nav-text">{it.label}</span>
                {it.soon ? <span className="soon nav-text">{it.soon}</span>
                  : it.count !== undefined ? <span className="count">{it.count}</span> : null}
              </NavLink>
            ))}
          </nav>
        ))}
        <div className="sidebar-foot">
          <span className={`live ${online ? "" : "off"}`} title={online ? "Data service connected" : "Data service offline"}>
            <span className="nav-text">{online ? "Data service connected" : "Data service offline"}</span>
          </span>
          <button className="collapse-btn" onClick={toggle} title={collapsed ? "Expand the menu (Ctrl+B)" : "Collapse the menu (Ctrl+B)"}
            aria-label={collapsed ? "Expand the menu" : "Collapse the menu"} aria-expanded={!collapsed}>
            <Icon name={collapsed ? "expand" : "collapse"} size={16} />
            <span className="nav-text">Collapse</span>
          </button>
        </div>
      </aside>
      <main className="main">{children}</main>
    </div>
  );
}
