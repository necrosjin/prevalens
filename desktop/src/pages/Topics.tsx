import { useState } from "react";
import { qs } from "../api/client";
import type { Review, TopicRow } from "../api/types";
import { Empty, ErrorBox, Loading, PageHeader } from "../components/ui";
import { Icon } from "../components/Icon";
import { NewTopicModal, TopicTile } from "../components/topics";
import { TOPIC_STATUS } from "../lib/format";
import { useData } from "../lib/hooks";
import { Link } from "react-router-dom";

export function TopicsPage() {
  const [filters, setFilters] = useState({ status: "", gate: "", tier: "", text: "", archived: "" });
  const [text, setText] = useState("");
  const [adding, setAdding] = useState(false);
  const { data, isLoading, error } = useData<TopicRow[]>(["topics", filters], `/api/topics${qs(filters)}`);
  const reviews = useData<Review[]>(["reviews"], "/api/reviews");
  const set = (k: keyof typeof filters) => (e: { target: { value: string } }) => setFilters({ ...filters, [k]: e.target.value });
  const reviewTopics = [...new Set((reviews.data ?? []).map((r) => r.topic))];
  return (
    <div className="page">
      <PageHeader kicker="Topics" title="Candidate topics"
        subtitle="Each topic is built on a promising disease-map cell or topic-lens item, must pass the feasibility gate, and is scored on the weighted criteria. Sorted by weighted score; unscored topics last."
        actions={<button className="btn btn-primary" onClick={() => setAdding(true)}><Icon name="plus" size={15} />New topic</button>} />
      {reviewTopics.length > 0 && (
        <div className="callout" style={{ marginBottom: 20 }}>
          Claude's scores are waiting for your review on {reviewTopics.map((c, i) => (
            <span key={c}>{i > 0 && ", "}<Link to={`/topics/${c}`}>{c}</Link></span>
          ))}. They count already, but no topic reaches the final 3 until you review them.
        </div>
      )}
      <form className="toolbar" onSubmit={(e) => { e.preventDefault(); setFilters({ ...filters, text }); }}>
        <input type="search" className="search-input" placeholder="Search titles, questions, pathogens…" value={text}
          onChange={(e) => { setText(e.target.value); if (!e.target.value) setFilters({ ...filters, text: "" }); }} />
        <select value={filters.status} onChange={set("status")}>
          <option value="">Any status</option>
          {Object.entries(TOPIC_STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <select value={filters.gate} onChange={set("gate")}>
          <option value="">Any gate result</option><option value="pass">Gate passed</option>
          <option value="pending">Gate pending</option><option value="fail">Gate failed</option>
        </select>
        <select value={filters.tier} onChange={set("tier")}>
          <option value="">Any tier</option><option value="severe">Severe</option>
          <option value="intermediate">Intermediate</option><option value="low">Low</option>
        </select>
        <label className="check small"><input type="checkbox" checked={filters.archived === "1"}
          onChange={(e) => setFilters({ ...filters, archived: e.target.checked ? "1" : "" })} />Show archived</label>
        <span className="spacer" />
        {data && <span className="muted small">{data.length} topics</span>}
      </form>
      {isLoading ? <Loading /> : error ? <ErrorBox error={error} /> : !data?.length ? (
        <Empty title="No topics yet" action={<button className="btn" onClick={() => setAdding(true)}>Create a topic</button>}>
          Topics are built on the promising cells of the topic map and the promising items in Topic lenses.
        </Empty>
      ) : (
        <div className="grid grid-cards">{data.map((t) => <TopicTile key={t.code} t={t} />)}</div>
      )}
      {adding && <NewTopicModal onClose={() => setAdding(false)} />}
    </div>
  );
}
