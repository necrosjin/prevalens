import { api } from "../api/client";
import type { GapSummary, GapType } from "../api/types";
import { Section } from "./ui";
import { useAction } from "../lib/hooks";
import { useProfile } from "../lib/profile";

// The seven research gap types (Miles, 2017). Naming the type says exactly what a thesis would add.
export const GAP_TYPES: Record<GapType, { label: string; meaning: string }> = {
  evidence: { label: "Evidence gap", meaning: "Findings disagree, or a result rests on too little evidence." },
  knowledge: { label: "Knowledge gap", meaning: "It has simply not been studied." },
  practical: { label: "Practical-knowledge gap", meaning: "Practice differs from what research recommends." },
  methodological: { label: "Methodological gap", meaning: "Studied only with weak or limited methods." },
  empirical: { label: "Empirical gap", meaning: "A claim or model not yet tested with data here." },
  theoretical: { label: "Theoretical gap", meaning: "Theory does not explain what is observed." },
  population: { label: "Population gap", meaning: "A group, species, host or region is left out." },
};

export const gapMeaning = (k: GapType, plain?: boolean) => (plain && k === "population" ? "A group or region is left out." : GAP_TYPES[k].meaning);

export function GapTypeSelect({ code, value }: { code: string; value: GapType | null }) {
  const plain = useProfile()?.plain;
  const save = useAction((gap_type: string) => api.patch(`/api/gaps/${code}`, { gap_type: gap_type || null }), "Gap type saved");
  return (
    <select className="small" value={value ?? ""} onChange={(e) => save.run(e.target.value).catch(() => {})}
      title={value ? gapMeaning(value, plain) : "What kind of gap is it?"} style={{ maxWidth: 220 }}>
      <option value="">Type not set</option>
      {(Object.keys(GAP_TYPES) as GapType[]).map((k) => <option key={k} value={k}>{GAP_TYPES[k].label}</option>)}
    </select>
  );
}

/** Stated research gaps by type, for the papers in the evidence map's scope. */
export function GapTypeSummary({ gaps }: { gaps: GapSummary }) {
  if (!gaps.total) return null;
  return (
    <Section title="Research gaps the papers state" aside={`${gaps.total} in scope`}>
      <div className="grid grid-4">
        {(Object.keys(GAP_TYPES) as GapType[]).map((k) => (
          <div key={k} className="panel" title={GAP_TYPES[k].meaning}>
            <div className="small ink-2">{GAP_TYPES[k].label}</div>
            <div className="serif" style={{ fontSize: 24, color: gaps.by_type[k] ? "var(--accent)" : "var(--muted)" }}>{gaps.by_type[k] ?? 0}</div>
          </div>
        ))}
        <div className="panel"><div className="small ink-2">Type not set</div><div className="serif" style={{ fontSize: 24, color: "var(--muted)" }}>{gaps.by_type.untyped ?? 0}</div></div>
      </div>
      <p className="small muted">Label each gap on its paper's page. A topic that answers a gap several papers name, of a type you can
        say in one sentence, is easier to defend.</p>
    </Section>
  );
}
