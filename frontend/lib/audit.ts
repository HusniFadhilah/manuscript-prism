import { ApiError, api } from "./api";

export type Options = { profile: string; audit_type: string; online: boolean; requirements?: Record<string, number> | null };

/** Start an audit and poll real server-side stages until it finishes. */
export async function runAudit(documentId: string, options: Options, onStage: (stage: string, detail: string) => void) {
  const { job } = await api<{ job: string }>(`/api/documents/${documentId}/audits`, { method: "POST", body: JSON.stringify(options) });
  for (;;) {
    const s = await api<{ state: string; stage: string; detail: string; run: string | null }>(`/api/jobs/${job}`);
    if (s.state === "done") return s.run!;
    if (s.state === "failed") throw new ApiError(500, { en: "The audit failed on the server.", id: "Audit gagal di server." });
    onStage(s.stage, s.detail);
    await new Promise((r) => setTimeout(r, 400));
  }
}
