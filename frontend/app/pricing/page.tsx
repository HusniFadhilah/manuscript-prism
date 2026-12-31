"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { api } from "@/lib/api";
import { useLang } from "@/lib/i18n";

type Plan = { price: string | null; audits_per_month: number | null; exports: string[] | "all" };

export default function Pricing() {
  const { t } = useLang();
  const [plans, setPlans] = useState<Record<string, Plan>>({});
  useEffect(() => { api<{ plans: Record<string, Plan> }>("/api/meta").then((m) => setPlans(m.plans)).catch(() => {}); }, []);
  return (
    <Shell>
      <h1 className="text-2xl font-semibold">{t("Plans", "Paket")}</h1>
      <p className="note mt-3">{t("Billing is not active and no prices are set. These limits are configuration for a future service and are not enforced by default.",
        "Penagihan tidak aktif dan harga belum ditetapkan. Batas ini konfigurasi untuk layanan mendatang dan secara bawaan tidak diberlakukan.")}</p>
      <ul className="mt-4 grid gap-3 sm:grid-cols-2">
        {Object.entries(plans).map(([name, p]) => (
          <li key={name} className="card p-4">
            <h2 className="font-semibold capitalize">{name}</h2>
            <p className="muted text-sm">{p.price ?? t("Price not set", "Harga belum ditetapkan")}</p>
            <p className="mt-2 text-sm">{p.audits_per_month ?? t("Unlimited", "Tanpa batas")} {t("audits per month", "audit per bulan")}</p>
            <p className="text-sm">{t("Exports", "Ekspor")}: {p.exports === "all" ? t("all formats", "semua format") : p.exports.join(", ").toUpperCase()}</p>
          </li>
        ))}
      </ul>
    </Shell>
  );
}
