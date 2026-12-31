"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useLang } from "@/lib/i18n";

function Logo() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M12 3 2.5 20h19L12 3Z" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
      <path d="M1 13l7.5 1M15.5 12.5 23 10" stroke="#2563eb" strokeWidth="1.8" />
      <path d="M16 14.5 23 14" stroke="#7c3aed" strokeWidth="1.8" />
    </svg>
  );
}

export default function Shell({ children, wide = false }: { children: React.ReactNode; wide?: boolean }) {
  const { lang, setLang, t } = useLang();
  const [dark, setDark] = useState(false);
  useEffect(() => { setDark(document.documentElement.classList.contains("dark")); }, []);
  const toggle = () => {
    const d = !dark;
    setDark(d);
    document.documentElement.classList.toggle("dark", d);
    try { localStorage.setItem("prism.theme", d ? "dark" : "light"); } catch {}
  };
  const links: [string, string][] = [
    ["/workspace/", t("Workspace", "Ruang kerja")], ["/revision/", t("Revisions", "Revisi")], ["/methodology/", t("Methodology", "Metodologi")],
    ["/modules/", t("Modules", "Modul")], ["/privacy/", t("Privacy", "Privasi")], ["/pricing/", t("Plans", "Paket")], ["/help/", t("Help", "Bantuan")],
  ];
  return (
    <div className="min-h-screen flex flex-col">
      <header className="border-b border-(--line) bg-(--panel)">
        <div className="mx-auto flex max-w-screen-2xl items-center gap-3 px-4 py-2">
          <Link href="/" className="flex items-center gap-2 text-sm font-bold tracking-wide"><Logo /><span>MANUSCRIPT PRISM</span></Link>
          <div className="ml-auto flex items-center gap-2">
            <button className="btn" onClick={() => setLang(lang === "en" ? "id" : "en")} aria-label={t("Switch to Indonesian", "Ganti ke bahasa Inggris")}>{lang.toUpperCase()}</button>
            <button className="btn" onClick={toggle} aria-label={t("Toggle dark mode", "Ganti mode gelap")}>{dark ? "☀" : "☾"}</button>
          </div>
        </div>
        <nav className="mx-auto flex max-w-screen-2xl gap-4 overflow-x-auto px-4 pb-2 text-sm muted" aria-label="Main">
          {links.map(([href, text]) => <Link key={href} href={href} className="whitespace-nowrap hover:text-(--ink)">{text}</Link>)}
        </nav>
      </header>
      <main className={`mx-auto w-full flex-1 px-4 py-6 ${wide ? "max-w-screen-2xl" : "max-w-3xl"}`}>{children}</main>
    </div>
  );
}
