"use client";
import Shell from "@/components/Shell";
import { useLang } from "@/lib/i18n";

export default function Modules() {
  const { t } = useLang();
  const built = ["Document Engine", "Reference Prism", "Number Trace", "Structure Inspector", "Statistical Prism", "Revision Tracker",
    t("Methodology, ML leakage and conclusion wording checks (heuristic)", "Pemeriksaan metodologi, kebocoran data ML, dan bahasa kesimpulan (heuristik)"),
    t("Evidence-linked findings, highlighting and report export", "Temuan bertaut bukti, sorotan teks, dan ekspor laporan")];
  const missing = [t("Claim-to-source verification", "Verifikasi klaim terhadap sumber"), t("Figure and visual evidence checks", "Pemeriksaan gambar dan bukti visual"), "Argument Trace", "Novelty Radar",
    "Reproducibility Lab " + t("(running your code)", "(menjalankan kode Anda)"), "Reviewer Room", t("AI-assisted mode", "Mode berbantuan AI"), t("User accounts, teams and billing", "Akun pengguna, tim, dan penagihan")];
  return (
    <Shell><div className="prose-page">
      <h1 className="text-2xl font-semibold">{t("Modules", "Modul")}</h1>
      <h2>{t("Implemented", "Sudah dibuat")}</h2>
      <ul>{built.map((m) => <li key={m}>{m}</li>)}</ul>
      <h2>{t("Not implemented (proposed)", "Belum dibuat (usulan)")}</h2>
      <ul data-testid="not-implemented">{missing.map((m) => <li key={m}>{m}</li>)}</ul>
    </div></Shell>
  );
}
