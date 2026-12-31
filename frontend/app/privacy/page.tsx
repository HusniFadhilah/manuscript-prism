"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { api } from "@/lib/api";
import { useLang } from "@/lib/i18n";

export default function Privacy() {
  const { t } = useLang();
  const [encrypted, setEncrypted] = useState<boolean | null>(null);
  const [done, setDone] = useState("");
  useEffect(() => { api<{ encryption_at_rest: boolean }>("/api/meta").then((m) => setEncrypted(m.encryption_at_rest)).catch(() => {}); }, []);
  async function wipe() {
    if (!confirm(t("Delete ALL documents, audits and reviews in this workspace?", "Hapus SEMUA dokumen, audit, dan tinjauan di ruang kerja ini?"))) return;
    try { await api("/api/workspace", { method: "DELETE" }); setDone(t("Workspace deleted.", "Ruang kerja dihapus.")); }
    catch { setDone(t("Deletion failed. Try again.", "Penghapusan gagal. Coba lagi.")); }
  }
  return (
    <Shell><div className="prose-page">
      <h1 className="text-2xl font-semibold">{t("Privacy", "Privasi")}</h1>
      <ul>
        <li>{t("Files are stored on the server running this app, not sent to any AI provider and not used for training.", "Berkas disimpan di server yang menjalankan aplikasi ini, tidak dikirim ke penyedia AI dan tidak dipakai untuk pelatihan.")}</li>
        <li>{t("Online reference checking is off unless you tick it. It sends DOIs and reference entries only.", "Cek referensi daring mati kecuali Anda mencentangnya. Yang dikirim hanya DOI dan entri pustaka.")}</li>
        <li>{t("Your workspace is tied to a random key stored in this browser. There are no accounts: clearing browser data loses access, and anyone with the key has access.",
          "Ruang kerja terikat pada kunci acak di browser ini. Belum ada akun: menghapus data browser menghilangkan akses, dan siapa pun yang punya kunci bisa mengakses.")}</li>
        <li>{t("Manuscript text is not written to application logs.", "Teks naskah tidak ditulis ke log aplikasi.")}</li>
        <li data-testid="encryption">{t("Encryption at rest on this server: ", "Enkripsi penyimpanan di server ini: ")}
          <b>{encrypted === null ? "…" : encrypted ? t("on", "aktif") : t("off (set PRISM_ENCRYPTION_KEY)", "mati (atur PRISM_ENCRYPTION_KEY)")}</b></li>
        <li>{t("Use HTTPS when deploying beyond your own computer.", "Gunakan HTTPS bila dipasang di luar komputer sendiri.")}</li>
      </ul>
      <button className="btn btn-danger mt-3" onClick={wipe}>{t("Delete my whole workspace", "Hapus seluruh ruang kerja saya")}</button>
      {done && <p role="status" className="note mt-2">{done}</p>}
    </div></Shell>
  );
}
