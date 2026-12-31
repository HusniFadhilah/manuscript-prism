"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { api } from "@/lib/api";
import { errorText, useLang } from "@/lib/i18n";
import { AUDIT, PROFILE, label } from "@/lib/labels";
import { runAudit } from "@/lib/audit";
import type { DocSummary } from "@/lib/types";

export default function Workspace() {
  const { t, lang } = useLang();
  const router = useRouter();
  const [docs, setDocs] = useState<DocSummary[] | null>(null);
  const [retention, setRetention] = useState(30);
  const [file, setFile] = useState<File | null>(null);
  const [profile, setProfile] = useState("other");
  const [auditType, setAuditType] = useState("full");
  const [online, setOnline] = useState(false);
  const [req, setReq] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const r = await api<{ documents: DocSummary[]; settings: { retention_days: number } }>("/api/documents");
      setDocs(r.documents);
      setRetention(r.settings.retention_days);
    } catch (e) { setError(errorText(e, lang)); setDocs([]); }
  }, [lang]);
  useEffect(() => { load(); }, [load]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setError("");
    try {
      setBusy(t("Uploading and reading the file…", "Mengunggah dan membaca berkas…"));
      const form = new FormData();
      form.append("file", file);
      const { id } = await api<{ id: string }>("/api/documents", { method: "POST", body: form });
      const requirements = Object.fromEntries(Object.entries(req).filter(([, v]) => Number(v) > 0).map(([k, v]) => [k, Number(v)]));
      await runAudit(id, { profile, audit_type: auditType, online, requirements: Object.keys(requirements).length ? requirements : null },
        (stage, detail) => setBusy(`${t("Running", "Menjalankan")}: ${stage || t("queued", "antre")} ${detail}`));
      router.push(`/review/?doc=${id}`);
    } catch (e) { setError(errorText(e, lang)); setBusy(""); load(); }
  }

  async function remove(id: string) {
    if (!confirm(t("Delete this document, its audits and reviews permanently?", "Hapus permanen dokumen ini beserta audit dan tinjauannya?"))) return;
    try { await api(`/api/documents/${id}`, { method: "DELETE" }); } catch (e) { setError(errorText(e, lang)); }
    load();
  }

  const reqFields: [string, string][] = [
    ["max_words", t("Max words", "Maks. kata")], ["max_abstract_words", t("Max abstract words", "Maks. kata abstrak")],
    ["min_keywords", t("Min keywords", "Min. kata kunci")], ["max_keywords", t("Max keywords", "Maks. kata kunci")], ["max_references", t("Max references", "Maks. referensi")],
  ];

  return (
    <Shell>
      <h1 className="text-2xl font-semibold">{t("Workspace", "Ruang kerja")}</h1>
      <form onSubmit={submit} className="card mt-4 space-y-4 p-4">
        <label className="block text-sm font-medium">{t("Manuscript file (DOCX, PDF, TEX, MD, TXT, ZIP; up to 25 MB)", "Berkas naskah (DOCX, PDF, TEX, MD, TXT, ZIP; maks. 25 MB)")}
          <input data-testid="file" type="file" required accept=".docx,.pdf,.tex,.md,.txt,.zip" className="input mt-1" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        </label>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="block text-sm font-medium">{t("Research type", "Jenis penelitian")}
            <select className="input mt-1" value={profile} onChange={(e) => setProfile(e.target.value)} data-testid="profile">
              {Object.keys(PROFILE).map((k) => <option key={k} value={k}>{label(PROFILE, k, lang)}</option>)}
            </select>
          </label>
          <label className="block text-sm font-medium">{t("Audit type", "Jenis audit")}
            <select className="input mt-1" value={auditType} onChange={(e) => setAuditType(e.target.value)}>
              {Object.keys(AUDIT).map((k) => <option key={k} value={k}>{label(AUDIT, k, lang)}</option>)}
            </select>
          </label>
        </div>
        <label className="flex gap-2 text-sm">
          <input type="checkbox" className="mt-1" checked={online} onChange={(e) => setOnline(e.target.checked)} data-testid="online" />
          <span><b>{t("Check references online.", "Periksa referensi secara daring.")}</b>{" "}
            <span className="muted">{t("Sends DOIs and reference-list entries (not the manuscript body) to Crossref, doi.org and DataCite.",
              "Mengirim DOI dan entri daftar pustaka (bukan isi naskah) ke Crossref, doi.org, dan DataCite.")}</span></span>
        </label>
        <details className="text-sm">
          <summary className="cursor-pointer font-medium">{t("Journal requirements (optional)", "Syarat jurnal (opsional)")}</summary>
          <div className="mt-2 grid gap-2 sm:grid-cols-3">
            {reqFields.map(([k, name]) => (
              <label key={k}>{name}<input type="number" min={1} className="input mt-1" value={req[k] ?? ""} onChange={(e) => setReq({ ...req, [k]: e.target.value })} /></label>
            ))}
          </div>
        </details>
        <button className="btn btn-primary w-full" disabled={!file || !!busy} data-testid="start">{busy || t("Upload and audit", "Unggah dan audit")}</button>
        {error && <p role="alert" className="note">{error}</p>}
      </form>

      <h2 className="mt-8 font-semibold">{t("Your documents", "Dokumen Anda")}</h2>
      {docs === null ? <p className="muted text-sm">…</p> : docs.length === 0 ? <p className="muted text-sm">{t("Nothing uploaded yet.", "Belum ada unggahan.")}</p> : (
        <ul className="mt-2 space-y-2">
          {docs.map((d) => (
            <li key={d.id} className="card flex flex-wrap items-center gap-2 p-3">
              <div className="min-w-0 flex-1"><p className="truncate text-sm font-medium">{d.filename}</p><p className="muted text-xs">v{d.version} · {d.created.slice(0, 16).replace("T", " ")} UTC</p></div>
              <Link className="btn" href={`/review/?doc=${d.id}`}>{t("Open", "Buka")}</Link>
              <button className="btn btn-danger" onClick={() => remove(d.id)}>{t("Delete", "Hapus")}</button>
            </li>
          ))}
        </ul>
      )}
      <p className="muted mt-4 text-sm">
        {t("Documents are deleted automatically after", "Dokumen dihapus otomatis setelah")}{" "}
        <select className="rounded border border-(--line) bg-(--panel) px-1" value={retention} aria-label={t("Retention in days", "Retensi dalam hari")}
          onChange={async (e) => { await api("/api/settings", { method: "PUT", body: JSON.stringify({ retention_days: Number(e.target.value) }) }); load(); }}>
          {[1, 7, 30, 90, 365].map((n) => <option key={n} value={n}>{n}</option>)}
        </select>{" "}{t("days", "hari")}. <Link className="underline" href="/privacy/">{t("Privacy details", "Detail privasi")}</Link>
      </p>
    </Shell>
  );
}
