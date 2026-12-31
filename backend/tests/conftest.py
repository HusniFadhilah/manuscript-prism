import io
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[1]))

from prism.scholarly import Scholarly  # noqa: E402

# Recorded shapes of real Crossref responses (trimmed), so tests run offline.
WORKS = {
    "10.1021/am300292v": {"DOI": "10.1021/am300292v", "title": ["Flexible and Microporous Chitosan Hydrogel/Nano ZnO Composite Bandages for Wound Dressing: In Vitro and In Vivo Evaluation"],
                          "author": [{"family": "Sudheesh Kumar"}], "issued": {"date-parts": [[2012, 4, 11]]}, "container-title": ["ACS Applied Materials &amp; Interfaces"],
                          "volume": "4", "issue": "5", "page": "2618-2629",
                          "updated-by": [{"DOI": "10.1021/acsami.9b11759", "type": "retraction", "label": "Retraction", "source": "retraction-watch", "updated": {"date-parts": [[2019, 7, 26]]}}]},
    "10.1038/nature14539": {"DOI": "10.1038/nature14539", "title": ["Deep learning"], "author": [{"family": "LeCun"}],
                            "issued": {"date-parts": [[2015, 5, 27]]}, "container-title": ["Nature"], "volume": "521", "issue": "7553", "page": "436-444"},
}


def handler(request: httpx.Request):
    url = str(request.url)
    if url.startswith("https://api.crossref.org/works/"):
        doi = url.split("/works/")[1].lower()
        return httpx.Response(200, json={"message": WORKS[doi]}) if doi in WORKS else httpx.Response(404, text="Resource not found.")
    if url.startswith("https://api.crossref.org/works?"):
        q = request.url.params["query.bibliographic"].lower()
        return httpx.Response(200, json={"message": {"items": [w for w in WORKS.values() if w["title"][0].lower() in q]}})
    if "doi.org/api/handles" in url:
        return httpx.Response(404, json={"responseCode": 100})
    return httpx.Response(404)


@pytest.fixture
def client_factory():
    return lambda h=handler: Scholarly(transport=httpx.MockTransport(h), min_interval=0)


def make_pdf(two_column: bool = True) -> bytes:
    """A small two-column PDF with headings, a ruled table, running header and page numbers."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph, Table, TableStyle

    buf = io.BytesIO()
    w, h = A4

    def deco(c, d):
        c.setFont("Helvetica", 8)
        c.drawString(50, h - 30, "Journal of Fictional Results 12 (2026)")
        c.drawCentredString(w / 2, 25, str(d.page))

    frames = [Frame(50, 50, 235, h - 100, id="l"), Frame(310, 50, 235, h - 100, id="r")] if two_column else [Frame(50, 50, w - 100, h - 100)]
    doc = BaseDocTemplate(buf, pagesize=A4)
    doc.addPageTemplates([PageTemplate(frames=frames, onPage=deco)])
    s = getSampleStyleSheet()
    body, head = s["BodyText"], s["Heading2"]
    filler = "The procedure was repeated for every participant in the fictional cohort and recorded by two observers. " * 4
    story = [Paragraph("Abstract", head), Paragraph("This study aims to test parsing. The accuracy was 95.2% overall.", body),
             Paragraph("Introduction", head)] + [Paragraph(filler, body) for _ in range(5)]
    story += [Paragraph("Methods", head), Paragraph("We included a total of 200 students. " + filler, body), Paragraph(filler, body),
              Paragraph("Results", head), Paragraph("The accuracy was 92.5%, and 50 of 200 (30.0%) failed.", body),
              Paragraph("Table 1. Model performance.", body),
              Table([["Model", "Accuracy"], ["Baseline", "89.1"], ["Proposed", "92.5"]], style=TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black)]))]
    story += [Paragraph(filler, body) for _ in range(6)]
    story += [Paragraph("Conclusion", head), Paragraph("The method works in this fictional example.", body),
              Paragraph("References", head),
              Paragraph("[1] LeCun, Y., Bengio, Y., &amp; Hinton, G. (2015). Deep learning. Nature, 521(7553), 436-444. https://doi.org/10.1038/nature14539", body)]
    doc.build(story)
    return buf.getvalue()
