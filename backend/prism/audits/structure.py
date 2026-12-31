"""Structure Inspector: design-specific reporting completeness (not a validity score)."""
from __future__ import annotations

import re

from ..schema import Document, L, finding

M = "structure"

PROFILES = ["quantitative", "qualitative", "mixed", "machine_learning", "experimental", "systematic_review",
            "meta_analysis", "engineering", "computational", "other"]
_REVIEW = {"systematic_review", "meta_analysis"}
_CODE = {"machine_learning", "computational", "engineering"}

# key, label, sections that satisfy it, text cues that satisfy it, severity, applicability
ITEMS = [
    ("abstract", L("Abstract", "Abstrak"), {"abstract"}, None, "major", lambda p, t: True),
    ("keywords", L("Keywords", "Kata kunci"), {"keywords"}, r"\b(keywords|kata kunci|index terms)\s*[:—-]", "minor", lambda p, t: True),
    ("introduction", L("Introduction", "Pendahuluan"), {"introduction"}, None, "moderate", lambda p, t: True),
    ("objectives", L("Research objective or question", "Tujuan atau pertanyaan penelitian"), {"objectives"},
     r"\b(aims?|objective|purpose|research question|we investigate|we propose|this (study|paper|research|work) (aims|examines|investigates|proposes|presents|evaluates)|tujuan|bertujuan|rumusan masalah|hipotesis)\b", "major", lambda p, t: True),
    ("methods", L("Methods", "Metode"), {"methods"}, None, "major", lambda p, t: True),
    ("results", L("Results / findings", "Hasil / temuan"), {"results"}, None, "major", lambda p, t: True),
    ("discussion", L("Discussion", "Pembahasan"), {"discussion"}, r"hasil dan pembahasan|results and discussion", "moderate", lambda p, t: p != "engineering"),
    ("limitations", L("Limitations", "Keterbatasan penelitian"), {"limitations"}, r"\blimitation|limited (to|by)|keterbatasan", "moderate", lambda p, t: True),
    ("conclusion", L("Conclusion", "Kesimpulan"), {"conclusion"}, r"\bin conclusion\b|we conclude|disimpulkan", "moderate", lambda p, t: True),
    ("references", L("Reference list", "Daftar pustaka"), {"references"}, None, "major", lambda p, t: True),
    ("data_availability", L("Data availability statement", "Pernyataan ketersediaan data"), {"data_availability"},
     r"data (are|is) (publicly )?available|available (up)?on (reasonable )?request|zenodo|figshare|dryad|kaggle|data tersedia", "moderate", lambda p, t: p != "qualitative"),
    ("code_availability", L("Code availability", "Ketersediaan kode"), {"code_availability"},
     r"code (is|are) (publicly )?available|github\.com|gitlab\.com|source code|kode (sumber|program) tersedia", "moderate", lambda p, t: p in _CODE),
    ("funding", L("Funding statement", "Pernyataan pendanaan"), {"funding"}, r"funded by|supported by .{0,80}(grant|fund|foundation)|no (external |specific )?funding|\bfunding\s*:|didanai|hibah|pendanaan", "minor", lambda p, t: True),
    ("conflicts", L("Competing-interests statement", "Pernyataan konflik kepentingan"), {"conflicts"}, r"conflicts? of interest|competing interests?|konflik kepentingan", "minor", lambda p, t: True),
    ("ethics", L("Ethics / consent statement", "Pernyataan etik / persetujuan"), {"ethics"},
     r"ethic(s|al) (approval|committee|clearance)|institutional review board|\bIRB\b|informed consent|declaration of helsinki|persetujuan etik|komite etik|kesediaan", "major",
     lambda p, t: p not in _REVIEW and bool(re.search(r"\b(participants|patients|respondents|human subjects|interview(s|ees)|responden|pasien|peserta didik|siswa|partisipan|informan)\b", t, re.I))),
    ("search_strategy", L("Search strategy and databases", "Strategi pencarian dan basis data"), set(),
     r"search (strategy|string|terms)|scopus|web of science|pubmed|strategi pencarian|kata kunci pencarian", "major", lambda p, t: p in _REVIEW),
    ("eligibility", L("Eligibility criteria", "Kriteria inklusi/eksklusi"), set(), r"(inclusion|exclusion|eligibility) criteria|kriteria (inklusi|eksklusi)", "major", lambda p, t: p in _REVIEW),
    ("flow", L("Study selection flow (e.g. PRISMA)", "Alur seleksi studi (mis. PRISMA)"), set(), r"PRISMA|flow (diagram|chart)|records (identified|screened)|diagram alir", "major", lambda p, t: p in _REVIEW),
    ("heterogeneity", L("Heterogeneity assessment", "Penilaian heterogenitas"), set(), r"heterogeneity|I²|I2\s*=|cochran|heterogenitas", "major", lambda p, t: p == "meta_analysis"),
]


def run(doc: Document, profile: str):
    body = "\n".join(b.text for b in doc.blocks if b.section != "references")
    present_sections = {b.section for b in doc.blocks}
    low = doc.format == "pdf" or not any(b.type == "heading" for b in doc.blocks)
    out, checklist = [], []
    for key, label, secs, cues, sev, applies in ITEMS:
        if not applies(profile, body):
            status = "not_applicable"
        elif secs & present_sections:
            status = "present"
        elif cues and re.search(cues, body, re.I):
            status = "present" if key in ("objectives", "keywords", "ethics", "search_strategy", "eligibility", "flow", "heterogeneity") else "partial"
        else:
            status = "not_identified"
        checklist.append({"key": key, "label": label, "status": status})
        if status == "not_identified":
            out.append(finding(
                M, f"missing_{key}", sev, "candidate", key=key,
                issue=L(f"Not identified: {label['en']}.", f"Tidak teridentifikasi: {label['id']}."),
                action=L("Add it if the study design and target journal require it, or ignore if it appears in a form the parser did not recognise.",
                         "Tambahkan bila desain penelitian dan jurnal tujuan mensyaratkannya, atau abaikan bila sebenarnya ada dalam bentuk yang tidak dikenali parser."),
                method=L("Search for a matching section heading or standard wording." + (" Extraction from this file is less reliable, so verify manually." if low else ""),
                         "Pencarian judul bagian atau frasa baku." + (" Ekstraksi berkas ini kurang andal, jadi verifikasi manual." if low else ""))))

    # Figure / table numbering and cross-references
    captions: dict[str, list] = {}
    cited: dict[str, object] = {}
    for b in doc.blocks:
        if b.section == "references":
            continue
        if b.type == "caption" and b.label:
            captions.setdefault(b.label, []).append(b)
        elif b.type == "paragraph":
            for m in re.finditer(r"\b(Table|Tabel|Figure|Fig\.|Gambar)s?\s*(\d+)\b", b.text):
                kind = "Table" if m[1] in ("Table", "Tabel") else "Figure"
                cited.setdefault(f"{kind} {m[2]}", (b, m.start(), m.end()))
    method = L("Matching in-text mentions against extracted captions.", "Pencocokan sebutan dalam teks dengan keterangan yang terekstrak.")
    if doc.format != "latex":
        for label, (b, s, e) in cited.items():
            if label not in captions:
                out.append(finding(M, "missing_caption", "moderate", "candidate", block=b, start=s, end=e, key=label,
                                   issue=L(f"{label} is mentioned but no caption for it was found.", f"{label} disebut tetapi keterangannya tidak ditemukan."),
                                   action=L("Check that the item exists and its caption is numbered correctly.", "Periksa bahwa itemnya ada dan penomoran keterangannya benar."), method=method))
    for label, blocks in captions.items():
        blocks = [x for x in blocks if not re.search(r"\((continued|cont\.?|lanjutan)\)", x.text, re.I)]
        if len(blocks) > 1:
            out.append(finding(M, "duplicate_caption", "moderate", "candidate", block=blocks[1], key=label,
                               issue=L(f"More than one caption is numbered {label}.", f"Lebih dari satu keterangan bernomor {label}."),
                               action=L("Renumber the captions.", "Perbaiki penomoran."), method=method))
        if label not in cited and doc.format != "latex":
            out.append(finding(M, "uncited_caption", "minor", "deterministic" if doc.format != "pdf" else "candidate", block=blocks[0], key=label,
                               issue=L(f"{label} is never referred to in the text.", f"{label} tidak pernah dirujuk dalam teks."),
                               action=L("Cite it where relevant or remove it.", "Rujuk di bagian yang relevan atau hapus."), method=method))
    for kind in ("Table", "Figure"):
        nums = sorted(int(l.split()[1]) for l in captions if l.startswith(kind) and l.split()[1].isdigit())
        gaps = sorted(set(range(1, max(nums, default=0) + 1)) - set(nums))
        if gaps:
            out.append(finding(M, "numbering_gap", "minor", "candidate", key=f"{kind}{gaps}",
                               issue=L(f"{kind} numbering skips {gaps}.", f"Penomoran {'tabel' if kind == 'Table' else 'gambar'} melompati {gaps}."),
                               action=L("Check the numbering.", "Periksa penomoran."), method=method))
    return out, checklist


def submission_check(doc: Document, req: dict):
    """Checks against requirements typed in by the user; nothing is assumed about any journal."""
    words = lambda blocks: sum(len(b.text.split()) for b in blocks)  # noqa: E731
    total = words(b for b in doc.blocks if b.section not in ("references", "appendix") and b.type in ("paragraph", "heading", "title"))
    abstract = [b for b in doc.in_sections("abstract")]
    kw_block = next((b for b in doc.blocks if b.section == "keywords" and b.type == "paragraph"), None)
    kws = [k for k in re.split(r"[;,·•]", re.sub(r"^\s*(keywords?|kata kunci|index terms)\s*[:—.-]", "", kw_block.text, flags=re.I)) if k.strip()] if kw_block else []
    n_refs = sum(b.type == "reference" for b in doc.blocks)
    rows = []

    def add(key, label, value, limit, ok):
        rows.append({"key": key, "label": label, "value": value, "requirement": limit, "ok": ok})

    if req.get("max_words"):
        add("max_words", L("Main-text words (approx.)", "Jumlah kata isi (perkiraan)"), total, f"≤ {req['max_words']}", total <= req["max_words"])
    if req.get("max_abstract_words"):
        n = words(abstract)
        add("max_abstract_words", L("Abstract words", "Jumlah kata abstrak"), n if abstract else None, f"≤ {req['max_abstract_words']}", n <= req["max_abstract_words"] if abstract else None)
    if req.get("min_keywords") or req.get("max_keywords"):
        lo, hi = req.get("min_keywords") or 0, req.get("max_keywords") or 99
        add("keywords", L("Keywords", "Kata kunci"), len(kws) if kw_block else None, f"{lo}–{hi}", lo <= len(kws) <= hi if kw_block else None)
    if req.get("max_references"):
        add("max_references", L("References", "Referensi"), n_refs, f"≤ {req['max_references']}", n_refs <= req["max_references"])
    findings = [finding(M, f"journal_{r['key']}", "moderate", "deterministic" if doc.format != "pdf" else "candidate",
                        block=abstract[0] if r["key"] == "max_abstract_words" and abstract else None, key=r["key"] + str(r["value"]),
                        issue=L(f"{r['label']['en']}: {r['value']} does not meet your requirement {r['requirement']}.", f"{r['label']['id']}: {r['value']} tidak memenuhi syarat {r['requirement']}."),
                        action=L("Revise to meet the journal's limit.", "Revisi agar memenuhi batas jurnal."),
                        method=L("Count compared with the requirement you entered.", "Hitungan dibandingkan dengan syarat yang Anda masukkan."))
                for r in rows if r["ok"] is False]
    return findings, rows
