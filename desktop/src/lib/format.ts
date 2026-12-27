import type { CellStatus, GateOverall, GateResult, Role, TopicStatus, Who } from "../api/types";

// Amounts are stored in the currency of the student's profile (the API names them *_pkr for history).
let CURRENCY = "";            // set from the profile when the app loads
export function setCurrency(code: string | null | undefined): void { CURRENCY = code || ""; }
export function currency(): string { return CURRENCY; }

export function pkr(n: number | null | undefined): string {
  if (n === null || n === undefined) return "—";
  return `${CURRENCY} ${Math.round(n).toLocaleString("en-US")}`.trim();
}

export function pkrRange(low: number | null | undefined, high: number | null | undefined): string {
  if (low == null && high == null) return "No estimate";
  if (low == null || high == null || low === high) return pkr(low ?? high);
  return `${pkr(low)} – ${Math.round(high).toLocaleString("en-US")}`;
}

export function kpkr(n: number | null | undefined): string {
  if (n == null) return "—";
  return n >= 1000 ? `${Math.round(n / 1000).toLocaleString("en-US")}k` : String(Math.round(n));
}

export function score(n: number | null | undefined, digits = 1): string {
  if (n === null || n === undefined) return "—";
  return Number.isInteger(n) ? String(n) : n.toFixed(digits);
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function date(iso: string | null | undefined): string {
  if (!iso) return "—";
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  if (!m) return iso;
  return `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]} ${m[1]}`;
}

export function dateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return `${date(iso)}, ${d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })}`;
}

export function ago(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso).getTime();
  const s = Math.max(0, (Date.now() - d) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  if (s < 86400 * 7) return `${Math.floor(s / 86400)} d ago`;
  return date(iso);
}

/** What a ranking's chances are about: the top 3, or first place when only two or three topics are ranked. */
export const chanceOf = (topK: number) => topK === 1 ? "chance of coming first" : `chance of top ${topK}`;

export const ACTOR_LABEL: Record<Who, string> = { me: "You", claude: "Claude", import: "Import", system: "System" };

export const CELL_STATUS: Record<CellStatus, { label: string; tone: string }> = {
  to_verify: { label: "To verify", tone: "" },
  verified: { label: "Verified", tone: "tone-ok" },
  promising: { label: "Promising", tone: "tone-accent" },
  dropped: { label: "Dropped", tone: "tone-bad" },
};

export const GATE: Record<GateOverall, { label: string; tone: string }> = {
  pass: { label: "Gate passed", tone: "tone-ok" },
  fail: { label: "Gate failed", tone: "tone-bad" },
  pending: { label: "Gate pending", tone: "tone-warn" },
};

export const GATE_RESULT: Record<GateResult, { label: string; tone: string }> = {
  pass: { label: "Pass", tone: "tone-ok" },
  fail: { label: "Fail", tone: "tone-bad" },
  unknown: { label: "Unknown", tone: "tone-warn" },
};

export const TOPIC_STATUS: Record<TopicStatus, string> = {
  idea: "Idea", candidate: "Candidate", shortlisted: "Shortlisted", finalist: "Finalist", chosen: "Chosen", dropped: "Dropped",
};

export const ROLE_LABEL: Record<Role, string> = {
  supports_need: "Shows the need",
  names_gap: "Names the gap",
  prior_work: "Prior work (threatens novelty)",
  method: "Method precedent",
  against: "Against",
  context: "Context",
};

export const EVIDENCE_TYPE: Record<string, string> = {
  systematic_review: "Systematic review", review: "Review", primary: "Primary study", preprint: "Preprint", grey: "Grey literature",
};

export function tierTone(tier: string | null | undefined): string {
  return tier === "severe" ? "tone-severe" : tier === "intermediate" ? "tone-intermediate" : tier === "low" ? "tone-low" : "";
}

export function titleCase(s: string | null | undefined): string {
  if (!s) return "";
  return s.charAt(0).toUpperCase() + s.slice(1);
}

export function splitCodes(text: string): string[] {
  return text.split(/[\s,;]+/).map((s) => s.trim().toUpperCase()).filter(Boolean);
}
