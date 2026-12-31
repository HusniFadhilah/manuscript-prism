import type { Finding, Severity } from "./types";

export const RANK: Record<Severity, number> = { critical: 0, major: 1, moderate: 2, minor: 3, info: 4 };

export type Segment = { text: string; ids: string[]; severity: Severity | null };

/** Split a block's text at finding boundaries; overlapping spans keep every finding id. */
export function segments(text: string, findings: Finding[]): Segment[] {
  const spans = findings
    .filter((f) => f.location && f.location.end > f.location.start)
    .map((f) => ({ f, start: Math.max(0, f.location!.start), end: Math.min(text.length, f.location!.end) }))
    .filter((s) => s.end > s.start);
  const cuts = [...new Set([0, text.length, ...spans.flatMap((s) => [s.start, s.end])])].sort((a, b) => a - b);
  const out: Segment[] = [];
  for (let i = 0; i < cuts.length - 1; i++) {
    const [a, b] = [cuts[i], cuts[i + 1]];
    const here = spans.filter((s) => s.start <= a && s.end >= b).sort((x, y) => RANK[x.f.severity] - RANK[y.f.severity]);
    out.push({ text: text.slice(a, b), ids: here.map((s) => s.f.id), severity: here[0]?.f.severity ?? null });
  }
  return out;
}

/** Clicking an already selected highlight moves to the next finding on the same span. */
export function nextId(ids: string[], selected: string | null): string {
  const i = selected ? ids.indexOf(selected) : -1;
  return ids[(i + 1) % ids.length];
}
