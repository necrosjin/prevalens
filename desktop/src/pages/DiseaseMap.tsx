import { useState } from "react";
import { useNavigate } from "react-router-dom";
import type { CellStatus, Framework } from "../api/types";
import { ErrorBox, Loading, PageHeader } from "../components/ui";
import { Icon } from "../components/Icon";
import { CELL_STATUS } from "../lib/format";
import { useData } from "../lib/hooks";
import { countryName, useProfile } from "../lib/profile";

const ORDER: CellStatus[] = ["verified", "promising", "dropped", "to_verify"];
const SEG: Record<CellStatus, string> = { verified: "verified", promising: "promising", dropped: "dropped", to_verify: "to-verify" };

export function DiseaseMap() {
  const { data, isLoading, error } = useData<Framework>(["framework"], "/api/framework");
  const nav = useNavigate();
  const p = useProfile();
  const [only, setOnly] = useState<CellStatus | "">("");
  const [text, setText] = useState("");
  if (isLoading) return <div className="page"><Loading /></div>;
  if (error) return <div className="page"><ErrorBox error={error} /></div>;
  const fw = data!;
  const counts = fw.status_counts;
  const total = fw.cells.length;
  const checked = total - (counts.to_verify ?? 0);
  const words = text.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const matches = (c: Framework["cells"][number]) => (!only || c.status === only)
    && words.every((w) => [c.code, c.examples, c.system_name, c.tier_label].join(" ").toLowerCase().includes(w));
  const filtering = !!(only || words.length);
  const hits = filtering ? fw.cells.filter(matches).length : total;
  return (
    <div className="page map-page">
      <PageHeader kicker={`Research · ${fw.map.name}${fw.map.label ? ` · ${fw.map.label}` : ""}`} title={(fw.map.title ?? "Topic map").replace(" x ", " × ")}
        subtitle={`${fw.map.intro ?? ""} Check each cell for importance in ${countryName(p)}, research volume, sample or data sources and test costs, then mark it verified, promising or dropped. A topic needs a promising cell here or a promising item in Topic lenses.`.trim()} />

      <div className="lens-overview card">
        <div className="lens-overview-text">
          <span className="stat-value">{checked}<span className="muted" style={{ fontSize: 18 }}> / {total}</span></span>
          <span className="small muted">cells checked</span>
        </div>
        <div style={{ flex: 1 }}>
          <div className="seg" aria-hidden="true">
            {ORDER.map((k) => (counts[k] ?? 0) > 0 && <span key={k} className={SEG[k]} style={{ flex: counts[k] }} />)}
          </div>
          <div className="seg-legend lens-legend">
            {ORDER.map((k) => <span key={k}><i className={SEG[k]} />{CELL_STATUS[k].label} <strong>{counts[k] ?? 0}</strong></span>)}
          </div>
        </div>
      </div>

      <div className="paper-filters card map-tools">
        <div className="row wrap" style={{ gap: 10 }}>
          <div className="search-box">
            <Icon name="search" size={15} />
            <input type="search" value={text} placeholder="Find in the map, e.g. brucella, dengue, AMR…" aria-label="Find in the map" onChange={(e) => setText(e.target.value)} />
          </div>
          <div className="chip-group">
            <button className={`chip ${only === "" ? "on" : ""}`} onClick={() => setOnly("")}>All {total}</button>
            {(["to_verify", "verified", "promising", "dropped"] as CellStatus[]).map((k) => (counts[k] ?? 0) > 0 && (
              <button key={k} className={`chip ${only === k ? "on" : ""}`} onClick={() => setOnly(only === k ? "" : k)}>{CELL_STATUS[k].label} {counts[k]}</button>
            ))}
          </div>
          <span className="spacer" />
          {filtering && <span className="small muted">{hits} of {total} cells match</span>}
        </div>
      </div>

      <div className="map-scroll">
        <div className="map" style={{ ["--map-cols" as string]: fw.tiers.length }}>
          <div className="map-corner"><span className="tiny muted">{fw.map.rows_label} ↓ · {fw.map.columns_label} →</span></div>
          {fw.tiers.map((t, i) => (
            <div key={t.key} className={`map-head ${t.key} col-${i % 5}`}>
              <div className="name">{t.label}</div>
              {t.definition && <div className="def clamp-2" title={t.definition}>{t.definition}</div>}
            </div>
          ))}
          {fw.systems.map((sys) => (
            <div key={sys.id} style={{ display: "contents" }}>
              <div className="map-system">
                <span>{sys.name}</span>
                <span className="code">{sys.code}</span>
              </div>
              {fw.tiers.map((t) => {
                const c = fw.cells.find((x) => x.system_id === sys.id && x.tier_key === t.key);
                if (!c) return <div key={t.key} />;
                const dim = filtering && !matches(c);
                return (
                  <div key={t.key} className={`map-cell ${t.key} status-${c.status} ${dim ? "dim" : ""}`} role="button" tabIndex={0}
                    title={c.examples ?? undefined}
                    onClick={() => nav(`/map/${c.code}`)} onKeyDown={(e) => e.key === "Enter" && nav(`/map/${c.code}`)}>
                    <div className="cell-top">
                      <span className="mono">{c.code}</span>
                      <span className={`cell-status ${SEG[c.status]}`}>{CELL_STATUS[c.status].label}</span>
                    </div>
                    <div className="examples clamp-4">{c.examples}</div>
                    {(!!c.paper_count || !!c.topic_count) && (
                      <div className="meta">
                        {!!c.paper_count && <span><Icon name="papers" size={12} /> {c.paper_count}</span>}
                        {!!c.topic_count && <span><Icon name="topics" size={12} /> {c.topic_count}</span>}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          ))}
          {fw.tiers.some((t) => t.cost_note) && <>
            <div className="map-system muted">Cost and samples</div>
            {fw.tiers.map((t) => <div key={t.key} className="map-foot">{t.cost_note}</div>)}
          </>}
        </div>
      </div>
    </div>
  );
}
