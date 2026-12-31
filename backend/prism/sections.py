"""Canonical section recognition (English and Indonesian headings)."""
from __future__ import annotations

import re

_PATTERNS = [
    ("abstract", r"^(abstract|abstrak|ringkasan|summary)\b"),
    ("keywords", r"^(keywords?|kata[ -]kunci|index terms)\b"),
    ("data_availability", r"(data availability|availability of data|ketersediaan data|data and code availability)"),
    ("code_availability", r"(code availability|software availability|ketersediaan (kode|program))"),
    ("funding", r"^(funding|financial support|pendanaan|sumber dana)"),
    ("ethics", r"(ethic|institutional review|persetujuan etik|etika penelitian|informed consent)"),
    ("conflicts", r"(conflicts? of interest|competing interests?|declaration of interest|konflik kepentingan)"),
    ("contributions", r"(author contributions?|kontribusi penulis|credit authorship)"),
    ("acknowledgments", r"^(acknowledge?ments?|ucapan terima ?kasih)"),
    ("limitations", r"(limitations?|keterbatasan)"),
    ("references", r"^(references|bibliography|daftar pustaka|daftar rujukan|referensi|works cited)\b"),
    ("appendix", r"^(appendix|appendices|lampiran|supplementary|supporting information)"),
    ("conclusion", r"(conclusion|concluding remarks|kesimpulan|simpulan|^penutup)"),
    ("discussion", r"(discussion|pembahasan|diskusi)"),
    ("results", r"(^results?\b|findings|hasil( penelitian| dan pembahasan)?$|^hasil\b|experimental results|evaluation)"),
    ("methods", r"(method|materials and|metodologi|metode|experimental (setup|design|procedure)|study design|research design|proposed (approach|model|framework))"),
    ("literature", r"(literature review|related (work|studies)|theoretical (background|framework)|tinjauan pustaka|kajian (pustaka|teori)|landasan teori|background)"),
    ("objectives", r"(objectives?|research questions?|aims|hypothes[ei]s|tujuan|rumusan masalah|hipotesis)"),
    ("introduction", r"(introduction|pendahuluan|latar belakang)"),
]
_NUMBERING = re.compile(r"^\s*(?:BAB\s+[IVX]+|[IVX]+[.)]|\d+(?:\.\d+)*[.)]?|[A-H][.)])\s*", re.I)


def strip_numbering(title: str) -> str:
    return _NUMBERING.sub("", title).strip(" :.-—")


def canonical(title: str) -> str | None:
    t = strip_numbering(title).lower()
    if not t or len(t) > 90:
        return None
    for key, pat in _PATTERNS:
        if re.search(pat, t):
            return key
    return None


def is_plain_heading(line: str) -> bool:
    """A short standalone line that names a well-known section."""
    s = line.strip()
    if not s or len(s) > 60 or s.endswith((".", ",", ";")) or len(s.split()) > 7:
        return False
    return canonical(s) is not None and (s[0].isupper() or s[0].isdigit())


# the word after the number must be capitalised: "Table 1 shows ..." is a sentence, not a caption
CAPTION = re.compile(r"^\s*((?i:table|tabel|figure|fig\.|gambar))\s*(\d+|[IVX]+)\s*([.:|—-]|\s[A-Z])")


def caption_label(text: str) -> str:
    # publishers often set the previous item's DOI link directly above the next caption
    m = CAPTION.match(re.sub(r"^\s*https?://\S+\s+", "", text))
    if not m:
        return ""
    kind = "Table" if m.group(1).lower() in ("table", "tabel") else "Figure"
    return f"{kind} {m.group(2).upper()}"


def assign_sections(blocks) -> None:
    """Propagate canonical section + paragraph numbers across blocks in reading order."""
    current, title, n = "front", "", 0
    for b in blocks:
        if b.type == "title":
            current, title, n = "front", "", 0
        if b.type == "heading":
            key = canonical(b.text)
            numbering = re.match(r"^\s*(\d+)\.\d+", b.text)
            if key and not (numbering and current in ("methods", "results")):
                current, n = key, 0
            elif not key and current in ("front", "abstract", "keywords"):
                current, n = "body", 0
            title = b.text
        else:
            m = re.match(r"^\s*(abstract|abstrak)\s*[:.—-]\s*", b.text, re.I)
            if m:
                current, title, n = "abstract", m.group(1), 0
            elif re.match(r"^\s*(keywords?|kata kunci|index terms)\s*[:.—-]", b.text, re.I):
                current, title, n = "keywords", "Keywords", 0
        b.section, b.section_title = current, title
        if b.type in ("paragraph", "reference"):
            n += 1
        b.para = n
        if b.section == "references" and b.type == "paragraph":
            b.type = "reference"
        if b.type in ("caption", "table") and not b.label:
            b.label = caption_label(b.text)
