"""Regressions for problems first seen on publisher PDFs (re-created here with invented text)."""
from prism.audits.references import parse_entry
from prism.schema import Block
from prism.sections import CAPTION, caption_label

B = Block(id="b1", type="reference", text="")


def test_sentence_about_a_table_is_not_a_caption():
    assert not CAPTION.match("Table 1 shows the results of the second run.")
    assert CAPTION.match("Table 1. Results of the second run")


def test_caption_after_a_publisher_doi_link():
    assert caption_label("https://doi.org/10.1371/journal.pone.0000000.t003 Table 4. Scores") == "Table 4"


def test_doi_broken_by_line_wrapping_is_rejoined():
    e = parse_entry("Doe AB, Roe C. A study of things. J Things. 2020; 1:2. https://doi.org/10. 1234/abc. 5678", 1, B)
    assert e["doi"] == "10.1234/abc.5678"


def test_truncated_doi_is_not_looked_up():
    e = parse_entry("Doe AB. A study of things. J Things. 2020. https://doi.org/10.1234/", 1, B)
    assert e["doi"] is None


def test_vancouver_title_is_not_the_journal_name():
    e = parse_entry("Doe AB, Roe C. Genome study of soybean reflectance bands. Front Plant Sci. 2021; 12:1.", 1, B)
    assert e["title"].startswith("Genome study of soybean")
