"use client";
import { useLang } from "@/lib/i18n";
import { CHECK, MODULE, REFSTATUS, label } from "@/lib/labels";
import type { CheckItem, Run } from "@/lib/types";

export function ReferencesView({ run, onJump }: { run: Run; onJump: (block: string) => void }) {
  const { t, lang } = useLang();
  if (!run.references.length) return <p className="muted text-sm">{t("No reference list was analysed in this audit.", "Daftar pustaka tidak dianalisis pada audit ini.")}</p>;
  return (
    <div>
      <p className="note mb-3">{t("“Unresolved” means no matching record was found in the services checked. It does not mean the reference is fabricated.",
        "“Belum terpecahkan” berarti tidak ada catatan yang cocok di layanan yang diperiksa. Bukan berarti referensinya palsu.")}</p>
      <ol className="space-y-2">
        {run.references.map((r, i) => (
          <li key={i} className="card p-3 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <span className="mono">{r.number ?? r.key ?? i + 1}</span><span className="chip muted">{label(REFSTATUS, r.status, lang)}</span>
              {r.match_method && <span className="muted text-xs">{t("match", "cocok")}: {r.match_method}</span>}
              <button className="ml-auto underline" onClick={() => onJump(r.block_id)}>{t("Show", "Lihat")}</button>
            </div>
            <p className="serif mt-1 break-words">{r.raw}</p>
            {r.doi && <a className="mono underline" href={`https://doi.org/${encodeURI(r.doi)}`} target="_blank" rel="noreferrer noopener">{r.doi}</a>}
          </li>
        ))}
      </ol>
    </div>
  );
}

export function StatisticsView({ run, onJump }: { run: Run; onJump: (block: string) => void }) {
  const { t } = useLang();
  if (!run.statistics.length) return <p className="muted text-sm">{t("No test reports with a statistic and degrees of freedom were found to recompute. This does not mean the statistics are correct.",
    "Tidak ada laporan uji dengan statistik dan derajat bebas untuk dihitung ulang. Ini bukan berarti statistiknya benar.")}</p>;
  return (
    <ul className="space-y-2">
      {run.statistics.map((c, i) => (
        <li key={i} className="card p-3 text-sm">
          <p className="mono break-words">{c.quote}</p>
          <p className="mt-1">{t("Reported", "Dilaporkan")}: <span className="mono">p {c.reported_p}</span> · {t("Recomputed", "Hitung ulang")}: <span className="mono">{c.computed_p === null ? "—" : c.computed_p < 0.001 ? "p < .001" : `p = ${c.computed_p.toFixed(3)}`}</span></p>
          <p className="mt-1 font-semibold" style={{ color: c.consistent ? "var(--green)" : "var(--coral)" }}>{c.consistent ? t("Consistent (within rounding)", "Konsisten (dalam pembulatan)") : t("Inconsistent", "Tidak konsisten")}
            <button className="ml-3 font-normal underline" style={{ color: "var(--ink)" }} onClick={() => onJump(c.block_id)}>{t("Show", "Lihat")}</button></p>
        </li>
      ))}
    </ul>
  );
}

function Checklist({ title, items }: { title: string; items: CheckItem[] }) {
  const { b, lang } = useLang();
  if (!items.length) return null;
  const color: Record<string, string> = { present: "var(--green)", partial: "var(--amber)", not_identified: "var(--coral)", not_applicable: "var(--gray)" };
  return (
    <div className="mb-5">
      <h3 className="mb-2 font-semibold">{title}</h3>
      <ul className="card divide-y divide-(--line)">
        {items.map((c) => <li key={c.key} className="flex justify-between gap-3 px-3 py-2 text-sm"><span>{b(c.label)}</span><span className="text-right font-medium" style={{ color: color[c.status] }}>{label(CHECK, c.status, lang)}</span></li>)}
      </ul>
    </div>
  );
}

export function CoverageView({ run }: { run: Run }) {
  const { t, b, lang } = useLang();
  return (
    <div>
      <h3 className="mb-2 font-semibold">{t("What this audit covered", "Cakupan audit ini")}</h3>
      <ul className="card mb-3 divide-y divide-(--line)">
        {run.coverage.map((c) => (
          <li key={c.module} className="px-3 py-2 text-sm">
            <span className="font-medium">{label(MODULE, c.module, lang)}</span> — <span style={{ color: c.status === "completed" ? "var(--green)" : "var(--amber)" }}>{c.status === "completed" ? t("completed", "selesai") : c.status === "partial" ? t("partial", "sebagian") : t("needs input", "butuh masukan")}</span>
            {c.note && <p className="muted">{b(c.note)}</p>}
          </li>
        ))}
      </ul>
      <p className="note mb-5">{t("An absence of findings is not evidence of correctness. Figures, images, equations and claim-to-source support are not checked.",
        "Tidak adanya temuan bukan bukti kebenaran. Gambar, persamaan, dan dukungan sumber terhadap klaim tidak diperiksa.")}</p>
      {run.warnings.map((w, i) => <p key={i} className="note mb-2">{b(w)}</p>)}
      <Checklist title={t("Structure checklist", "Daftar periksa struktur")} items={run.checklist} />
      <Checklist title={t("Methodology reporting checklist", "Daftar periksa pelaporan metodologi")} items={run.method_checklist} />
      {run.submission.length > 0 && (
        <>
          <h3 className="mb-2 font-semibold">{t("Journal requirements", "Syarat jurnal")}</h3>
          <ul className="card divide-y divide-(--line)">
            {run.submission.map((r) => <li key={r.key} className="flex justify-between gap-3 px-3 py-2 text-sm"><span>{b(r.label)}</span><span className="mono" style={{ color: r.ok ? "var(--green)" : "var(--coral)" }}>{r.value} / {r.requirement}</span></li>)}
          </ul>
        </>
      )}
    </div>
  );
}
