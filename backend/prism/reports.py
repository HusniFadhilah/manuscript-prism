"""Audit report exports: PDF, DOCX, XLSX, CSV, Markdown, JSON."""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from xml.sax.saxutils import escape

from .engine import NOT_IMPLEMENTED, limitations

SEV = {"critical": "Kritis", "major": "Mayor", "moderate": "Sedang", "minor": "Minor", "info": "Informasi"}
VER = {"deterministic": ("Deterministically verified", "Terverifikasi deterministik"),
       "external": ("Externally verified", "Terverifikasi eksternal"),
       "computed": ("Computationally reproduced", "Direproduksi secara komputasi"),
       "interpretation": ("Evidence-supported interpretation", "Interpretasi berbasis bukti"),
       "candidate": ("Candidate concern", "Indikasi (perlu ditinjau)"),
       "insufficient": ("Insufficient information", "Informasi tidak cukup"),
       "expert": ("Requires expert review", "Perlu tinjauan ahli")}
REVIEW = {"open": ("Open", "Terbuka"), "accepted": ("Accepted", "Diterima"), "dismissed": ("Dismissed", "Diabaikan"),
          "modified": ("Modified", "Diubah"), "verify": ("Needs verification", "Perlu verifikasi")}
H = {
    "title": ("Manuscript audit report", "Laporan audit naskah"), "file": ("File", "Berkas"),
    "version": ("Manuscript version", "Versi naskah"), "date": ("Audit date (UTC)", "Tanggal audit (UTC)"),
    "profile": ("Research profile", "Profil penelitian"), "modules": ("Executed modules", "Modul yang dijalankan"),
    "limits": ("Scientific limitations", "Keterbatasan ilmiah"), "findings": ("Findings", "Temuan"),
    "location": ("Location", "Lokasi"), "excerpt": ("Original text", "Teks asli"), "issue": ("Issue", "Masalah"),
    "evidence": ("Evidence", "Bukti"), "method": ("Detection method", "Metode deteksi"),
    "action": ("Suggested action", "Saran tindakan"), "severity": ("Severity", "Tingkat"),
    "verification": ("Verification", "Status verifikasi"), "review": ("Your review", "Tinjauan Anda"),
    "source": ("Source", "Sumber"), "page": ("p.", "hlm."), "para": ("para.", "par."),
    "none": ("No findings in the executed modules.", "Tidak ada temuan pada modul yang dijalankan."),
    "notimpl": ("Not implemented in this version", "Belum tersedia pada versi ini"),
}


def _i(lang):
    return 1 if lang == "id" else 0


def rows(run: dict, lang: str) -> list[dict]:
    i = _i(lang)
    out = []
    for f in run["findings"]:
        loc = f["location"]
        where = ""
        if loc:
            where = (f"{H['page'][i]} {loc['page']}, " if loc["page"] else "") + f"{loc['section_title'] or loc['section']}, {H['para'][i]} {loc['paragraph']}"
        ev = []
        for e in f["evidence"]:
            note = (e.get("note") or {}).get(lang, "")
            quote = e.get("quote", "")
            ev.append(" — ".join(x for x in (note, f"“{quote}”" if quote else "", e.get("url", "")) if x))
        out.append({
            "id": f["id"], "module": f["module"], "severity": SEV[f["severity"]] if i else f["severity"].title(),
            "verification": VER[f["verification"]][i], "location": where, "excerpt": f["excerpt"],
            "issue": f["issue"][lang], "evidence": " | ".join(ev), "method": f["method"][lang],
            "action": f["action"][lang], "source": f["source"],
            "review": REVIEW[f["review_status"]][i] + (f": {f['review_note']}" if f["review_note"] else ""),
        })
    return out


def _meta(run, doc, lang):
    i = _i(lang)
    mods = ", ".join(f"{c['module']} ({c['status']}{': ' + c['note'][lang] if c['note'] else ''})" for c in run["coverage"])
    return [(H["file"][i], doc["parsed"]["filename"]), (H["version"][i], str(doc["version"])),
            (H["date"][i], run["created"]), (H["profile"][i], run["profile"]), (H["modules"][i], mods)]


def _limits(run, lang):
    out = [x[lang] for x in limitations()] + [w[lang] for w in run["warnings"]]
    out.append(f"{H['notimpl'][_i(lang)]}: {', '.join(NOT_IMPLEMENTED)}")
    return out


def _safe_cell(v):
    """Neutralise spreadsheet formula injection from manuscript text."""
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


COLUMNS = ["id", "module", "severity", "verification", "location", "excerpt", "issue", "evidence", "method", "action", "source", "review"]


def to_json(run, doc, lang):
    return json.dumps({"document": {"filename": doc["parsed"]["filename"], "version": doc["version"]},
                       "audit": run, "limitations": _limits(run, lang)}, ensure_ascii=False, indent=2).encode()


def to_csv(run, doc, lang):
    s = io.StringIO()
    w = csv.DictWriter(s, COLUMNS)
    w.writeheader()
    for r in rows(run, lang):
        w.writerow({k: _safe_cell(v) for k, v in r.items()})
    return ("\ufeff" + s.getvalue()).encode()


def to_md(run, doc, lang):
    i = _i(lang)
    esc = lambda s: str(s).replace("\n", " ").replace("<", "&lt;")  # noqa: E731
    out = [f"# MANUSCRIPT PRISM — {H['title'][i]}", ""]
    out += [f"- **{k}:** {esc(v)}" for k, v in _meta(run, doc, lang)]
    out += ["", f"## {H['limits'][i]}", ""] + [f"- {esc(x)}" for x in _limits(run, lang)]
    out += ["", f"## {H['findings'][i]} ({len(run['findings'])})", ""]
    for r in rows(run, lang):
        out += [f"### {r['id']} · {r['severity']} · {r['verification']}", "", esc(r["issue"]), ""]
        out += [f"- **{H[k][i]}:** {esc(r[k])}" for k in ("location", "excerpt", "evidence", "method", "action", "source", "review") if r[k]]
        out.append("")
    if not run["findings"]:
        out.append(H["none"][i])
    return "\n".join(out).encode()


def to_docx(run, doc, lang):
    import docx
    i = _i(lang)
    clean = lambda s: "".join(c for c in str(s) if c in "\n\t" or ord(c) >= 32)  # noqa: E731
    d = docx.Document()
    d.add_heading(f"MANUSCRIPT PRISM — {H['title'][i]}", 0)
    for k, v in _meta(run, doc, lang):
        p = d.add_paragraph()
        p.add_run(f"{k}: ").bold = True
        p.add_run(clean(v))
    d.add_heading(H["limits"][i], 1)
    for x in _limits(run, lang):
        d.add_paragraph(clean(x), style="List Bullet")
    d.add_heading(f"{H['findings'][i]} ({len(run['findings'])})", 1)
    for r in rows(run, lang):
        d.add_heading(f"{r['id']} · {r['severity']} · {r['verification']}", 2)
        d.add_paragraph(clean(r["issue"]))
        for k in ("location", "excerpt", "evidence", "method", "action", "source", "review"):
            if r[k]:
                p = d.add_paragraph()
                p.add_run(f"{H[k][i]}: ").bold = True
                p.add_run(clean(r[k]))
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def to_xlsx(run, doc, lang):
    from openpyxl import Workbook
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    from openpyxl.styles import Alignment, Font
    i = _i(lang)
    clean = lambda v: _safe_cell(ILLEGAL_CHARACTERS_RE.sub("", v)[:32000]) if isinstance(v, str) else v  # noqa: E731
    wb = Workbook()
    ws = wb.active
    ws.title = H["findings"][i]
    ws.append([H.get(c, (c, c))[i] if c not in ("id", "module") else c.upper() if c == "id" else c.title() for c in COLUMNS])
    for r in rows(run, lang):
        ws.append([clean(r[c]) for c in COLUMNS])
    for col, width in zip("ABCDEFGHIJKL", [9, 12, 11, 24, 26, 50, 60, 50, 36, 45, 30, 16]):
        ws.column_dimensions[col].width = width
    for row in ws.iter_rows():
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    for c in ws[1]:
        c.font = Font(bold=True)
    ws.freeze_panes = "B2"
    info = wb.create_sheet("Info")
    for k, v in _meta(run, doc, lang):
        info.append([k, clean(v)])
    for x in _limits(run, lang):
        info.append([H["limits"][i], clean(x)])
    info.column_dimensions["A"].width, info.column_dimensions["B"].width = 30, 100
    if run["references"]:
        rs = wb.create_sheet("References")
        rs.append(["#", "status", "match", "DOI", "raw"])
        for e in run["references"]:
            rs.append([clean(x) for x in (e["number"], e["status"], e["match_method"] or "", e["doi"] or "", e["raw"])])
    if run["statistics"]:
        ss = wb.create_sheet("Statistics")
        ss.append(["test", "statistic", "df", "reported p", "computed p", "consistent", "quote"])
        for c in run["statistics"]:
            ss.append([clean(x) for x in (c["test"], c["statistic"], ", ".join(f"{x:g}" for x in c["df"]), c["reported_p"], c["computed_p"], c["consistent"], c["quote"])])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def to_pdf(run, doc, lang):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

    font, bold = "Helvetica", "Helvetica-Bold"
    base = Path("/usr/share/fonts/truetype/dejavu")
    if (base / "DejaVuSans.ttf").exists():  # needed for χ², ≤, ±
        pdfmetrics.registerFont(TTFont("DejaVu", str(base / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(base / "DejaVuSans-Bold.ttf")))
        pdfmetrics.registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold", italic="DejaVu", boldItalic="DejaVu-Bold")
        font, bold = "DejaVu", "DejaVu-Bold"
    navy = colors.HexColor("#0B1324")
    normal = ParagraphStyle("n", fontName=font, fontSize=8.5, leading=12, spaceAfter=3, splitLongWords=True)
    h1 = ParagraphStyle("h1", parent=normal, fontName=bold, fontSize=17, leading=21, textColor=navy, spaceAfter=8)
    h2 = ParagraphStyle("h2", parent=normal, fontName=bold, fontSize=11.5, leading=15, textColor=navy, spaceBefore=8, spaceAfter=5)
    color = {"critical": "#DC2626", "major": "#D97706", "moderate": "#7C3AED", "minor": "#2563EB", "info": "#64748B"}
    i = _i(lang)
    P = lambda t, s=normal: Paragraph(t, s)  # noqa: E731
    story = [P(f"MANUSCRIPT PRISM — {H['title'][i]}", h1)]
    story += [P(f"<b>{escape(k)}:</b> {escape(str(v))}") for k, v in _meta(run, doc, lang)]
    story += [P(H["limits"][i], h2)] + [P("• " + escape(x)) for x in _limits(run, lang)]
    story += [P(f"{H['findings'][i]} ({len(run['findings'])})", h2)]
    for f, r in zip(run["findings"], rows(run, lang)):
        story += [HRFlowable(width="100%", color=colors.HexColor("#CBD5E1"), thickness=0.5), Spacer(1, 3),
                  P(f"<font color='{color[f['severity']]}'><b>{r['id']} · {escape(r['severity'])}</b></font> · {escape(r['verification'])}", h2),
                  P(f"<b>{escape(r['issue'])}</b>")]
        story += [P(f"<b>{H[k][i]}:</b> {escape(r[k][:1500])}") for k in ("location", "excerpt", "evidence", "method", "action", "source", "review") if r[k]]
    if not run["findings"]:
        story.append(P(H["none"][i]))
    buf = io.BytesIO()

    def footer(canvas, d):
        canvas.setFont(font, 7)
        canvas.drawString(18 * mm, 10 * mm, "MANUSCRIPT PRISM · Every Claim. Every Citation. Every Detail.")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, str(d.page))

    SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
                      title="Manuscript Prism audit").build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


EXPORTERS = {
    "pdf": (to_pdf, "application/pdf"),
    "docx": (to_docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    "xlsx": (to_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    "csv": (to_csv, "text/csv; charset=utf-8"),
    "md": (to_md, "text/markdown; charset=utf-8"),
    "json": (to_json, "application/json"),
}


def matrix_export(rows_: list[dict], fmt: str, lang: str) -> tuple[bytes, str]:
    """Reviewer response matrix as CSV, Markdown or DOCX."""
    i = _i(lang)
    status = {"addressed": ("Addressed", "Ditanggapi"), "partial": ("Partially addressed", "Ditanggapi sebagian"),
              "not_identified": ("Not identified in revision", "Tidak ditemukan di revisi"),
              "verify": ("Requires additional verification", "Perlu verifikasi tambahan"),
              "justified": ("Addressed through documented justification", "Ditanggapi dengan justifikasi")}
    head = [("Reviewer", "Penelaah"), ("No.", "No."), ("Comment", "Komentar"), ("Author response", "Respons penulis"),
            ("Status", "Status"), ("Reason", "Alasan"), ("Evidence in revision", "Bukti di revisi")]
    head = [h[i] for h in head]
    table = [[r["reviewer"], r["number"], r["comment"], r["response"], status[r["status"]][i], r["reason"][lang],
              " | ".join(e["text"] for e in r["evidence"])] for r in rows_]
    note = ("Status reflects evidence found in the revision, not reviewer satisfaction.",
            "Status mencerminkan bukti di naskah revisi, bukan kepuasan penelaah.")[i]
    if fmt == "csv":
        s = io.StringIO()
        w = csv.writer(s)
        w.writerow(head)
        w.writerows([[_safe_cell(c) for c in row] for row in table])
        return ("\ufeff" + s.getvalue()).encode(), EXPORTERS["csv"][1]
    if fmt == "md":
        cell = lambda c: str(c).replace("|", "\\|").replace("\n", " ").replace("<", "&lt;")  # noqa: E731
        lines = [f"> {note}", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
        lines += ["| " + " | ".join(cell(c) for c in row) + " |" for row in table]
        return "\n".join(lines).encode(), EXPORTERS["md"][1]
    if fmt == "docx":
        import docx
        d = docx.Document()
        d.add_paragraph(note)
        for row in table:
            d.add_heading(f"{head[0]} {row[0]} · {row[1]} — {row[4]}", 2)
            for h, c in zip(head[2:], row[2:]):
                p = d.add_paragraph()
                p.add_run(f"{h}: ").bold = True
                p.add_run("".join(x for x in str(c) if ord(x) >= 32))
        buf = io.BytesIO()
        d.save(buf)
        return buf.getvalue(), EXPORTERS["docx"][1]
    raise ValueError(fmt)
