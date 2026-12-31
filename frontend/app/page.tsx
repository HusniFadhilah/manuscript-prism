"use client";
import Link from "next/link";
import Shell from "@/components/Shell";
import { useLang } from "@/lib/i18n";

export default function Home() {
  const { t } = useLang();
  const modules: [string, string][] = [
    ["Document Engine", t("Reads DOCX, PDF, LaTeX, Markdown, TXT and ZIP sources.", "Membaca DOCX, PDF, LaTeX, Markdown, TXT, dan ZIP.")],
    ["Reference Prism", t("Matches citations to the list; checks DOIs and retraction notices.", "Mencocokkan sitasi dengan daftar pustaka; memeriksa DOI dan retraksi.")],
    ["Number Trace", t("Recomputes percentages and totals; compares abstract, text and tables.", "Menghitung ulang persentase dan total; membandingkan abstrak, teks, dan tabel.")],
    ["Structure Inspector", t("Looks for expected elements for your research type.", "Mencari unsur yang diharapkan untuk jenis penelitian Anda.")],
    ["Statistical Prism", t("Recomputes p-values from reported t, F, χ², r and z.", "Menghitung ulang nilai p dari t, F, χ², r, dan z.")],
    ["Revision Tracker", t("Links reviewer comments to evidence in the revision.", "Menautkan komentar penelaah dengan bukti di revisi.")],
  ];
  return (
    <Shell>
      <p className="text-sm font-semibold text-(--violet)">Every Claim. Every Citation. Every Detail.</p>
      <h1 className="serif mt-2 text-3xl font-semibold leading-tight">{t("Audit your manuscript before reviewers do.", "Audit naskah Anda sebelum penelaah melakukannya.")}</h1>
      <p className="muted mt-3">{t("Each finding points to the exact text, shows how it was detected and how sure the check is. No quality score and no acceptance prediction.",
        "Setiap temuan menunjuk teks persisnya, menjelaskan cara deteksinya dan seberapa pasti pemeriksaannya. Tanpa skor mutu dan tanpa prediksi penerimaan.")}</p>
      <div className="mt-5 flex flex-wrap gap-3">
        <Link className="btn btn-primary" href="/workspace/">{t("Upload a manuscript", "Unggah naskah")}</Link>
        <Link className="btn" href="/modules/">{t("What is and isn't built", "Yang sudah dan belum dibuat")}</Link>
      </div>
      <ul className="mt-8 grid gap-3 sm:grid-cols-2">
        {modules.map(([name, text]) => (
          <li key={name} className="card p-4"><h2 className="font-semibold">{name}</h2><p className="muted mt-1 text-sm">{text}</p></li>
        ))}
      </ul>
    </Shell>
  );
}
