export type Lang = "en" | "id";
export type Bi = Record<Lang, string>;
export type Severity = "critical" | "major" | "moderate" | "minor" | "info";
export type ReviewStatus = "open" | "accepted" | "dismissed" | "modified" | "verify";

export type Location = { block_id: string; page: number | null; section: string; section_title: string; paragraph: number; start: number; end: number };
export type Evidence = { quote?: string; page?: number | null; block_id?: string; url?: string; note?: Bi };
export type Finding = {
  id: string; module: string; rule: string; severity: Severity; verification: string; location: Location | null;
  excerpt: string; issue: Bi; action: Bi; method: Bi; evidence: Evidence[]; source: string; fingerprint: string;
  review_status: ReviewStatus; review_note: string;
};
export type Block = { id: string; type: string; text: string; section: string; section_title: string; page: number | null; para: number; rows: string[][] | null; label: string };
export type CheckItem = { key: string; label: Bi; status: string };
export type Reference = { number: number | null; key: string | null; raw: string; doi: string | null; status: string; match_method: string | null; block_id: string; updates?: unknown[]; cited_in?: unknown[] };
export type StatCheck = { block_id: string; page: number | null; test: string; statistic: string | number; df: number[]; reported_p: string; computed_p: number | null; consistent: boolean; quote: string };
export type Run = {
  id: string; document_id: string; findings: Finding[]; coverage: { module: string; status: string; note: Bi | null }[];
  checklist: CheckItem[]; method_checklist: CheckItem[]; statistics: StatCheck[]; references: Reference[];
  submission: { key: string; label: Bi; value: number; requirement: number; ok: boolean }[];
  profile: string; audit_type: string; online: boolean; created: string; warnings: Bi[];
  summary: { total: number; by_severity: Record<Severity, number>; verified: number; candidates: number; insufficient: number; unresolved_references: number; statistics_recomputed: number };
};
export type DocumentData = {
  id: string; version: number; parent: string | null; created: string;
  parsed: { filename: string; format: string; blocks: Block[]; title: string; language: string; pages: number | null; warnings: Bi[] };
  run: Run | null;
};
export type DocSummary = { id: string; parent: string | null; version: number; filename: string; format: string; created: string; run: string | null };
