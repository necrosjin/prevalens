import { useState } from "react";
import { api } from "../api/client";
import type { CostBand, RankingSettings, SettingsResponse } from "../api/types";
import { Field, Section } from "./ui";
import { Icon } from "./Icon";
import { currency, pkr } from "../lib/format";
import { useAction } from "../lib/hooks";
import { useProfile } from "../lib/profile";

// ------------------------------------------------------------------ cost bands
export function CostBandsEditor({ s }: { s: SettingsResponse }) {
  const current = s.values.cost_bands ?? s.overview.cost_bands ?? [];
  const [rows, setRows] = useState<CostBand[]>(current);
  const save = useAction((value: object) => api.put("/api/settings/cost_bands", { value }), "Cost bands saved");
  const set = (i: number, patch: Partial<CostBand>) => setRows(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  return (
    <Section title="Cost bands" aside="each band starts where the previous one ends">
      <div className="card stack">
        <table className="table">
          <thead><tr><th>Band</th><th>From</th><th>Up to ({currency() || "amount"})</th><th /></tr></thead>
          <tbody>
            {rows.map((r, i) => {
              const from = i === 0 ? 0 : rows[i - 1].max_pkr ?? 0;
              const last = i === rows.length - 1;
              return (
                <tr key={i}>
                  <td style={{ width: 180 }}><input type="text" value={r.band} onChange={(e) => set(i, { band: e.target.value })} /></td>
                  <td className="small">{pkr(from)}</td>
                  <td style={{ width: 200 }}>{last ? <span className="muted small">and above</span> :
                    <input type="number" value={r.max_pkr ?? ""} onChange={(e) => set(i, { max_pkr: e.target.value === "" ? null : Number(e.target.value) })} />}</td>
                  <td style={{ width: 44 }}>{rows.length > 1 && <button className="btn btn-ghost btn-icon btn-sm" title="Remove band"
                    onClick={() => setRows(rows.filter((_, j) => j !== i))}><Icon name="trash" size={14} /></button>}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        <div className="row">
          <button className="btn btn-sm" onClick={() => setRows([...rows.slice(0, -1), { ...rows[rows.length - 1], max_pkr: (rows[rows.length - 2]?.max_pkr ?? 0) * 2 || 100_000 }, { band: "New band", min_pkr: null, max_pkr: null }])}>
            <Icon name="plus" size={14} />Add band</button>
          <button className="btn btn-sm btn-ghost" onClick={() => setRows(s.defaults.cost_bands)}>Reset to defaults</button>
          <span className="spacer" />
          <button className="btn btn-primary" disabled={save.busy}
            onClick={() => save.run(rows.map((r) => ({ band: r.band, max_pkr: r.max_pkr }))).catch(() => {})}>Save cost bands</button>
        </div>
      </div>
    </Section>
  );
}

// ------------------------------------------------------------------ ranking settings
type Form = Record<string, string>;

function toForm(r: RankingSettings): Form {
  return {
    runs: String(r.simulation.runs), weight_jitter: String(Math.round(r.simulation.weight_jitter * 100)), seed: String(r.simulation.seed),
    spread_high: String(r.simulation.score_spread.high), spread_medium: String(r.simulation.score_spread.medium),
    spread_low: String(r.simulation.score_spread.low), model_share: String(Math.round(r.judgement.model_share * 100)),
    finalists_min: String(r.judgement.finalists_min), finalists_max: String(r.judgement.finalists_max),
    high_min_points: String(r.confidence.high_min_points), medium_min_points: String(r.confidence.medium_min_points),
    w_systematic_review: String(r.evidence_weights.systematic_review), w_review: String(r.evidence_weights.review),
    w_primary: String(r.evidence_weights.primary), w_preprint: String(r.evidence_weights.preprint), w_grey: String(r.evidence_weights.grey),
    years: String(r.evidence_recency.years), old_factor: String(r.evidence_recency.old_factor), flag_gap: String(r.novelty_signal.flag_gap),
    q_low: String(r.evidence_quality.low), q_moderate: String(r.evidence_quality.moderate), q_high: String(r.evidence_quality.high),
    q_unappraised: String(r.evidence_quality.unappraised), require_framing: r.research_rules.require_framing ? "1" : "0",
  };
}

function current(s: SettingsResponse): RankingSettings {
  const d = s.defaults;
  const v = s.values;
  return {
    simulation: { ...d.simulation, ...v.simulation, score_spread: { ...d.simulation.score_spread, ...v.simulation?.score_spread } },
    judgement: { ...d.judgement, ...v.judgement }, confidence: { ...d.confidence, ...v.confidence },
    evidence_weights: { ...d.evidence_weights, ...v.evidence_weights }, evidence_recency: { ...d.evidence_recency, ...v.evidence_recency },
    novelty_signal: { ...d.novelty_signal, ...v.novelty_signal },
    evidence_quality: { ...d.evidence_quality, ...v.evidence_quality }, research_rules: { ...d.research_rules, ...v.research_rules },
  };
}

export function RankingSettingsEditor({ s }: { s: SettingsResponse }) {
  const [f, setF] = useState<Form>(() => toForm(current(s)));
  const plain = useProfile()?.plain;
  const save = useAction(async (form: Form) => {
    const n = (k: string) => Number(form[k]);
    await api.put("/api/settings/simulation", { value: { runs: n("runs"), weight_jitter: n("weight_jitter") / 100, seed: n("seed"),
      score_spread: { high: n("spread_high"), medium: n("spread_medium"), low: n("spread_low") } } });
    await api.put("/api/settings/judgement", { value: { model_share: n("model_share") / 100, finalists_min: n("finalists_min"), finalists_max: n("finalists_max") } });
    await api.put("/api/settings/confidence", { value: { high_min_points: n("high_min_points"), medium_min_points: n("medium_min_points") } });
    await api.put("/api/settings/evidence_weights", { value: { systematic_review: n("w_systematic_review"), review: n("w_review"),
      primary: n("w_primary"), preprint: n("w_preprint"), grey: n("w_grey") } });
    await api.put("/api/settings/evidence_recency", { value: { years: n("years"), old_factor: n("old_factor") } });
    await api.put("/api/settings/novelty_signal", { value: { flag_gap: n("flag_gap") } });
    await api.put("/api/settings/evidence_quality", { value: { low: n("q_low"), moderate: n("q_moderate"), high: n("q_high"), unappraised: n("q_unappraised") } });
    await api.put("/api/settings/research_rules", { value: { require_framing: form.require_framing === "1" } });
  }, "Ranking settings saved");
  const input = (k: string, step = "any") => <input type="number" step={step} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} />;
  return (
    <Section title="Ranking settings" aside="the defaults work as they are; change them only if you have a reason">
      <details className="card">
        <summary className="strong" style={{ cursor: "pointer" }}>Show the ranking's settings</summary>
        <div className="stack loose" style={{ marginTop: 16 }}>
          <div>
            <div className="kicker" style={{ marginBottom: 8 }}>Robustness simulation</div>
            <div className="grid grid-3">
              <Field label="Simulated runs" hint="1,000–50,000">{input("runs", "1000")}</Field>
              <Field label="Weight variation (±%)" hint="Each weight varies by up to this">{input("weight_jitter", "1")}</Field>
              <Field label="Seed" hint="Same seed, same result">{input("seed", "1")}</Field>
              <Field label="Score error, high confidence (±)">{input("spread_high", "0.1")}</Field>
              <Field label="Score error, medium (±)">{input("spread_medium", "0.1")}</Field>
              <Field label="Score error, low (±)">{input("spread_low", "0.1")}</Field>
            </div>
          </div>
          <div>
            <div className="kicker" style={{ marginBottom: 8 }}>Finalists and your judgement</div>
            <div className="grid grid-3">
              <Field label="Model's share of the combined score (%)" hint="The rest is your head-to-head judgement">{input("model_share", "5")}</Field>
              <Field label="Minimum finalists">{input("finalists_min", "1")}</Field>
              <Field label="Maximum finalists">{input("finalists_max", "1")}</Field>
            </div>
          </div>
          <div>
            <div className="kicker" style={{ marginBottom: 8 }}>Confidence and evidence</div>
            <div className="grid grid-3">
              <Field label="Points for high confidence">{input("high_min_points", "0.5")}</Field>
              <Field label="Points for medium confidence">{input("medium_min_points", "0.5")}</Field>
              {!plain && <Field label="Novelty disagreement gap" hint="Score vs OpenAlex signal">{input("flag_gap", "0.5")}</Field>}
              <Field label="Systematic review counts">{input("w_systematic_review", "0.1")}</Field>
              <Field label="Review counts">{input("w_review", "0.1")}</Field>
              <Field label="Primary study counts">{input("w_primary", "0.1")}</Field>
              <Field label="Preprint counts">{input("w_preprint", "0.1")}</Field>
              <Field label="Grey literature counts">{input("w_grey", "0.1")}</Field>
              <Field label="Papers older than (years)…">{input("years", "1")}</Field>
              <Field label="…count this much">{input("old_factor", "0.1")}</Field>
            </div>
          </div>
          {!plain && <div>
            <div className="kicker" style={{ marginBottom: 8 }}>Risk of bias and research design</div>
            <div className="grid grid-3">
              <Field label="Paper at low risk of bias counts">{input("q_low", "0.1")}</Field>
              <Field label="…moderate risk counts">{input("q_moderate", "0.1")}</Field>
              <Field label="…high risk counts">{input("q_high", "0.1")}</Field>
              <Field label="Paper not appraised counts">{input("q_unappraised", "0.1")}</Field>
              <Field label="Rank only framed topics" hint="A topic needs a framed question that its design can answer (strongly recommended)">
                <select value={f.require_framing} onChange={(e) => setF({ ...f, require_framing: e.target.value })}><option value="1">Yes</option><option value="0">No</option></select>
              </Field>
            </div>
          </div>}
          <div className="row">
            <button className="btn btn-ghost" onClick={() => setF(toForm(s.defaults))}>Reset to defaults</button>
            <span className="spacer" />
            <button className="btn btn-primary" disabled={save.busy} onClick={() => save.run(f).catch(() => {})}>Save ranking settings</button>
          </div>
        </div>
      </details>
    </Section>
  );
}
