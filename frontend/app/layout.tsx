import "@fontsource-variable/inter";
import "@fontsource-variable/source-serif-4";
import "@fontsource-variable/jetbrains-mono";
import "./globals.css";
import { LangProvider } from "@/lib/i18n";

export const metadata = { title: "Manuscript Prism", description: "Every Claim. Every Citation. Every Detail." };
export const viewport = { width: "device-width", initialScale: 1 };

const theme = `try{var t=localStorage.getItem('prism.theme');if(t==='dark'||(!t&&matchMedia('(prefers-color-scheme: dark)').matches))document.documentElement.classList.add('dark')}catch(e){}`;

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: theme }} /></head>
      <body><LangProvider>{children}</LangProvider></body>
    </html>
  );
}
