"""Document Engine: safe ingestion of DOCX, PDF, LaTeX, Markdown, text and ZIP sources.

Uploaded content is only ever read as data. Nothing from an upload is executed or
extracted to arbitrary paths. Extraction limits are reported as warnings so that a
failed extraction is never silently read as missing scientific content."""
from __future__ import annotations

import io
import re
import shutil
import statistics
import subprocess
import tempfile
import zipfile
from pathlib import PurePosixPath

from . import config
from .schema import Block, Document, L
from .sections import CAPTION, assign_sections, canonical, is_plain_heading
from .textutil import detect_language


class UploadError(ValueError):
    def __init__(self, message: dict):
        super().__init__(message["en"])
        self.message = message


class _Builder:
    def __init__(self, filename: str, fmt: str):
        self.doc = Document(filename=filename, format=fmt)

    def add(self, type_: str, text: str, **kw) -> Block | None:
        text = re.sub(r"[ \t\r\f\v]+", " ", text).strip()
        if not text:
            return None
        # publishers print the previous item's DOI link right above the next caption
        text = re.sub(r"^https?://doi\.org/\S+\.[tg]\d{3}\s+(?=(?:Table|Fig)\b)", "", text)
        if type_ in ("paragraph", "footnote") and CAPTION.match(text) and len(text) < 600:
            type_ = "caption"
        b = Block(id=f"b{len(self.doc.blocks) + 1}", type=type_, text=text, **kw)
        self.doc.blocks.append(b)
        return b

    def warn(self, en: str, id: str):
        self.doc.warnings.append(L(en, id))

    def done(self) -> Document:
        d = self.doc
        if not any(b.type in ("paragraph", "reference") for b in d.blocks):
            raise UploadError(L("No readable text could be extracted from this file.",
                                "Tidak ada teks yang dapat diekstrak dari berkas ini."))
        assign_sections(d.blocks)
        _label_tables(d.blocks)
        if not d.title:
            t = next((b for b in d.blocks[:6] if b.type in ("title", "heading") and canonical(b.text) is None), None)
            t = t or next((b for b in d.blocks[:3] if len(b.text) < 250), None)
            d.title = t.text if t else d.filename
        d.language = detect_language(d.body_text())
        if not any(b.section == "references" for b in d.blocks):
            self.warn("No reference list was recognised. Reference checks may be incomplete.",
                      "Daftar pustaka tidak dikenali. Pemeriksaan referensi mungkin tidak lengkap.")
        if not any(b.section == "abstract" for b in d.blocks):
            self.warn("No abstract heading was recognised; abstract comparisons are limited.",
                      "Judul bagian abstrak tidak dikenali; perbandingan abstrak terbatas.")
        return d


# ---------------------------------------------------------------- plain text / markdown
def _parse_text(data: bytes, filename: str, fmt: str) -> Document:
    text = _decode(data)
    bld = _Builder(filename, fmt)
    in_refs = False
    for chunk in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        lines = [ln.rstrip() for ln in chunk.split("\n") if ln.strip()]
        if not lines:
            continue
        if all(ln.lstrip().startswith("|") for ln in lines) and len(lines) > 1:
            rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in lines]
            rows = [r for r in rows if not all(re.fullmatch(r":?-{2,}:?", c or "--") for c in r)]
            bld.add("table", "\n".join(" | ".join(r) for r in rows), rows=rows)
            continue
        buf: list[str] = []

        def flush():
            if not buf:
                return
            if in_refs:
                for entry in _split_references(buf):
                    bld.add("paragraph", entry)
            else:
                bld.add("paragraph", " ".join(buf))
            buf.clear()

        for ln in lines:
            m = re.match(r"^(#{1,6})\s+(.*)$", ln)
            if m or is_plain_heading(ln):
                flush()
                head = (m.group(2) if m else ln).strip(" *#")
                if m and len(m.group(1)) == 1 and not bld.doc.blocks:
                    bld.add("title", head)
                    bld.doc.title = head
                else:
                    bld.add("heading", head)
                    in_refs = canonical(head) == "references" or (in_refs and canonical(head) is None)
            elif CAPTION.match(ln):
                flush()
                bld.add("caption", ln)
            else:
                buf.append(ln.strip())
        flush()
    return bld.done()


def _split_references(lines: list[str]) -> list[str]:
    """Join wrapped lines into one string per bibliography entry."""
    numbered = sum(bool(re.match(r"^\s*(\[\d+\]|\d{1,3}\.\s)", ln)) for ln in lines)
    out: list[str] = []
    for ln in lines:
        starts = (re.match(r"^\s*(\[\d+\]|\d{1,3}\.\s)", ln) if numbered >= 1
                  else re.match(r"^[A-ZÀ-Þ][\w'’\-]+,\s", ln))
        if starts or not out:
            out.append(ln.strip())
        else:
            out[-1] += " " + ln.strip()
    return out


def _decode(data: bytes) -> str:
    if b"\x00" in data[:4096]:
        raise UploadError(L("This does not look like a text file.", "Berkas ini bukan berkas teks."))
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


# ---------------------------------------------------------------- DOCX
def _parse_docx(data: bytes, filename: str) -> Document:
    import docx
    from docx.oxml.ns import qn
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    _check_zip(data)
    try:
        d = docx.Document(io.BytesIO(data))
    except Exception as exc:
        raise UploadError(L("The DOCX file could not be opened.", "Berkas DOCX tidak dapat dibuka.")) from exc
    bld = _Builder(filename, "docx")
    for child in d.element.body.iterchildren():
        if child.tag == qn("w:p"):
            p = Paragraph(child, d)
            text = p.text
            style = (p.style.name if p.style is not None else "") or ""
            runs = [r for r in p.runs if r.text.strip()]
            all_bold = bool(runs) and all(r.bold for r in runs)
            if style == "Title":
                if bld.add("title", text):
                    bld.doc.title = text.strip()
            elif style.startswith("Heading") or is_plain_heading(text) or \
                    (all_bold and len(text) < 90 and canonical(text)):
                bld.add("heading", text)
            else:
                bld.add("paragraph", text)
        elif child.tag == qn("w:tbl"):
            rows = []
            for row in Table(child, d).rows:
                cells, seen = [], set()
                for c in row.cells:
                    if id(c._tc) not in seen:
                        seen.add(id(c._tc))
                        cells.append(c.text.strip())
                rows.append(cells)
            bld.add("table", "\n".join(" | ".join(r) for r in rows), rows=rows)
    xml = d.element.xml
    if "<m:oMath" in xml:
        bld.warn("Equations are present; their content is not extracted or checked.",
                 "Dokumen memuat persamaan; isinya tidak diekstrak atau diperiksa.")
    if any("footnotes" in str(r.reltype) for r in d.part.rels.values()) and "footnoteReference" in xml:
        bld.warn("Footnotes are present and were not extracted.", "Catatan kaki ada tetapi tidak diekstrak.")
    if "txbxContent" in xml:
        bld.warn("Text boxes are present; their text was not extracted.",
                 "Ada kotak teks; teksnya tidak diekstrak.")
    bld.warn("DOCX files have no fixed pages, so findings cite section and paragraph instead of page numbers.",
             "DOCX tidak memiliki halaman tetap, sehingga temuan merujuk bagian dan paragraf, bukan nomor halaman.")
    return bld.done()


def _label_tables(blocks: list[Block]):
    """Give each table the label of the adjacent table caption."""
    from .sections import caption_label
    used = set()
    for i, b in enumerate(blocks):
        if b.type != "table" or b.label:
            continue
        for j in (i - 1, i + 1):
            if 0 <= j < len(blocks) and blocks[j].type == "caption" and j not in used:
                lab = caption_label(blocks[j].text)
                if lab.startswith("Table"):
                    b.label = lab
                    used.add(j)
                    break


# ---------------------------------------------------------------- PDF
def _parse_pdf(data: bytes, filename: str) -> Document:
    import pdfplumber

    bld = _Builder(filename, "pdf")
    try:
        pdf = pdfplumber.open(io.BytesIO(data))
        n_pages = len(pdf.pages)
    except Exception as exc:
        raise UploadError(L("The PDF could not be opened (it may be encrypted or damaged).",
                            "PDF tidak dapat dibuka (mungkin terenkripsi atau rusak).")) from exc
    if n_pages > config.MAX_PAGES:
        raise UploadError(L(f"PDF has {n_pages} pages; the limit is {config.MAX_PAGES}.",
                            f"PDF memiliki {n_pages} halaman; batasnya {config.MAX_PAGES}."))
    bld.doc.pages = n_pages
    pages, two_col, ocr_pages, empty_pages = [], 0, [], []
    for pno, page in enumerate(pdf.pages, 1):
        try:
            tables = page.find_tables()
        except Exception:
            tables = []
        tables = [t for t in tables if len(t.rows) > 1 and len(t.rows[0].cells) > 1]
        boxes = [t.bbox for t in tables]

        def outside(obj, boxes=boxes):
            if obj.get("object_type") != "char":
                return True
            x, y = (obj["x0"] + obj["x1"]) / 2, (obj["top"] + obj["bottom"]) / 2
            return not any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in boxes)

        words = page.filter(outside).extract_words(extra_attrs=["size", "fontname"], x_tolerance=1.0)
        tbl = [{"rows": [[(c or "").replace("\n", " ").strip() for c in r] for r in t.extract()],
                "x0": t.bbox[0], "x1": t.bbox[2], "top": t.bbox[1], "bottom": t.bbox[3]} for t in tables]
        lines, is_two = _page_lines(words, float(page.width), tbl)
        two_col += is_two
        if not words and not tables:
            text = _ocr_page(data, pno - 1) if len(ocr_pages) < config.MAX_OCR_PAGES else None
            if text:
                ocr_pages.append(pno)
                lines = [{"text": t, "top": i * 14.0, "bottom": i * 14.0 + 10, "x0": 0, "x1": 0,
                          "size": 10, "bold": False, "col": 0, "ocr": True} for i, t in enumerate(text.split("\n"))]
            else:
                empty_pages.append(pno)
        pages.append((pno, float(page.height), lines))
    pdf.close()

    sizes = [ln["size"] for _, _, ls in pages for ln in ls if "size" in ln]
    body = statistics.median(sizes) if sizes else 10
    repeated = _repeated_margins(pages)
    _demote_large_paragraphs(pages, body)
    cur: list[dict] = []
    cur_page = 1
    in_refs = False

    def flush():
        if not cur:
            return
        lines_text = [c["text"] for c in cur]
        conf = "low" if cur[0].get("ocr") else "high"
        if in_refs:
            for entry in _split_references(lines_text):
                bld.add("paragraph", _dehyphenate([entry]), page=cur_page, confidence=conf)
        else:
            small = max(c["size"] for c in cur) < body - 1.2 and cur[0].get("low")
            bld.add("footnote" if small else "paragraph", _dehyphenate(lines_text), page=cur_page, confidence=conf)
        cur.clear()

    for pno, height, lines in pages:
        prev = None
        for ln in lines:
            if "rows" in ln:
                flush()
                bld.add("table", "\n".join(" | ".join(r) for r in ln["rows"]), rows=ln["rows"], page=pno)
                prev = None
                continue
            key = re.sub(r"\d+", "#", ln["text"].lower())
            margin = ln["top"] < height * 0.08 or ln["bottom"] > height * 0.92
            if margin and (key in repeated or re.fullmatch(r"\W*\d{1,4}\W*", ln["text"])):
                continue
            ln["low"] = ln["top"] > height * 0.8
            t = ln["text"]
            if re.fullmatch(r"(?:a1{8,}\s*)+", t):
                continue
            heading = (len(t) < 100 and not t.endswith((".", ",", ";")) and
                       ((ln["size"] > body + 0.9 and not ln.get("running")) or ((ln["bold"] or is_plain_heading(t)) and canonical(t)) or
                        (ln["bold"] and re.match(r"^\d+(\.\d+)*\.?\s+[A-Z]", t))))
            if heading or is_plain_heading(t):
                flush()
                if (pno == 1 and not bld.doc.title and ln["size"] > body + 2.5 and canonical(t) is None
                        and len(t.split()) >= 3 and not t.isupper()):
                    b = bld.add("title", t, page=pno)
                    bld.doc.title = b.text if b else ""
                    prev = ln
                    continue
                last = bld.doc.blocks[-1] if bld.doc.blocks else None
                if last and last.type == "title" and ln["size"] > body + 2.5 and canonical(t) is None:
                    last.text += " " + t
                    bld.doc.title = last.text
                    prev = ln
                    continue
                bld.add("heading", t, page=pno)
                in_refs = canonical(t) == "references" or (in_refs and canonical(t) is None)
                prev = ln
                continue
            if cur and prev is not None:
                gap = ln["top"] - prev["bottom"]
                new_col = ln["col"] != prev["col"] or ln["top"] < prev["top"] - 2
                indent = ln["x0"] - prev["x0"] > 9 and not in_refs
                big_gap = gap > max(4.5, prev["size"] * 0.75)
                resized = abs(ln["size"] - prev["size"]) > 1.0
                continues = new_col and not re.search(r"[.!?:]$", prev["text"]) and t[:1].islower()
                if (big_gap or indent or resized or CAPTION.match(t) or (new_col and not continues)):
                    flush()
            if not cur:
                cur_page = pno
            cur.append(ln)
            prev = ln
        if cur and re.search(r"[.!?]$", cur[-1]["text"]):
            flush()
    flush()
    if two_col:
        bld.warn(f"{two_col} page(s) use two columns; reading order was reconstructed and should be spot-checked.",
                 f"{two_col} halaman memakai dua kolom; urutan baca direkonstruksi dan perlu diperiksa sekilas.")
    if ocr_pages:
        bld.warn(f"Pages {ocr_pages} were read by OCR; characters and numbers may be wrong.",
                 f"Halaman {ocr_pages} dibaca dengan OCR; huruf dan angka bisa salah.")
    if empty_pages:
        bld.warn(f"Pages {empty_pages} yielded no text and were not audited.",
                 f"Halaman {empty_pages} tidak menghasilkan teks dan tidak diaudit.")
    bld.warn("PDF extraction: only ruled tables are detected; equations, figures and borderless tables are not verified.",
             "Ekstraksi PDF: hanya tabel bergaris yang terdeteksi; persamaan, gambar, dan tabel tanpa garis tidak diverifikasi.")
    return bld.done()


def _page_lines(words: list[dict], width: float, tables: list[dict] = ()):
    rows: list[list[dict]] = []
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        if rows and abs(w["top"] - rows[-1][0]["top"]) <= 3:
            rows[-1].append(w)
        else:
            rows.append([w])
    # Where does a second column start? The x position most rows resume at after a wide gap.
    starts: list[float] = []
    for row in rows:
        row = sorted(row, key=lambda w: w["x0"])
        seg = row[0]["x0"]
        for a, b in zip(row, row[1:]):
            if b["x0"] - a["x1"] > 9:
                # the left part must be real text, not a list number such as "12."
                if a["x1"] - seg > 40 and width * 0.25 < b["x0"] < width * 0.75:
                    starts.append(b["x0"])
                seg = b["x0"]
    col = max(starts, key=lambda x: sum(abs(x - y) <= 3 for y in starts), default=width / 2)
    if sum(abs(col - y) <= 3 for y in starts) < 5:
        col = width / 2
    mid = col - 5

    def split_gutter(row):
        row = sorted(row, key=lambda w: w["x0"])
        for i in range(len(row) - 1):
            a, b = row[i]["x1"], row[i + 1]["x0"]
            if b - a > 9 and abs(b - col) <= 6:
                return [row[:i + 1], row[i + 1:]]
        return [row]

    segs = [s for r in rows for s in split_gutter(r)]

    def side(s):
        if s[-1]["x1"] <= col - 3:
            return 1
        if s[0]["x0"] >= col - 6:
            return 2
        return 0

    sides = [side(s) for s in segs]
    two = sides.count(1) >= 8 and sides.count(2) >= 8 and sides.count(0) < len(segs) * 0.3
    if not two:
        segs = [sorted(r, key=lambda w: w["x0"]) for r in rows]

    def mk(seg, col):
        return {"text": " ".join(w["text"] for w in seg), "top": min(w["top"] for w in seg),
                "bottom": max(w["bottom"] for w in seg), "x0": seg[0]["x0"], "x1": seg[-1]["x1"],
                "size": statistics.median(w["size"] for w in seg), "col": col,
                "bold": all(re.search(r"bold|black|heavy|-bd|cmbx", w["fontname"], re.I) for w in seg)}

    if not two:
        return sorted([mk(s, 0) for s in segs] + [{**t, "col": 0} for t in tables], key=lambda x: x["top"]), False
    items = [(side(s), mk(s, side(s))) for s in segs]
    items += [(side([t]), {**t, "col": side([t])}) for t in tables]
    out, left, right = [], [], []
    for k, item in sorted(items, key=lambda x: x[1]["top"]):
        if k == 0:
            out += left + right
            left, right = [], []
            out.append(item)
        elif k == 1:
            left.append(item)
        else:
            right.append(item)
    return out + left + right, True


def _repeated_margins(pages) -> set[str]:
    seen: dict[str, set] = {}
    for pno, height, lines in pages:
        for ln in lines:
            if "rows" not in ln and ln["top"] < height * 0.08 or ln["bottom"] > height * 0.92:
                seen.setdefault(re.sub(r"\d+", "#", ln["text"].lower()), set()).add(pno)
    need = max(2, (len(pages) + 1) // 2)
    return {k for k, v in seen.items() if len(v) >= need}


def _demote_large_paragraphs(pages, body: float) -> None:
    """Three or more consecutive lines in the same slightly-larger type are running text."""
    for _, _, lines in pages:
        run: list[dict] = []
        for ln in lines + [{}]:
            ok = "size" in ln and body + 0.9 < ln["size"] < body + 3.5
            if ok and run and abs(ln["size"] - run[-1]["size"]) < 0.3 and 0 <= ln["top"] - run[-1]["top"] < ln["size"] * 2:
                run.append(ln)
                continue
            if len(run) >= 3 and sum(len(x["text"]) for x in run) / len(run) > 40:
                for x in run:
                    x["running"] = True
            run = [ln] if ok else []


def _dehyphenate(lines: list[str]) -> str:
    out = ""
    for ln in lines:
        if out.endswith("-") and len(out) > 1 and out[-2].isalpha() and ln[:1].islower():
            out = out[:-1] + ln
        else:
            out = f"{out} {ln}" if out else ln
    return out


def _ocr_page(data: bytes, index: int) -> str | None:
    exe = shutil.which("tesseract")
    if not exe:
        return None
    try:
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(data)
        img = pdf[index].render(scale=2.5).to_pil()
        with tempfile.TemporaryDirectory() as tmp:
            img.save(f"{tmp}/p.png")
            res = subprocess.run([exe, f"{tmp}/p.png", "stdout", "-l", config.OCR_LANG],
                                 capture_output=True, text=True, timeout=90)
        return res.stdout.strip() or None
    except Exception:
        return None


# ---------------------------------------------------------------- LaTeX
def _braced(s: str, i: int) -> tuple[str, int]:
    """Return content of the {...} group starting at s[i] and the index after it."""
    depth = 0
    for j in range(i, len(s)):
        if s[j] == "{" and s[j - 1] != "\\":
            depth += 1
        elif s[j] == "}" and s[j - 1] != "\\":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
    return s[i + 1:], len(s)


def _detex(s: str) -> str:
    s = re.sub(r"\\(?:cite[tp]?\*?|parencite|textcite)(?:\[[^\]]*\])*\{([^}]*)\}",
               lambda m: "[" + "; ".join("@" + k.strip() for k in m.group(1).split(",")) + "]", s)
    s = re.sub(r"\\(?:ref|autoref|cref)\{[^}]*\}", "(ref)", s)
    s = re.sub(r"\\(?:label|vspace|hspace|includegraphics|bibliographystyle|usepackage)\*?(?:\[[^\]]*\])?\{[^}]*\}", "", s)
    s = s.replace("\\%", "%").replace("\\&", "&").replace("~", " ").replace("\\,", " ")
    for a, b in (("\\pm", "±"), ("\\leq", "≤"), ("\\geq", "≥"), ("\\chi", "χ"), ("\\times", "×"), ("^2", "²")):
        s = s.replace(a, b)
    s = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\[a-zA-Z]+\*?|\\\\|[{}$]", " ", s)
    return re.sub(r"\s+", " ", s).replace(" .", ".").replace(" ,", ",").strip()


def _parse_bib(text: str) -> list[dict]:
    out = []
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", text):
        if m.group(1).lower() in ("comment", "string", "preamble"):
            continue
        body, _ = _braced(text, text.index("{", m.start()))
        entry = {"key": m.group(2)}
        for f in re.finditer(r"(\w+)\s*=\s*", body):
            name, i = f.group(1).lower(), f.end()
            if i < len(body) and body[i] == "{":
                val, _ = _braced(body, i)
            elif i < len(body) and body[i] == '"':
                val = body[i + 1: body.find('"', i + 1)]
            else:
                val = re.match(r"[^,\n}]*", body[i:]).group(0)
            entry.setdefault(name, _detex(val))
        out.append(entry)
    return out


def _parse_latex(src: str, filename: str, bibs: list[str]) -> Document:
    bld = _Builder(filename, "latex")
    src = re.sub(r"(?<!\\)%.*", "", src.replace("\r\n", "\n"))
    t = re.search(r"\\title(?:\[[^\]]*\])?\{", src)
    if t:
        title = _detex(_braced(src, t.end() - 1)[0])
        bld.add("title", title)
        bld.doc.title = title
    body = src.split("\\begin{document}", 1)[-1].split("\\end{document}", 1)[0]
    body = re.sub(r"\\title(?:\[[^\]]*\])?\{[^}]*\}|\\maketitle|\\(author|date|affiliation)\{[^}]*\}", "", body)
    token = re.compile(
        r"\\(section|subsection|subsubsection|paragraph)\*?\{|\\begin\{(abstract|table\*?|figure\*?|thebibliography)\}"
        r"|\\(keywords)\{")
    pos = 0

    def prose(chunk: str):
        chunk = re.sub(r"\\begin\{(equation|align|eqnarray|gather)\*?\}.*?\\end\{\1\*?\}", " [equation] ", chunk, flags=re.S)
        for para in re.split(r"\n\s*\n", chunk):
            clean = _detex(re.sub(r"\\(begin|end)\{[^}]*\}|\\bibliography\{[^}]*\}", "", para))
            clean = clean.replace("\\item", " ")
            if len(clean) > 1:
                bld.add("paragraph", clean)

    while True:
        m = token.search(body, pos)
        if not m:
            break
        prose(body[pos:m.start()])
        if m.group(1):
            head, pos = _braced(body, m.end() - 1)
            bld.add("heading", _detex(head))
        elif m.group(3):
            kw, pos = _braced(body, m.end() - 1)
            bld.add("paragraph", "Keywords: " + _detex(kw))
        else:
            env = m.group(2)
            end = body.find("\\end{%s}" % env, m.end())
            end = len(body) if end < 0 else end
            inner, pos = body[m.end():end], end + len(env) + 6
            if env == "abstract":
                bld.add("heading", "Abstract")
                prose(inner)
            elif env == "thebibliography":
                bld.add("heading", "References")
                for item in re.split(r"\\bibitem(?:\[[^\]]*\])?", inner)[1:]:
                    key, after = _braced(item, item.index("{")) if "{" in item else ("", 0)
                    bld.add("paragraph", f"[@{key}] " + _detex(item[after:]))
            else:
                cap = re.search(r"\\caption(?:\[[^\]]*\])?\{", inner)
                kind = "Table" if env.startswith("table") else "Figure"
                num = 1 + sum(b.label.startswith(kind) and b.type == "caption" for b in bld.doc.blocks)
                if cap:
                    bld.add("caption", f"{kind} {num}. " + _detex(_braced(inner, cap.end() - 1)[0]), label=f"{kind} {num}")
                tab = re.search(r"\\begin\{tabular\*?\}", inner)
                if tab:
                    start = inner.index("{", tab.end())
                    _, after = _braced(inner, start)
                    content = inner[after:inner.find("\\end{tabular", after)]
                    content = re.sub(r"\\(hline|toprule|midrule|bottomrule|cline\{[^}]*\})", "", content)
                    rows = [[_detex(c) for c in re.split(r"(?<!\\)&", r)] for r in content.split("\\\\") if r.strip()]
                    if rows:
                        bld.add("table", "\n".join(" | ".join(r) for r in rows), rows=rows, label=f"Table {num}")
    prose(body[pos:])
    for text in bibs:
        bld.doc.bib += _parse_bib(text)
    if bld.doc.bib and not any(b.type == "heading" and canonical(b.text) == "references" for b in bld.doc.blocks):
        bld.add("heading", "References")
        for e in bld.doc.bib:
            parts = [e.get("author", ""), f"({e.get('year', 'n.d.')})", e.get("title", ""),
                     e.get("journal", e.get("booktitle", "")), e.get("volume", ""), e.get("pages", "")]
            line = f"[@{e['key']}] " + ". ".join(p for p in parts if p)
            if e.get("doi"):
                line += f". https://doi.org/{e['doi']}"
            bld.add("paragraph", line)
    bld.warn("LaTeX was read from source without compiling; custom macros, equations and cross-reference numbers are approximate.",
             "LaTeX dibaca dari sumber tanpa kompilasi; makro khusus, persamaan, dan nomor rujukan silang bersifat perkiraan.")
    return bld.done()


# ---------------------------------------------------------------- ZIP and dispatch
def _check_zip(data: bytes) -> zipfile.ZipFile:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise UploadError(L("Damaged archive.", "Arsip rusak.")) from exc
    infos = z.infolist()
    total = sum(i.file_size for i in infos)
    if len(infos) > config.MAX_ZIP_MEMBERS or total > config.MAX_UNZIPPED_BYTES or \
            (total > 5_000_000 and total > 150 * max(1, len(data))):
        raise UploadError(L("Archive is too large when unpacked and was rejected.",
                            "Arsip terlalu besar saat diekstrak sehingga ditolak."))
    for i in infos:
        p = PurePosixPath(i.filename.replace("\\", "/"))
        if p.is_absolute() or ".." in p.parts:
            raise UploadError(L("Archive contains unsafe paths.", "Arsip berisi jalur berkas yang tidak aman."))
    return z


def _parse_zip(data: bytes, filename: str) -> Document:
    z = _check_zip(data)
    names = [n for n in z.namelist() if not n.endswith("/") and "__MACOSX" not in n]
    texs = {n: _decode(z.read(n)) for n in names if n.lower().endswith(".tex")}
    bibs = [_decode(z.read(n)) for n in names if n.lower().endswith(".bib")]
    if texs:
        main = next((n for n, s in texs.items() if "\\documentclass" in s), next(iter(texs)))

        def resolve(src: str, depth: int = 0) -> str:
            def sub(m):
                name = m.group(1).strip()
                name = name if name.endswith(".tex") else name + ".tex"
                hit = next((n for n in texs if n == name or n.endswith("/" + name)), None)
                return resolve(texs[hit], depth + 1) if hit and depth < 5 else ""
            out = re.sub(r"\\(?:input|include)\{([^}]+)\}", sub, src)
            if len(out) > config.MAX_UNZIPPED_BYTES:
                raise UploadError(L("LaTeX includes expand too far.", "Penyertaan LaTeX terlalu besar."))
            return out

        return _parse_latex(resolve(texs[main]), filename, bibs)
    for ext in (".docx", ".pdf", ".md", ".txt"):
        hit = next((n for n in names if n.lower().endswith(ext)), None)
        if hit:
            doc = parse(PurePosixPath(hit).name, z.read(hit))
            doc.filename = filename
            return doc
    raise UploadError(L("The archive holds no supported manuscript file.",
                        "Arsip tidak berisi berkas naskah yang didukung."))


def parse(filename: str, data: bytes) -> Document:
    if len(data) > config.MAX_UPLOAD_BYTES:
        raise UploadError(L(f"File exceeds {config.MAX_UPLOAD_BYTES // 1_000_000} MB.",
                            f"Berkas melebihi {config.MAX_UPLOAD_BYTES // 1_000_000} MB."))
    if not data:
        raise UploadError(L("The file is empty.", "Berkas kosong."))
    ext = PurePosixPath(filename.lower()).suffix
    if ext == ".pdf":
        if not data.startswith(b"%PDF"):
            raise UploadError(L("File content is not a PDF.", "Isi berkas bukan PDF."))
        return _parse_pdf(data, filename)
    if ext in (".docx", ".zip"):
        if not data.startswith(b"PK"):
            raise UploadError(L(f"File content is not a valid {ext[1:].upper()}.",
                                f"Isi berkas bukan {ext[1:].upper()} yang valid."))
        return _parse_docx(data, filename) if ext == ".docx" else _parse_zip(data, filename)
    if ext in (".md", ".markdown", ".txt"):
        return _parse_text(data, filename, "markdown" if ext != ".txt" else "text")
    if ext == ".tex":
        return _parse_latex(_decode(data), filename, [])
    raise UploadError(L("Unsupported type. Use DOCX, PDF, TEX, MD, TXT or ZIP.",
                        "Jenis berkas tidak didukung. Gunakan DOCX, PDF, TEX, MD, TXT, atau ZIP."))
