"use client";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { Bi, Lang } from "./types";

const Ctx = createContext<{ lang: Lang; setLang: (l: Lang) => void }>({ lang: "en", setLang: () => {} });

export function LangProvider({ children }: { children: React.ReactNode }) {
  const [lang, set] = useState<Lang>("en");
  useEffect(() => {
    let saved: string | null = null;
    try { saved = localStorage.getItem("prism.lang"); } catch {}
    const l = (saved ?? (navigator.language.startsWith("id") ? "id" : "en")) as Lang;
    set(l === "id" ? "id" : "en");
  }, []);
  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  const setLang = (l: Lang) => { set(l); try { localStorage.setItem("prism.lang", l); } catch {} };
  return <Ctx.Provider value={{ lang, setLang }}>{children}</Ctx.Provider>;
}

export function useLang() {
  const { lang, setLang } = useContext(Ctx);
  const t = useCallback((en: string, id: string) => (lang === "id" ? id : en), [lang]);
  const b = useCallback((x: Bi | null | undefined) => x?.[lang] ?? "", [lang]);
  return { lang, setLang, t, b };
}

export function errorText(e: unknown, lang: Lang): string {
  const detail = (e as { detail?: unknown })?.detail;
  if (detail && typeof detail === "object" && lang in (detail as object)) return (detail as Bi)[lang];
  if (typeof detail === "string") return detail;
  return lang === "id" ? "Terjadi kesalahan. Periksa koneksi lalu coba lagi." : "Something went wrong. Check your connection and try again.";
}
