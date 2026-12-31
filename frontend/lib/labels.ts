import type { Lang } from "./types";

type Table = Record<string, [string, string]>;
export const SEVERITY: Table = { critical: ["Critical", "Kritis"], major: ["Major", "Mayor"], moderate: ["Moderate", "Sedang"], minor: ["Minor", "Minor"], info: ["Informational", "Informasi"] };
export const SEVERITY_COLOR: Record<string, string> = { critical: "var(--coral)", major: "var(--amber)", moderate: "var(--violet)", minor: "var(--blue)", info: "var(--gray)" };
export const VERIFICATION: Table = {
  deterministic: ["Deterministically verified", "Terverifikasi deterministik"], external: ["Externally verified", "Terverifikasi eksternal"],
  computed: ["Computationally reproduced", "Direproduksi secara komputasi"], interpretation: ["Evidence-supported interpretation", "Interpretasi berbasis bukti"],
  candidate: ["Candidate concern", "Indikasi (perlu ditinjau)"], insufficient: ["Insufficient information", "Informasi tidak cukup"], expert: ["Requires expert review", "Perlu tinjauan ahli"],
};
export const MODULE: Table = {
  structure: ["Structure Inspector", "Pemeriksa Struktur"], numbers: ["Number Trace", "Jejak Angka"], statistics: ["Statistical Prism", "Prisma Statistik"],
  method: ["Methodology checks", "Pemeriksaan Metodologi"], ml: ["ML validation checks", "Pemeriksaan Validasi ML"], conclusion: ["Conclusion wording", "Bahasa Kesimpulan"],
  references: ["Reference Prism", "Prisma Referensi"], submission: ["Journal requirements", "Syarat Jurnal"],
};
export const PROFILE: Table = {
  quantitative: ["Quantitative", "Kuantitatif"], qualitative: ["Qualitative", "Kualitatif"], mixed: ["Mixed methods", "Metode campuran"],
  machine_learning: ["Machine learning", "Pembelajaran mesin"], experimental: ["Experimental", "Eksperimental"], systematic_review: ["Systematic review", "Tinjauan sistematis"],
  meta_analysis: ["Meta-analysis", "Meta-analisis"], engineering: ["Engineering", "Rekayasa"], computational: ["Computational", "Komputasional"], other: ["Other / not sure", "Lainnya / belum yakin"],
};
export const AUDIT: Table = {
  full: ["Full audit", "Audit lengkap"], quick: ["Quick (structure and numbers)", "Cepat (struktur dan angka)"], reference: ["References", "Referensi"],
  statistical: ["Statistics and numbers", "Statistik dan angka"], methodology: ["Methodology", "Metodologi"], reproducibility: ["Reproducibility reporting", "Pelaporan reproduktibilitas"],
};
export const REVIEW: Table = { open: ["Open", "Terbuka"], accepted: ["Accepted", "Diterima"], dismissed: ["Dismissed", "Diabaikan"], modified: ["Modified", "Diubah"], verify: ["Needs verification", "Perlu verifikasi"] };
export const CHECK: Table = { present: ["Found", "Ditemukan"], partial: ["Partly found", "Sebagian"], not_identified: ["Not identified", "Tidak teridentifikasi"], not_applicable: ["Not applicable", "Tidak berlaku"] };
export const REFSTATUS: Table = {
  verified: ["Record matched", "Catatan cocok"], not_checked: ["Not checked", "Belum diperiksa"], unresolved: ["Unresolved", "Belum terpecahkan"],
  ambiguous: ["Ambiguous match", "Kecocokan ambigu"], lookup_failed: ["Lookup failed", "Pencarian gagal"], mismatch: ["Check details", "Periksa detail"],
  doi_not_registered: ["DOI not registered", "DOI tidak terdaftar"], retracted: ["Retraction notice", "Ada retraksi"],
};
export const label = (table: Table, key: string, lang: Lang) => table[key]?.[lang === "id" ? 1 : 0] ?? key.replaceAll("_", " ");
