import io
import zipfile

import docx
import pytest

from conftest import make_pdf
from prism.parsing import UploadError, parse
from sample import SAMPLE_EN


def test_markdown_sections_tables_references():
    d = parse("s.md", SAMPLE_EN.encode())
    assert d.title.startswith("Predicting Student Dropout")
    assert {"abstract", "introduction", "methods", "results", "conclusion", "references"} <= {b.section for b in d.blocks}
    table = next(b for b in d.blocks if b.type == "table")
    assert table.label == "Table 1" and table.rows[2] == ["Proposed", "92.5", "0.88"]
    assert sum(b.type == "reference" for b in d.blocks) == 5


def test_docx():
    f = docx.Document()
    f.add_heading("A Study", 0)
    f.add_heading("Abstract", 1)
    f.add_paragraph("We studied things.")
    f.add_heading("Methods", 1)
    f.add_paragraph("Table 1. Counts.")
    t = f.add_table(rows=2, cols=2)
    for r, vals in enumerate([["Group", "n"], ["A", "5"]]):
        for c, v in enumerate(vals):
            t.cell(r, c).text = v
    f.add_heading("References", 1)
    f.add_paragraph("Smith, J. (2020). A thing. Journal, 1(1), 1-2.")
    b = io.BytesIO()
    f.save(b)
    d = parse("a.docx", b.getvalue())
    assert d.title == "A Study"
    assert next(x for x in d.blocks if x.type == "table").label == "Table 1"
    assert any(x.type == "reference" for x in d.blocks)


def test_pdf_two_column_order_headers_table_pages():
    d = parse("p.pdf", make_pdf())
    text = d.body_text()
    assert "Journal of Fictional Results" not in text
    order = [b.section for b in d.blocks]
    assert order.index("abstract") < order.index("introduction") < order.index("methods") < order.index("results") < order.index("references")
    assert any("two columns" in w["en"] for w in d.warnings)
    table = next(b for b in d.blocks if b.type == "table")
    assert table.rows[2] == ["Proposed", "92.5"] and table.label == "Table 1"
    assert d.pages >= 2 and all(b.page for b in d.blocks)
    assert "We included a total of 200 students." in text


def test_pdf_without_text_is_rejected_not_silently_empty():
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b)
    c.rect(100, 100, 50, 50)
    c.showPage()
    c.save()
    with pytest.raises(UploadError):
        parse("blank.pdf", b.getvalue())


def _zip(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in files.items():
            z.writestr(name, content)
    return b.getvalue()


def test_latex_zip_with_bib_and_inputs():
    d = parse("src.zip", _zip({
        "main.tex": r"""\documentclass{article}\title{Tex Study}\begin{document}\maketitle
\begin{abstract}We test 45/90 (50\%) cases.\end{abstract}
\section{Methods} \input{m} % a comment \cite{ghost}
\end{document}""",
        "m.tex": r"We follow \cite{lecun}.",
        "refs.bib": "@article{lecun, author={LeCun, Yann and Hinton, Geoffrey}, title={Deep learning}, year={2015}, doi={10.1038/nature14539}}",
    }))
    assert d.title == "Tex Study" and "[@lecun]" in d.body_text() and "ghost" not in d.body_text()
    assert d.bib[0]["doi"] == "10.1038/nature14539"


@pytest.mark.parametrize("name,data", [
    ("x.exe", b"MZ"), ("x.pdf", b"not a pdf"), ("x.docx", b"plain"), ("x.txt", b"\x00\x01binary"),
    ("x.zip", _zip({"../evil.tex": "x"})), ("bomb.zip", _zip({"a.tex": "0" * 30_000_000})), ("e.md", b""),
])
def test_unsafe_or_invalid_uploads_rejected(name, data):
    with pytest.raises(UploadError):
        parse(name, data)


def test_scanned_pdf_is_read_by_ocr():
    import io
    import shutil

    import pytest
    from PIL import Image, ImageDraw, ImageFont
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader

    from prism.parsing import parse

    if not shutil.which("tesseract"):
        pytest.skip("tesseract not installed")
    im = Image.new("RGB", (1654, 2339), "white")
    ImageDraw.Draw(im).text((120, 150), "Methods We enrolled 130 participants in this study.",
                            font=ImageFont.load_default(size=40), fill="black")
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(595, 842))
    c.drawImage(ImageReader(im), 0, 0, 595, 842)
    c.showPage()
    c.save()
    doc = parse("scan.pdf", buf.getvalue())
    assert "130 participants" in " ".join(b.text for b in doc.blocks)
    assert any("OCR" in w["en"] for w in doc.warnings)
