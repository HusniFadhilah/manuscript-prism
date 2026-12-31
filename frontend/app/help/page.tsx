"use client";
import Shell from "@/components/Shell";
import { useLang } from "@/lib/i18n";

export default function Help() {
  const { t } = useLang();
  const qa: [string, string][] = [
    [t("How do I start?", "Bagaimana memulai?"), t("Open Workspace, choose a file and your research type, then Upload and audit.", "Buka Ruang kerja, pilih berkas dan jenis penelitian, lalu Unggah dan audit.")],
    [t("Which format works best?", "Format apa yang paling baik?"), t("DOCX or a LaTeX ZIP with its .bib file. PDF works but layout can confuse extraction.", "DOCX atau ZIP LaTeX beserta berkas .bib. PDF bisa, tetapi tata letak dapat mengganggu ekstraksi.")],
    [t("A finding is wrong. What now?", "Ada temuan yang salah?"), t("Dismiss it and add a note. Your review is kept in the exported report.", "Tandai Diabaikan dan beri catatan. Tinjauan Anda ikut di laporan ekspor.")],
    [t("Does no finding mean it is correct?", "Tidak ada temuan berarti benar?"), t("No. Check the Coverage tab to see what was and was not examined.", "Tidak. Lihat tab Cakupan untuk mengetahui apa yang diperiksa dan tidak.")],
  ];
  return (
    <Shell><div className="prose-page">
      <h1 className="text-2xl font-semibold">{t("Help", "Bantuan")}</h1>
      {qa.map(([q, a]) => <section key={q}><h2>{q}</h2><p>{a}</p></section>)}
    </div></Shell>
  );
}
