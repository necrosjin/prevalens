import { useNavigate } from "react-router-dom";
import type { Framework } from "../api/types";
import { Badge, ErrorBox, Loading, PageHeader } from "../components/ui";
import { CELL_STATUS } from "../lib/format";
import { useData } from "../lib/hooks";
import { countryName, useProfile } from "../lib/profile";

export function DiseaseMap() {
  const { data, isLoading, error } = useData<Framework>(["framework"], "/api/framework");
  const nav = useNavigate();
  const p = useProfile();
  if (isLoading) return <div className="page"><Loading /></div>;
  if (error) return <div className="page"><ErrorBox error={error} /></div>;
  const fw = data!;
  return (
    <div className="page">
      <PageHeader kicker={`Research · ${fw.map.name}${fw.map.label ? ` · ${fw.map.label}` : ""}`} title={(fw.map.title ?? "Topic map").replace(" x ", " × ")}
        subtitle={`${fw.map.intro ?? ""} Check every cell for importance in ${countryName(p)}, research volume, sample or data sources and test costs, then mark it verified, promising or dropped. A topic needs a promising cell here or a promising item in Topic lenses.`.trim()}
        actions={<div className="row wrap">
          {(Object.keys(CELL_STATUS) as (keyof typeof CELL_STATUS)[]).map((k) => (
            <Badge key={k} tone={CELL_STATUS[k].tone} dot>{CELL_STATUS[k].label} · {fw.status_counts[k] ?? 0}</Badge>
          ))}
        </div>}
      />
      <div className="map" style={{ ["--map-cols" as string]: fw.tiers.length }}>
        <div />
        {fw.tiers.map((t) => (
          <div key={t.key} className={`map-head ${t.key}`}>
            <div className="name">{t.label}</div>
            <div className="def">{t.definition}</div>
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
              return (
                <div key={t.key} className={`map-cell ${t.key} status-${c.status}`} role="button" tabIndex={0}
                  onClick={() => nav(`/map/${c.code}`)} onKeyDown={(e) => e.key === "Enter" && nav(`/map/${c.code}`)}>
                  <div className="examples">{c.examples}</div>
                  <div className="meta">
                    <Badge tone={CELL_STATUS[c.status].tone}>{CELL_STATUS[c.status].label}</Badge>
                    <span className="mono">{c.code}</span>
                    <span className="spacer" />
                    {!!c.paper_count && <span>{c.paper_count} paper{c.paper_count === 1 ? "" : "s"}</span>}
                    {!!c.topic_count && <span>{c.topic_count} topic{c.topic_count === 1 ? "" : "s"}</span>}
                  </div>
                </div>
              );
            })}
          </div>
        ))}
        <div className="map-system muted">Cost and samples</div>
        {fw.tiers.map((t) => <div key={t.key} className="map-foot">{t.cost_note}</div>)}
      </div>
    </div>
  );
}
