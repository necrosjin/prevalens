import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { qs } from "../api/client";
import type { Framework, Review, TopicRow, TopicStatus } from "../api/types";
import { Empty, ErrorBox, Loading, PageHeader } from "../components/ui";
import { Icon } from "../components/Icon";
import { NewTopicModal, TopicTile } from "../components/topics";
import { GATE, TOPIC_STATUS } from "../lib/format";
import { useData } from "../lib/hooks";
import { useProfile } from "../lib/profile";

// The path a topic travels, in order. Dropped topics sit apart.
const PIPELINE: TopicStatus[] = ["idea", "candidate", "shortlisted", "finalist", "chosen"];
type Gate = TopicRow["gate"];

export function TopicsPage() {
  const plain = useProfile()?.plain;
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<TopicStatus | "">("");
  const [gate, setGate] = useState<Gate | "">("");
  const [tier, setTier] = useState("");
  const [archived, setArchived] = useState(false);
  const [showDropped, setShowDropped] = useState(false);
  const [adding, setAdding] = useState(false);
  useEffect(() => { const t = setTimeout(() => setQuery(text.trim()), 280); return () => clearTimeout(t); }, [text]);
  const { data, isLoading, error } = useData<TopicRow[]>(["topics", { text: query, archived }],
    `/api/topics${qs({ text: query, archived: archived ? "1" : "" })}`);
  const reviews = useData<Review[]>(["reviews"], "/api/reviews");
  const fw = useData<Framework>(["framework"], "/api/framework");
  const reviewTopics = [...new Set((reviews.data ?? []).map((r) => r.topic))];
  const tiers = fw.data?.tiers ?? [];
  const tierLabel = (k: string | null) => tiers.find((x) => x.key === k)?.label ?? k ?? "";

  const all = data ?? [];
  const count = <K extends keyof TopicRow>(k: K, v: TopicRow[K]) => all.filter((t) => t[k] === v).length;
  const shown = useMemo(() => all.filter((t) => (!status || t.status === status) && (!gate || t.gate === gate) && (!tier || t.tier === tier)),
    [all, status, gate, tier]);
  const live = shown.filter((t) => t.status !== "dropped");
  const dropped = shown.filter((t) => t.status === "dropped");
  const filtered = !!(query || status || gate || tier);
  const clear = () => { setText(""); setStatus(""); setGate(""); setTier(""); };

  return (
    <div className="page">
      <PageHeader kicker="Topics" title="Candidate topics"
        subtitle={`Each topic ${plain ? "" : "is built on a promising map cell or topic-lens item, "}must pass the feasibility gate${plain ? "" : ","} and is scored on the weighted criteria. Highest weighted score first; unscored topics last.`}
        actions={<button className="btn btn-primary" onClick={() => setAdding(true)}><Icon name="plus" size={15} />New topic</button>} />

      {reviewTopics.length > 0 && (
        <div className="review-banner card">
          <span className="need-n">{(reviews.data ?? []).length}</span>
          <div style={{ flex: 1 }}>
            <div className="strong">Scores from Claude are waiting for your review</div>
            <div className="small muted">They count already, but no topic reaches the final three until you review them.</div>
          </div>
          <div className="row wrap" style={{ gap: 6 }}>
            {reviewTopics.map((c) => <Link key={c} className="btn btn-sm" to={`/topics/${c}`}>{c}</Link>)}
          </div>
        </div>
      )}

      <div className="pipeline" role="group" aria-label="Topics by status">
        {PIPELINE.map((s, i) => (
          <button key={s} className={`stage ${status === s ? "on" : ""}`} onClick={() => setStatus(status === s ? "" : s)}>
            <span className="stage-n">{count("status", s)}</span>
            <span className="stage-label">{TOPIC_STATUS[s]}</span>
            {i < PIPELINE.length - 1 && <span className="stage-arrow" aria-hidden="true"><Icon name="expand" size={12} /></span>}
          </button>
        ))}
        <button className={`stage stage-dropped ${status === "dropped" ? "on" : ""}`} onClick={() => { setStatus(status === "dropped" ? "" : "dropped"); setShowDropped(true); }}>
          <span className="stage-n">{count("status", "dropped")}</span>
          <span className="stage-label">Dropped</span>
        </button>
      </div>

      <div className="paper-filters card">
        <div className="row wrap" style={{ gap: 10 }}>
          <div className="search-box">
            <Icon name="search" size={15} />
            <input type="search" value={text} placeholder={plain ? "Search titles and questions…" : "Search titles, questions, organisms…"} aria-label="Search topics"
              onChange={(e) => setText(e.target.value)} />
          </div>
          <label className="check small"><input type="checkbox" checked={archived} onChange={(e) => setArchived(e.target.checked)} />Show archived</label>
          <span className="spacer" />
          {filtered && <button className="btn btn-ghost btn-sm" onClick={clear}>Clear filters</button>}
          {data && <span className="small muted">{shown.length === all.length ? `${all.length} topics` : `${shown.length} of ${all.length}`}</span>}
        </div>
        <div className="chip-group">
          <span className="filter-label">Gate</span>
          <button className={`chip ${gate === "" ? "on" : ""}`} onClick={() => setGate("")}>Any</button>
          {(["pass", "pending", "fail"] as Gate[]).map((g) => (
            <button key={g} className={`chip ${gate === g ? "on" : ""}`} onClick={() => setGate(gate === g ? "" : g)}>{GATE[g].label} {count("gate", g)}</button>
          ))}
        </div>
        {tiers.length > 0 && (
          <div className="chip-group">
            <span className="filter-label" title={fw.data?.map.columns_label ?? undefined}>{fw.data?.map.columns_label ?? "Column"}</span>
            <button className={`chip ${tier === "" ? "on" : ""}`} onClick={() => setTier("")}>Any</button>
            {tiers.map((x) => count("tier", x.key) > 0 && (
              <button key={x.key} className={`chip ${tier === x.key ? "on" : ""}`} onClick={() => setTier(tier === x.key ? "" : x.key)}>{x.label} {count("tier", x.key)}</button>
            ))}
          </div>
        )}
      </div>

      {isLoading ? <Loading /> : error ? <ErrorBox error={error} /> : !all.length ? (
        <Empty title={query ? "Nothing matches" : "No topics yet"} action={!query ? <button className="btn" onClick={() => setAdding(true)}>Create a topic</button> : undefined}>
          {query ? "Try fewer words." : plain ? "Start with a title and a research question in plain words." : "Topics are built on the promising cells of the topic map and the promising items in Topic lenses."}
        </Empty>
      ) : (
        <>
          {live.length > 0 ? (
            <div className="grid grid-cards">{live.map((t) => <TopicTile key={t.code} t={t} tierLabel={tierLabel(t.tier)} />)}</div>
          ) : status !== "dropped" && (
            <Empty title="No topic matches" action={<button className="btn" onClick={clear}>Clear the filters</button>}>Try another filter.</Empty>
          )}
          {dropped.length > 0 && (
            <section className="dropped-section">
              <button className="dropped-toggle" onClick={() => setShowDropped(!showDropped)} aria-expanded={showDropped}>
                <Icon name={showDropped ? "back" : "expand"} size={14} />
                Dropped topics <span className="muted">{dropped.length}</span>
                <span className="small muted"> · kept on record with the reason they were dropped</span>
              </button>
              {showDropped && <div className="grid grid-cards">{dropped.map((t) => <TopicTile key={t.code} t={t} tierLabel={tierLabel(t.tier)} />)}</div>}
            </section>
          )}
        </>
      )}
      {adding && <NewTopicModal onClose={() => setAdding(false)} />}
    </div>
  );
}
