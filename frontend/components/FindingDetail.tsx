"use client";
import { useEffect, useState } from "react";
import { useLang } from "@/lib/i18n";
import { MODULE, REVIEW, SEVERITY, SEVERITY_COLOR, VERIFICATION, label } from "@/lib/labels";
import type { Finding, ReviewStatus } from "@/lib/types";

type Props = { finding: Finding | null; onReview: (f: Finding, status: ReviewStatus, note: string) => void; onLocate: () => void };

function Row({ title, children }: { title: string; children: React.ReactNode }) {
  return <div className="mt-3"><h4 className="muted text-xs font-semibold uppercase tracking-wide">{title}</h4><div className="mt-1 text-sm leading-6">{children}</div></div>;
}

export default function FindingDetail({ finding: f, onReview, onLocate }: Props) {
  const { t, b, lang } = useLang();
  const [note, setNote] = useState("");
  useEffect(() => { setNote(f?.review_note ?? ""); }, [f?.id, f?.review_note]);
  if (!f) return <p className="muted text-sm">{t("Select a finding or a highlight to see its evidence.", "Pilih temuan atau sorotan untuk melihat buktinya.")}</p>;
  const loc = f.location;
  return (
    <section data-testid="detail" aria-live="polite">
      <div className="flex flex-wrap items-center gap-2">
        <span className="mono font-semibold">{f.id}</span>
        <span className="chip" style={{ color: SEVERITY_COLOR[f.severity] }}>{label(SEVERITY, f.severity, lang)}</span>
      </div>
      <p className="muted mt-1 text-xs">{label(MODULE, f.module, lang)} · {label(VERIFICATION, f.verification, lang)}</p>
      <p className="mt-2 font-semibold leading-6">{b(f.issue)}</p>
      {loc && (
        <Row title={t("Location", "Lokasi")}>
          {loc.page ? `${t("Page", "Halaman")} ${loc.page} · ` : ""}{loc.section_title || loc.section} · {t("paragraph", "paragraf")} {loc.paragraph}
          <button className="ml-2 underline" onClick={onLocate}>{t("Show in text", "Lihat di teks")}</button>
        </Row>
      )}
      {f.excerpt && <Row title={t("Original text", "Teks asli")}><blockquote className="serif border-l-2 border-(--line) pl-3 break-words">{f.excerpt}</blockquote></Row>}
      {f.evidence.length > 0 && (
        <Row title={t("Evidence", "Bukti")}>
          <ul className="space-y-2">
            {f.evidence.map((e, i) => (
              <li key={i}>
                {e.note && <span>{b(e.note)} </span>}
                {e.quote && <span className="serif break-words">“{e.quote}” </span>}
                {e.url && <a className="mono underline" href={e.url} target="_blank" rel="noreferrer noopener">{e.url}</a>}
              </li>
            ))}
          </ul>
        </Row>
      )}
      <Row title={t("How it was detected", "Cara deteksi")}>{b(f.method)}</Row>
      <Row title={t("Suggested action", "Saran tindakan")}>{b(f.action)}</Row>
      {f.source && <Row title={t("Source", "Sumber")}><span className="break-words">{f.source}</span></Row>}
      <Row title={t("Your review", "Tinjauan Anda")}>
        <textarea className="input" rows={2} maxLength={4000} value={note} onChange={(e) => setNote(e.target.value)} placeholder={t("Note (optional)", "Catatan (opsional)")} />
        <div className="mt-2 flex flex-wrap gap-2">
          {(["accepted", "modified", "verify", "dismissed", "open"] as ReviewStatus[]).map((s) => (
            <button key={s} className={`btn ${f.review_status === s ? "btn-primary" : ""}`} aria-pressed={f.review_status === s} onClick={() => onReview(f, s, note)}>
              {label(REVIEW, s, lang)}
            </button>
          ))}
        </div>
      </Row>
    </section>
  );
}
