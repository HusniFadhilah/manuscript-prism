"use client";
import Shell from "@/components/Shell";
import { useLang } from "@/lib/i18n";

export default function Methodology() {
  const { t } = useLang();
  return (
    <Shell><div className="prose-page">
      <h1 className="text-2xl font-semibold">{t("Methodology", "Metodologi")}</h1>
      <p>{t("Checks are rule-based and reproducible. No AI model reads your manuscript.", "Pemeriksaan berbasis aturan dan dapat diulang. Tidak ada model AI yang membaca naskah Anda.")}</p>
      <h2>{t("Verification states", "Status verifikasi")}</h2>
      <ul>
        <li>{t("Deterministically verified: follows from the text itself (e.g. a cited number with no entry).", "Terverifikasi deterministik: mengikuti dari teks itu sendiri (mis. nomor sitasi tanpa entri).")}</li>
        <li>{t("Externally verified: confirmed by a public registry record.", "Terverifikasi eksternal: dikonfirmasi catatan registri publik.")}</li>
        <li>{t("Computationally reproduced: recalculated from reported values, allowing for rounding.", "Direproduksi secara komputasi: dihitung ulang dari nilai yang dilaporkan, dengan toleransi pembulatan.")}</li>
        <li>{t("Candidate concern / interpretation: a heuristic that needs your judgment. It is never marked critical.", "Indikasi / interpretasi: heuristik yang perlu penilaian Anda. Tidak pernah ditandai kritis.")}</li>
        <li>{t("Insufficient information / expert review: the tool cannot decide.", "Informasi tidak cukup / tinjauan ahli: alat tidak dapat memutuskan.")}</li>
      </ul>
      <h2>{t("Severity", "Tingkat keparahan")}</h2>
      <p>{t("Critical is reserved for directly verified problems that could change a conclusion. The others are Major, Moderate, Minor and Informational.", "Kritis hanya untuk masalah terverifikasi langsung yang dapat mengubah kesimpulan. Lainnya: Mayor, Sedang, Minor, Informasi.")}</p>
      <h2>{t("References", "Referensi")}</h2>
      <p>{t("Exact DOI lookup comes first, then bibliographic search with title similarity. A missing match is reported as unresolved, never as fabricated. A retraction notice is context: citing a retracted work can be legitimate if you say so.",
        "Pencarian DOI persis didahulukan, lalu pencarian bibliografis dengan kemiripan judul. Tidak cocok dilaporkan sebagai belum terpecahkan, bukan palsu. Retraksi adalah konteks: mengutip karya yang diretraksi bisa sah jika dinyatakan.")}</p>
      <h2>{t("Statistics", "Statistik")}</h2>
      <p>{t("Two-sided p-values are recomputed from the statistic and degrees of freedom, using the range allowed by rounding. One-tailed tests, corrections and typos in any reported value can explain a mismatch.",
        "Nilai p dua arah dihitung ulang dari statistik dan derajat bebas, memakai rentang pembulatan. Uji satu arah, koreksi, atau salah ketik pada nilai mana pun bisa menjelaskan ketidakcocokan.")}</p>
      <h2>{t("Limitations", "Keterbatasan")}</h2>
      <ul>
        <li>{t("PDF extraction can misread columns, tables and equations. DOCX or LaTeX give better results.", "Ekstraksi PDF dapat salah membaca kolom, tabel, dan persamaan. DOCX atau LaTeX lebih akurat.")}</li>
        <li>{t("Wording-based checks work for English and Indonesian only, and miss unusual phrasing.", "Pemeriksaan berbasis frasa hanya untuk bahasa Inggris dan Indonesia, dan bisa melewatkan frasa yang tak lazim.")}</li>
        <li>{t("No plagiarism check, AI-writing detection, quality score or acceptance prediction.", "Tanpa cek plagiarisme, deteksi tulisan AI, skor mutu, atau prediksi penerimaan.")}</li>
      </ul>
    </div></Shell>
  );
}
