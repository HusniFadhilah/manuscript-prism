"use client";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import Shell from "@/components/Shell";
import DocumentView from "@/components/DocumentView";
import FindingDetail from "@/components/FindingDetail";
import { CoverageView, ReferencesView, StatisticsView } from "@/components/Views";
import { api, download } from "@/lib/api";
import { runAudit } from "@/lib/audit";
import { errorText, useLang } from "@/lib/i18n";
import { MODULE, REVIEW, SEVERITY, SEVERITY_COLOR, VERIFICATION, label } from "@/lib/labels";
import type { DocumentData, Finding, ReviewStatus } from "@/lib/types";

type Pane = "list" | "doc" | "detail";
type View = "document" | "coverage" | "references" | "statistics";
const EMPTY = { severity: "", module: "", verification: "", review: "" };

export default function Review() {
  const { t, b, lang } = useLang();
  const [id, setId] = useState<string | null>(null);
  const [data, setData] = useState<DocumentData | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [filter, setFilter] = useState(EMPTY);
  const [pane, setPane] = useState<Pane>("list");
  const [view, setView] = useState<View>("document");
  const [jump, setJump] = useState<{ block: string; n: number } | null>(null);

  useEffect(() => { setId(new URLSearchParams(window.location.search).get("doc") ?? ""); }, []);
  const load = useCallback(async () => {
    if (!id) return;
    try { setData(await api<DocumentData>(`/api/documents/${id}`)); setError(""); }
    catch (e) { setError(errorText(e, lang)); }
  }, [id, lang]);
  useEffect(() => { load(); }, [load]);

  // Scroll after the document pane is visible.
  useEffect(() => {
    if (!jump) return;
    document.querySelector(`[data-block="${jump.block}"]`)?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [jump]);

  const run = data?.run ?? null;
  const findings = useMemo(() => run?.findings ?? [], [run]);
  const shown = useMemo(() => findings.filter((f) =>
    (!filter.severity || f.severity === filter.severity) && (!filter.module || f.module === filter.module) &&
    (!filter.verification || f.verification === filter.verification) && (!filter.review || f.review_status === filter.review)), [findings, filter]);
  const current = findings.find((f) => f.id === selected) ?? null;

  const goto = (block: string) => { setView("document"); setPane("doc"); setJump((j) => ({ block, n: (j?.n ?? 0) + 1 })); };
  const pickFromList = (f: Finding) => {
    setSelected(f.id);
    if (window.matchMedia("(max-width: 1023px)").matches) setPane("detail");
    else if (f.location) goto(f.location.block_id);
  };
  const pickFromText = (fid: string) => { setSelected(fid); setPane("detail"); };

  async function review(f: Finding, status: ReviewStatus, note: string) {
    try {
      await api(`/api/runs/${run!.id}/findings/${f.fingerprint}`, { method: "PUT", body: JSON.stringify({ status, note }) });
      setData((d) => d && d.run ? { ...d, run: { ...d.run, findings: d.run.findings.map((x) => x.id === f.id ? { ...x, review_status: status, review_note: note } : x) } } : d);
    } catch (e) { setError(errorText(e, lang)); }
  }

  async function exportAs(fmt: string) {
    if (!fmt || !run) return;
    try { await download(`/api/runs/${run.id}/export/${fmt}?lang=${lang}`, `manuscript-prism-audit.${fmt}`); }
    catch (e) { setError(errorText(e, lang)); }
  }

  async function rerun() {
    if (!id) return;
    const online = confirm(t("Also check references online? DOIs and reference entries will be sent to Crossref, doi.org and DataCite. Cancel = stay offline.",
      "Periksa juga referensi secara daring? DOI dan entri pustaka akan dikirim ke Crossref, doi.org, dan DataCite. Batal = tetap luring."));
    try {
      setBusy(t("Running…", "Berjalan…"));
      await runAudit(id, { profile: run?.profile ?? "other", audit_type: "full", online }, (s, d) => setBusy(`${s} ${d}`));
      setSelected(null);
      await load();
    } catch (e) { setError(errorText(e, lang)); }
    setBusy("");
  }

  if (!data) return <Shell>{error || id === "" ? <p className="note">{error || t("No document selected.", "Belum ada dokumen dipilih.")} <Link className="underline" href="/workspace/">{t("Go to workspace", "Ke ruang kerja")}</Link></p> : <p className="muted">{t("Loading…", "Memuat…")}</p>}</Shell>;

  const options = (key: keyof typeof EMPTY, values: string[], table: Parameters<typeof label>[0], all: string) => (
    <select className="input" aria-label={all} value={filter[key]} onChange={(e) => setFilter({ ...filter, [key]: e.target.value })}>
      <option value="">{all}</option>
      {values.map((v) => <option key={v} value={v}>{label(table, v, lang)}</option>)}
    </select>
  );
  const uniq = (get: (f: Finding) => string) => [...new Set(findings.map(get))];
  const s = run?.summary;
  const show = (p: Pane) => (pane === p ? "" : "hidden lg:block");

  return (
    <Shell wide>
      <div className="flex flex-wrap items-center gap-2">
        <h1 className="w-full min-w-0 text-lg font-semibold break-words sm:w-auto sm:flex-1">{data.parsed.title || data.parsed.filename}</h1>
        {run && (
          <select className="input !w-auto" aria-label={t("Export report", "Ekspor laporan")} value="" onChange={(e) => exportAs(e.target.value)} data-testid="export">
            <option value="">{t("Export report…", "Ekspor laporan…")}</option>
            {["pdf", "docx", "xlsx", "csv", "md", "json"].map((f) => <option key={f} value={f}>{f.toUpperCase()}</option>)}
          </select>
        )}
        <button className="btn" onClick={rerun} disabled={!!busy}>{busy || (run ? t("Run again", "Audit ulang") : t("Run audit", "Jalankan audit"))}</button>
      </div>
      {error && <p role="alert" className="note mt-2">{error}</p>}
      {s && (
        <p className="muted mt-2 text-sm" data-testid="summary">
          {s.total} {t("findings", "temuan")} · {(Object.keys(SEVERITY) as (keyof typeof s.by_severity)[]).filter((k) => s.by_severity[k]).map((k) => `${s.by_severity[k]} ${label(SEVERITY, k, lang).toLowerCase()}`).join(", ") || t("none", "tidak ada")}
          {" · "}{s.verified} {t("verified", "terverifikasi")}, {s.candidates} {t("candidates", "indikasi")}
          {!run!.online && ` · ${t("references not checked online", "referensi tidak dicek daring")}`}
        </p>
      )}

      <div className="mt-3 flex gap-1 lg:hidden" role="tablist">
        {([["list", t("Findings", "Temuan")], ["doc", t("Document", "Dokumen")], ["detail", t("Detail", "Detail")]] as [Pane, string][]).map(([p, name]) => (
          <button key={p} role="tab" aria-selected={pane === p} className={`btn flex-1 ${pane === p ? "btn-primary" : ""}`} onClick={() => setPane(p)}>{name}</button>
        ))}
      </div>

      <div className="mt-3 grid gap-4 lg:grid-cols-[18rem_minmax(0,1fr)_22rem]">
        <aside className={`${show("list")} lg:max-h-[75vh] lg:overflow-y-auto`}>
          <div className="grid grid-cols-2 gap-2">
            {options("severity", Object.keys(SEVERITY), SEVERITY, t("All severities", "Semua tingkat"))}
            {options("module", uniq((f) => f.module), MODULE, t("All modules", "Semua modul"))}
            {options("verification", uniq((f) => f.verification), VERIFICATION, t("All verification", "Semua verifikasi"))}
            {options("review", Object.keys(REVIEW), REVIEW, t("All review states", "Semua status"))}
          </div>
          <ul className="mt-2 space-y-2">
            {shown.map((f) => (
              <li key={f.id}>
                <button data-testid="finding" onClick={() => pickFromList(f)} aria-current={selected === f.id}
                  className={`card w-full p-3 text-left text-sm ${selected === f.id ? "!border-(--blue) ring-1 ring-(--blue)" : ""} ${f.review_status === "dismissed" ? "opacity-50" : ""}`}
                  style={{ borderLeft: `4px solid ${SEVERITY_COLOR[f.severity]}` }}>
                  <span className="muted text-xs">{f.id} · {label(SEVERITY, f.severity, lang)} · {label(MODULE, f.module, lang)}</span>
                  <span className="mt-1 line-clamp-3">{b(f.issue)}</span>
                </button>
              </li>
            ))}
          </ul>
          {run && !shown.length && <p className="muted mt-3 text-sm">{findings.length ? t("No findings match these filters.", "Tidak ada temuan sesuai filter.") : t("No findings in the executed modules. That is not proof of correctness.", "Tidak ada temuan pada modul yang dijalankan. Itu bukan bukti kebenaran.")}</p>}
        </aside>

        <section className={show("doc")}>
          <div className="mb-2 flex gap-1 overflow-x-auto">
            {([["document", t("Text", "Teks")], ["coverage", t("Coverage", "Cakupan")], ["references", t("References", "Referensi")], ["statistics", t("Statistics", "Statistik")]] as [View, string][]).map(([v, name]) => (
              <button key={v} className={`btn whitespace-nowrap ${view === v ? "!border-(--blue) text-(--blue)" : ""}`} aria-pressed={view === v} onClick={() => setView(v)} disabled={v !== "document" && !run}>{name}</button>
            ))}
          </div>
          <div className={`lg:max-h-[75vh] lg:overflow-y-auto ${view === "document" ? "card p-4" : ""}`}>
            {view === "document" && <DocumentView blocks={data.parsed.blocks} findings={shown} selected={selected} onSelect={pickFromText} />}
            {run && view === "coverage" && <CoverageView run={run} />}
            {run && view === "references" && <ReferencesView run={run} onJump={goto} />}
            {run && view === "statistics" && <StatisticsView run={run} onJump={goto} />}
          </div>
        </section>

        <aside className={`${show("detail")} card h-fit p-4 lg:max-h-[75vh] lg:overflow-y-auto`}>
          <FindingDetail finding={current} onReview={review} onLocate={() => current?.location && goto(current.location.block_id)} />
        </aside>
      </div>
    </Shell>
  );
}
