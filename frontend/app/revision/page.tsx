"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { api, download } from "@/lib/api";
import { errorText, useLang } from "@/lib/i18n";
import type { Bi, DocSummary, Finding } from "@/lib/types";

type Change = { kind: "added" | "removed" | "modified"; section: string; old: string; new: string; numbers_removed: string[]; numbers_added: string[]; citations_removed: string[]; citations_added: string[] };
type Row = { reviewer: string | number; number: string | number; comment: string; response: string; status: string; reason: Bi; quotes: { text: string; found: boolean }[]; evidence: { section: string; text: string; page: number | null }[] };
type Result = { changes: Change[]; sections_added: string[]; sections_removed: string[]; matrix: Row[]; findings: { no_longer_detected: Finding[]; persisting: Finding[]; new: Finding[] } };

export default function Revision() {
  const { t, b, lang } = useLang();
  const [docs, setDocs] = useState<DocSummary[]>([]);
  const [oldId, setOld] = useState("");
  const [newId, setNew] = useState("");
  const [comments, setComments] = useState("");
  const [response, setResponse] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try { setDocs((await api<{ documents: DocSummary[] }>("/api/documents")).documents); } catch (e) { setError(errorText(e, lang)); }
  }, [lang]);
  useEffect(() => { load(); }, [load]);

  async function uploadRevision(file: File | undefined) {
    if (!file) return;
    setBusy(true); setError("");
    try {
      const form = new FormData();
      form.append("file", file);
      if (oldId) form.append("parent", oldId);
      const r = await api<{ id: string }>("/api/documents", { method: "POST", body: form });
      await load();
      setNew(r.id);
    } catch (e) { setError(errorText(e, lang)); }
    setBusy(false);
  }

  async function fromFile(file: File | undefined, set: (s: string) => void) {
    if (!file) return;
    try {
      const form = new FormData();
      form.append("file", file);
      set((await api<{ text: string }>("/api/extract-text", { method: "POST", body: form })).text);
    } catch (e) { setError(errorText(e, lang)); }
  }

  const payload = (extra: object = {}) => ({ method: "POST", body: JSON.stringify({ old: oldId, new: newId, comments, response, lang, ...extra }) });
  async function compare() {
    setBusy(true); setError(""); setResult(null);
    try { setResult(await api<Result>("/api/compare", payload())); } catch (e) { setError(errorText(e, lang)); }
    setBusy(false);
  }

  const status: Record<string, [string, string, string]> = {
    addressed: [t("Addressed", "Ditanggapi"), "var(--green)", ""], partial: [t("Partially addressed", "Ditanggapi sebagian"), "var(--amber)", ""],
    not_identified: [t("Not identified in revision", "Tidak ditemukan di revisi"), "var(--coral)", ""], verify: [t("Requires additional verification", "Perlu verifikasi tambahan"), "var(--violet)", ""],
    justified: [t("Addressed through justification", "Ditanggapi dengan justifikasi"), "var(--blue)", ""],
  };
  const picker = (value: string, set: (v: string) => void, name: string) => (
    <label className="block text-sm font-medium">{name}
      <select className="input mt-1" value={value} onChange={(e) => set(e.target.value)}>
        <option value="">—</option>
        {docs.map((d) => <option key={d.id} value={d.id}>{d.filename} (v{d.version})</option>)}
      </select>
    </label>
  );
  const textBox = (value: string, set: (v: string) => void, name: string, placeholder: string) => (
    <div>
      <label className="block text-sm font-medium">{name}<textarea className="input mt-1" rows={5} value={value} onChange={(e) => set(e.target.value)} placeholder={placeholder} /></label>
      <label className="muted text-xs">{t("or load a file", "atau muat berkas")} <input type="file" accept=".txt,.md,.docx,.pdf" onChange={(e) => fromFile(e.target.files?.[0], set)} /></label>
    </div>
  );

  return (
    <Shell>
      <h1 className="text-2xl font-semibold">{t("Revision tracker", "Pelacak revisi")}</h1>
      <p className="muted mt-1 text-sm">{t("Upload the original in the", "Unggah naskah asli di")} <Link className="underline" href="/workspace/">{t("workspace", "ruang kerja")}</Link>, {t("then add the revision here.", "lalu tambahkan revisinya di sini.")}</p>
      <div className="card mt-4 space-y-4 p-4">
        {picker(oldId, setOld, t("Original version", "Versi asli"))}
        {picker(newId, setNew, t("Revised version", "Versi revisi"))}
        <label className="block text-sm">{t("Upload a revision", "Unggah revisi")}<input data-testid="revision-file" type="file" className="input mt-1" accept=".docx,.pdf,.tex,.md,.txt,.zip" onChange={(e) => uploadRevision(e.target.files?.[0])} /></label>
        {textBox(comments, setComments, t("Reviewer comments (optional)", "Komentar penelaah (opsional)"), "Reviewer 1\n1. …\n2. …")}
        {textBox(response, setResponse, t("Response to reviewers (optional)", "Respons untuk penelaah (opsional)"), "1. …\nResponse: …")}
        <button className="btn btn-primary w-full" disabled={!oldId || !newId || oldId === newId || busy} onClick={compare} data-testid="compare">{busy ? t("Working…", "Memproses…") : t("Compare", "Bandingkan")}</button>
        {error && <p role="alert" className="note">{error}</p>}
      </div>

      {result && (
        <div data-testid="compare-result">
          {result.matrix.length > 0 && (
            <section className="mt-6">
              <h2 className="font-semibold">{t("Response matrix", "Matriks respons")}</h2>
              <p className="note mt-2">{t("Status reflects evidence found in the revision, not whether the reviewer will be satisfied.", "Status mencerminkan bukti di revisi, bukan apakah penelaah akan puas.")}</p>
              <div className="mt-2 flex gap-2">
                {["csv", "md", "docx"].map((f) => <button key={f} className="btn" onClick={() => download("/api/compare", `response-matrix.${f}`, payload({ format: f })).catch((e) => setError(errorText(e, lang)))}>{f.toUpperCase()}</button>)}
              </div>
              <ul className="mt-2 space-y-3">
                {result.matrix.map((r, i) => (
                  <li key={i} className="card p-3 text-sm">
                    <p className="font-semibold" style={{ color: status[r.status]?.[1] }}>{t("Reviewer", "Penelaah")} {r.reviewer} · #{r.number} — {status[r.status]?.[0] ?? r.status}</p>
                    <p className="mt-1">{r.comment}</p>
                    {r.response && <p className="muted mt-1">{t("Author", "Penulis")}: {r.response}</p>}
                    <p className="mt-1">{b(r.reason)}</p>
                    {r.quotes.map((q, j) => <p key={j} className="serif mt-1" style={{ color: q.found ? undefined : "var(--coral)" }}>{q.found ? "✓" : "✗"} “{q.text}”</p>)}
                    {r.evidence.map((e, j) => <blockquote key={j} className="serif mt-2 border-l-2 border-(--line) pl-3">{e.text}<span className="muted block font-sans text-xs">{e.section}{e.page ? ` · ${t("p.", "hlm.")} ${e.page}` : ""}</span></blockquote>)}
                  </li>
                ))}
              </ul>
            </section>
          )}
          <section className="mt-6">
            <h2 className="font-semibold">{t("Audit findings between versions", "Temuan audit antar versi")}</h2>
            <p className="muted text-xs">{t("Offline modules only, same settings for both versions.", "Hanya modul luring, pengaturan sama untuk kedua versi.")}</p>
            {([["no_longer_detected", t("No longer detected", "Tidak terdeteksi lagi")], ["persisting", t("Still present", "Masih ada")], ["new", t("New in revision", "Baru di revisi")]] as const).map(([k, name]) => (
              <details key={k} className="card mt-2 p-3 text-sm"><summary className="cursor-pointer font-medium">{name}: {result.findings[k].length}</summary>
                <ul className="mt-2 list-disc pl-5">{result.findings[k].map((f, i) => <li key={i}>{b(f.issue)}</li>)}</ul></details>
            ))}
          </section>
          <section className="mt-6">
            <h2 className="font-semibold">{t("Text changes", "Perubahan teks")} ({result.changes.length})</h2>
            {(result.sections_added.length > 0 || result.sections_removed.length > 0) && <p className="muted text-sm">+ {result.sections_added.join(", ") || "—"} / − {result.sections_removed.join(", ") || "—"}</p>}
            <ul className="mt-2 space-y-2">
              {result.changes.slice(0, 200).map((c, i) => (
                <li key={i} className="card p-3 text-sm">
                  <p className="muted text-xs">{c.kind === "added" ? t("Added", "Ditambahkan") : c.kind === "removed" ? t("Removed", "Dihapus") : t("Modified", "Diubah")} · {c.section}</p>
                  {c.old && <p className="serif line-through opacity-60">{c.old}</p>}
                  {c.new && <p className="serif">{c.new}</p>}
                  {(c.numbers_removed.length > 0 || c.numbers_added.length > 0) && <p className="mono mt-1">{t("numbers", "angka")}: {c.numbers_removed.join(", ") || "—"} → {c.numbers_added.join(", ") || "—"}</p>}
                  {c.citations_removed.length > 0 && <p className="mt-1 text-(--coral)">{t("Citations removed", "Sitasi dihapus")}: {c.citations_removed.join(", ")}</p>}
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </Shell>
  );
}
