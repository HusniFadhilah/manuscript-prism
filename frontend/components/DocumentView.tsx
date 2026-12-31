"use client";
import { useMemo } from "react";
import { nextId, segments, RANK } from "@/lib/highlight";
import { SEVERITY_COLOR } from "@/lib/labels";
import { useLang } from "@/lib/i18n";
import type { Block, Finding } from "@/lib/types";

type Props = { blocks: Block[]; findings: Finding[]; selected: string | null; onSelect: (id: string) => void };

export default function DocumentView({ blocks, findings, selected, onSelect }: Props) {
  const { t } = useLang();
  const byBlock = useMemo(() => {
    const m = new Map<string, Finding[]>();
    for (const f of findings) if (f.location) m.set(f.location.block_id, [...(m.get(f.location.block_id) ?? []), f]);
    return m;
  }, [findings]);

  const marked = (b: Block) =>
    segments(b.text, byBlock.get(b.id) ?? []).map((s, i) =>
      s.severity ? (
        <mark key={i} role="button" tabIndex={0} className={`hl ${selected && s.ids.includes(selected) ? "on" : ""}`}
          style={{ "--c": SEVERITY_COLOR[s.severity] } as React.CSSProperties} aria-label={`${s.ids.join(", ")}: ${s.text}`}
          onClick={() => onSelect(nextId(s.ids, selected))} onKeyDown={(e) => e.key === "Enter" && onSelect(nextId(s.ids, selected))}>{s.text}</mark>
      ) : <span key={i}>{s.text}</span>,
    );

  let page: number | null = null;
  return (
    <article className="serif space-y-3 leading-7">
      {blocks.map((b) => {
        const newPage = b.page !== null && b.page !== page;
        if (newPage) page = b.page;
        const here = byBlock.get(b.id) ?? [];
        const worst = [...here].sort((x, y) => RANK[x.severity] - RANK[y.severity])[0];
        let body: React.ReactNode;
        if (b.type === "table" && b.rows) {
          body = (
            <div className="overflow-x-auto" style={worst ? { borderLeft: `3px solid ${SEVERITY_COLOR[worst.severity]}`, paddingLeft: 8 } : undefined}>
              <table className="text-sm"><tbody>
                {b.rows.map((row, i) => <tr key={i}>{row.map((c, j) => <td key={j} className="border border-(--line) px-2 py-1">{c}</td>)}</tr>)}
              </tbody></table>
              {here.map((f) => <button key={f.id} className={`chip mr-1 mt-1 ${selected === f.id ? "bg-(--soft)" : ""}`} style={{ color: SEVERITY_COLOR[f.severity] }} onClick={() => onSelect(f.id)}>{f.id}</button>)}
            </div>
          );
        } else if (b.type === "heading") body = <h3 className="pt-3 text-lg font-semibold">{marked(b)}</h3>;
        else if (b.type === "title") body = <h2 className="text-2xl font-semibold leading-snug">{marked(b)}</h2>;
        else if (b.type === "reference") body = <p className="pl-6 -indent-6 text-sm break-words">{marked(b)}</p>;
        else if (b.type === "caption") body = <p className="text-sm font-semibold">{marked(b)}</p>;
        else body = <p className="break-words">{marked(b)}</p>;
        return (
          <div key={b.id} data-block={b.id}>
            {newPage && <p className="muted mb-1 border-t border-(--line) pt-1 font-sans text-xs">{t("Page", "Halaman")} {b.page}</p>}
            {body}
          </div>
        );
      })}
    </article>
  );
}
