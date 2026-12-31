"""Reference Prism: citation/bibliography reconciliation and record verification."""
from __future__ import annotations

import html
import re
import unicodedata
from difflib import SequenceMatcher

from ..schema import Document, L, evidence, finding
from ..scholarly import LookupError_
from ..textutil import sentence_at

M = "references"
DOI_RE = re.compile(r"\b10\.\d{4,9}/[^\s\"<>\]\[{}|]+", re.I)


def normalize_doi(s: str) -> str:
    s = s.strip().lower()
    s = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", s)
    s = s.rstrip(".,;:'")
    while s.endswith(")") and s.count("(") < s.count(")"):
        s = s[:-1]
    return s


def norm_title(s: str) -> str:
    s = html.unescape(re.sub(r"<[^>]+>", "", s or ""))
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return " ".join(re.findall(r"[a-z0-9]+", s))


def parse_entry(text: str, index: int, block) -> dict:
    raw = text
    key = None
    m = re.match(r"^\s*\[@([^\]]*)\]\s*", text)
    if m:
        key, text = m[1], text[m.end():]
    number = None
    m = re.match(r"^\s*(?:\[(\d+)\]|(\d{1,3})\.)\s*", text)
    if m:
        number, text = int(m[1] or m[2]), text[m.end():]
    # PDF line wrapping can leave a space inside a DOI: rejoin after its punctuation
    text = re.sub(r"(doi\.org/|doi:\s*)(10\.\s*\d[^,;]*)",
                  lambda m: m[1] + re.sub(r"(?<=[./_\-(])\s+(?=[A-Za-z0-9(])", "", m[2]), text, flags=re.I)
    dm = DOI_RE.search(text)
    doi = normalize_doi(dm.group(0)) if dm else None
    if doi and doi[-1] in "/-_(":
        doi = None  # truncated; reported as malformed rather than looked up
    clean = DOI_RE.sub("", re.sub(r"https?://\S+|doi:\s*", "", text)).strip()
    ym = re.search(r"\((19|20)\d{2}[a-z]?\)", clean) or re.search(r"(?<![\d-])(19|20)\d{2}(?![\d-])", clean)
    year = int(re.sub(r"\D", "", ym.group(0))[:4]) if ym else None
    title, journal = "", ""
    q = re.search(r"[“\"]([^”\"]{12,})[”\"]", clean)
    apa = re.search(r"\((?:19|20)\d{2}[a-z]?[^)]*\)\.?\s*(.+?[.?!])(?:\s+|$)(.*)", clean)
    # Vancouver: "Surname AB, Surname C. Title. Journal. 2020" (no periods inside the author list)
    van = re.match(r"\s*[^.()]*?\b[A-Z]{1,4}(?:,\s*et al)?\.\s+(.{10,}?[.?!])\s+(.*)", clean)
    if q:
        title, journal = q[1], clean[q.end():].lstrip(" ,.")
    elif apa and len(apa[1]) > 8:
        title, journal = apa[1], apa[2]
    elif van and re.search(r"\b[A-Z][\w'’\-]+ [A-Z]{1,4}\b", clean[:60]):
        title, journal = van[1], van[2]
    else:
        parts = [p for p in re.split(r"(?<=[a-z0-9?)]{2}[.?])\s+", clean) if p]
        if len(parts) >= 2:
            title, journal = parts[1], " ".join(parts[2:])
    first = re.match(r"\s*([A-ZÀ-Þ][\w'’\-]+(?:\s[A-Z][a-z'’\-]+)?)\s*,", clean) or \
        re.match(r"\s*(?:[A-Z]\.\s*)*([A-ZÀ-Þ][\w'’\-]{2,})", clean)
    return {"index": index, "number": number or index, "key": key, "raw": raw, "doi": doi, "year": year,
            "title": title.strip(" ."), "rest": journal.strip(), "first_author": first[1] if first else "",
            "block_id": block.id, "page": block.page, "status": "not_checked", "match_method": None,
            "record": None, "updates": [], "cited_in": []}


def extract_entries(doc: Document) -> list[dict]:
    blocks = [b for b in doc.blocks if b.section == "references" and b.type == "reference"]
    entries = [parse_entry(b.text, i, b) for i, b in enumerate(blocks, 1)]
    by_key = {e["key"]: e for e in doc.bib}
    for e in entries:
        src = by_key.get(e["key"])
        if src:
            e.update(title=src.get("title", e["title"]), doi=normalize_doi(src["doi"]) if src.get("doi") else e["doi"],
                     year=int(src["year"]) if str(src.get("year", "")).isdigit() else e["year"],
                     first_author=re.split(r"\s+and\s+", src.get("author", ""))[0].split(",")[0].strip() or e["first_author"])
    return entries


def numeric_citations(text: str):
    for m in re.finditer(r"\[(\s*\d{1,3}(?:\s*[-–,;]\s*\d{1,3})*\s*)\]", text):
        nums = []
        for part in re.split(r"[,;]", m[1]):
            r = re.split(r"[-–]", part)
            a = int(r[0])
            z = int(r[-1])
            nums += list(range(a, z + 1)) if 0 <= z - a < 60 else [a, z]
        yield m.start(), m.end(), nums


_NAME = r"[A-ZÀ-Þ][\w'’\-]+"
_AY_PAREN = re.compile(rf"\(([^()]*?(?:19|20)\d{{2}}[a-z]?[^()]*?)\)")
_AY_NARR = re.compile(rf"({_NAME})(?:\s+(?:et al\.?|dkk\.?|and\s+{_NAME}|&\s+{_NAME}|dan\s+{_NAME}))?\s+\(((?:19|20)\d{{2}})[a-z]?\)")
_NOT_NAMES = {"In", "The", "Table", "Figure", "Since", "During", "From", "Until", "Between", "After", "Before", "January",
              "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December",
              "Census", "Tabel", "Gambar", "Pada", "Tahun"}


def author_year_citations(text: str):
    for m in _AY_NARR.finditer(text):
        if m[1] not in _NOT_NAMES:
            yield m.start(), m.end(), m[1], int(m[2])
    for m in _AY_PAREN.finditer(text):
        for part in m[1].split(";"):
            a = re.match(rf"\s*(?:see\s+|e\.g\.,?\s+|lihat\s+)?({_NAME})[^0-9]*?,?\s*((?:19|20)\d{{2}})", part)
            if a and a[1] not in _NOT_NAMES:
                yield m.start(), m.end(), a[1], int(a[2])


def reconcile(doc: Document, entries: list[dict]):
    """Offline checks: missing entries, uncited entries, duplicates, DOI syntax."""
    out = []
    if not entries:
        return out
    body = [b for b in doc.blocks if b.section != "references"]
    by_num = {e["number"]: e for e in entries}
    by_key = {e["key"]: e for e in entries if e["key"]}
    keyed = sum(1 for b in body for _ in re.finditer(r"\[@", b.text))
    numeric = sum(1 for b in body for _ in numeric_citations(b.text))
    ay = sum(1 for b in body for _ in author_year_citations(b.text))
    style = "key" if keyed else "numeric" if numeric >= ay else "author-year"
    method = L(f"In-text citations ({style}) matched against the reference list.",
               f"Sitasi dalam teks ({style}) dicocokkan dengan daftar pustaka.")
    ver = "candidate" if doc.format == "pdf" else "deterministic"
    missing_seen = set()

    def missing(b, s, e, what):
        if what in missing_seen:
            return
        missing_seen.add(what)
        a, z, _ = sentence_at(b.text, s)
        out.append(finding(M, "citation_without_entry", "major", ver, block=b, start=a, end=z, key=str(what), method=method,
                           issue=L(f"Citation {what} has no matching entry in the reference list.", f"Sitasi {what} tidak punya entri di daftar pustaka."),
                           action=L("Add the reference or correct the citation.", "Tambahkan referensinya atau perbaiki sitasi.")))

    for b in body:
        if style == "numeric":
            for s, e, nums in numeric_citations(b.text):
                if len(nums) > 1 and 0 in nums:
                    continue
                if max(nums) > 4 * len(entries) + 20 or 0 in nums:
                    continue
                for n in nums:
                    if n in by_num:
                        by_num[n]["cited_in"].append({"block_id": b.id, "sentence": sentence_at(b.text, s)[2]})
                    else:
                        missing(b, s, e, f"[{n}]")
        elif style == "key":
            for m in re.finditer(r"@([^;\]\s]+)", b.text):
                if m[1] in by_key:
                    by_key[m[1]]["cited_in"].append({"block_id": b.id, "sentence": sentence_at(b.text, m.start())[2]})
                else:
                    missing(b, m.start(), m.end(), f"@{m[1]}")
        else:
            for s, e, name, year in author_year_citations(b.text):
                hits = [x for x in entries if re.search(rf"\b{re.escape(name)}\b", x["raw"]) and x["year"] == year]
                for h in hits:
                    h["cited_in"].append({"block_id": b.id, "sentence": sentence_at(b.text, s)[2]})
                if not hits:
                    missing(b, s, e, f"{name} ({year})")
    by_id = {b.id: b for b in doc.blocks}
    any_cited = any(e["cited_in"] for e in entries)
    for e in entries:
        b = by_id[e["block_id"]]
        if any_cited and not e["cited_in"]:
            out.append(finding(M, "uncited_reference", "minor", ver, block=b, key=e["doi"] or e["raw"][:80], method=method,
                               issue=L(f"Reference {e['number']} is not cited in the text.", f"Referensi {e['number']} tidak disitasi dalam teks."),
                               action=L("Cite it or remove it.", "Sitasi atau hapus.")))
        if e["raw"].count("10.") and not e["doi"] and re.search(r"doi", e["raw"], re.I):
            out.append(finding(M, "doi_malformed", "moderate", "deterministic", block=b, key=e["raw"][:80],
                               issue=L("The DOI in this entry is malformed.", "Format DOI pada entri ini salah."),
                               action=L("Correct the DOI (10.prefix/suffix).", "Perbaiki DOI (10.prefiks/sufiks)."),
                               method=L("DOI syntax check.", "Cek sintaks DOI.")))
    for i, a in enumerate(entries):
        for c in entries[i + 1:]:
            same = (a["doi"] and a["doi"] == c["doi"]) or (not (a["doi"] and c["doi"]) and
                len(norm_title(a["title"])) > 25 and norm_title(a["title"]) == norm_title(c["title"]) and a["year"] == c["year"])
            if same:
                out.append(finding(M, "duplicate_reference", "moderate", "deterministic", block=by_id[c["block_id"]], key=a["doi"] or a["title"],
                                   evidence=[evidence(by_id[a["block_id"]])],
                                   issue=L(f"References {a['number']} and {c['number']} appear to be the same work.", f"Referensi {a['number']} dan {c['number']} tampak merupakan karya yang sama."),
                                   action=L("Merge them and renumber citations.", "Gabungkan dan perbarui penomoran sitasi."),
                                   method=L("Identical normalised DOI, or identical title and year.", "DOI ternormalisasi identik, atau judul dan tahun identik.")))
    return out


def _record(msg: dict) -> dict:
    year = None
    parts = (msg.get("issued") or {}).get("date-parts") or [[None]]
    if parts[0] and parts[0][0]:
        year = parts[0][0]
    return {"doi": (msg.get("DOI") or "").lower(), "title": html.unescape((msg.get("title") or [""])[0]),
            "authors": [a.get("family") or a.get("name", "") for a in msg.get("author", [])][:12],
            "year": year, "journal": html.unescape((msg.get("container-title") or [""])[0]),
            "volume": msg.get("volume"), "issue": msg.get("issue"),
            "pages": msg.get("page") or msg.get("article-number"), "type": msg.get("type"),
            "url": "https://doi.org/" + (msg.get("DOI") or "")}


def _similar(entry: dict, title: str) -> float:
    a, b = norm_title(entry["title"]), norm_title(title)
    if not b:
        return 0.0
    if b in norm_title(entry["raw"]):
        return 1.0
    return SequenceMatcher(None, a, b).ratio() if a else 0.0


_UPDATE_LABEL = {
    "retraction": ("major", L("retraction", "retraksi (penarikan)")),
    "withdrawal": ("major", L("withdrawal", "penarikan (withdrawal)")),
    "removal": ("major", L("removal", "penghapusan")),
    "expression_of_concern": ("major", L("expression of concern", "expression of concern")),
    "correction": ("minor", L("correction", "koreksi")),
    "corrigendum": ("minor", L("corrigendum", "korigendum")),
    "erratum": ("minor", L("erratum", "erratum")),
    "partial_retraction": ("major", L("partial retraction", "retraksi sebagian")),
    "reinstatement": ("info", L("reinstatement", "pemulihan (reinstatement)")),
}


def verify(doc: Document, entries: list[dict], client, limit: int = 150, progress=None):
    """Online verification. Never labels an unmatched reference as fabricated."""
    out = []
    by_id = {b.id: b for b in doc.blocks}
    for i, e in enumerate(entries[:limit]):
        if progress:
            progress(i + 1, min(len(entries), limit))
        b = by_id[e["block_id"]]
        try:
            _verify_one(e, b, client, out)
        except LookupError_ as exc:
            e["status"] = "lookup_failed"
            out.append(finding(M, "lookup_failed", "info", "insufficient", block=b, key=e["raw"][:80],
                               issue=L(f"Reference {e['number']} could not be checked (service unavailable).", f"Referensi {e['number']} tidak dapat diperiksa (layanan tidak tersedia)."),
                               action=L("Run the verification again later.", "Jalankan verifikasi lagi nanti."),
                               method=L(f"Crossref request failed: {str(exc)[:80]}", f"Permintaan Crossref gagal: {str(exc)[:80]}")))
    return out


def _verify_one(e, b, client, out):
    n = e["number"]
    msg, source = None, "Crossref"
    if e["doi"]:
        msg = client.crossref_work(e["doi"])
        if msg is None:
            if not client.handle_exists(e["doi"]):
                e["status"] = "doi_not_registered"
                out.append(finding(M, "doi_not_registered", "major", "external", block=b, key=e["doi"],
                                   source=f"https://doi.org/{e['doi']}",
                                   issue=L(f"The DOI {e['doi']} (reference {n}) does not resolve: it is not registered at doi.org.", f"DOI {e['doi']} (referensi {n}) tidak dapat diresolusi: tidak terdaftar di doi.org."),
                                   action=L("Check the DOI against the publisher's page; typing or extraction errors are common.", "Cocokkan DOI dengan halaman penerbit; salah ketik atau salah ekstraksi sering terjadi."),
                                   method=L("Crossref lookup followed by doi.org handle lookup.", "Pencarian Crossref lalu pencarian handle doi.org.")))
                return
            msg, source = client.datacite_work(e["doi"]), "DataCite"
            if msg is None:
                e["status"] = "registered_elsewhere"
                e["match_method"] = "doi handle only"
                return
        e["match_method"] = f"exact DOI ({source})"
        rec = _record(msg)
        e["record"] = rec
        sim = _similar(e, rec["title"])
        if e["title"] and rec["title"] and sim < 0.6:
            e["status"] = "doi_title_mismatch"
            out.append(finding(M, "doi_title_mismatch", "major", "external", block=b, key=e["doi"], source=rec["url"],
                               evidence=[{"kind": "external", "note": L(f"{source} record title: {rec['title']} ({rec['year']}), {rec['journal']}", f"Judul pada {source}: {rec['title']} ({rec['year']}), {rec['journal']}"), "url": rec["url"]}],
                               issue=L(f"The DOI in reference {n} belongs to a work with a different title.", f"DOI pada referensi {n} milik karya dengan judul berbeda."),
                               action=L("Verify which work you intended to cite and fix the DOI or the title.", "Pastikan karya yang dimaksud lalu perbaiki DOI atau judulnya."),
                               method=L(f"Normalised title similarity {sim:.2f} against the DOI record.", f"Kemiripan judul ternormalisasi {sim:.2f} dengan rekaman DOI.")))
            return
    else:
        items = client.crossref_search(e["raw"][:400])
        scored = sorted(((_similar(e, (m.get("title") or [""])[0]), m) for m in items), key=lambda x: -x[0])
        good = [x for x in scored if x[0] >= 0.9 and (not e["year"] or not _record(x[1])["year"] or abs(_record(x[1])["year"] - e["year"]) <= 1)]
        good = [x for x in good if len(norm_title((x[1].get("title") or [""])[0])) > 15]
        if not good:
            e["status"] = "unresolved"
            out.append(finding(M, "unresolved_reference", "info", "insufficient", block=b, key=e["raw"][:80],
                               issue=L(f"Reference {n} could not be matched in Crossref. This does not mean it is wrong or fabricated (books, theses, reports and many local journals are not indexed).",
                                       f"Referensi {n} tidak dapat dicocokkan di Crossref. Ini tidak berarti salah atau fiktif (buku, tesis, laporan, dan banyak jurnal lokal tidak terindeks)."),
                               action=L("Verify it manually and add a DOI or stable URL if one exists.", "Verifikasi manual dan tambahkan DOI atau URL stabil bila ada."),
                               method=L("Bibliographic search; accepted only at title similarity ≥ 0.90.", "Pencarian bibliografis; diterima hanya bila kemiripan judul ≥ 0,90.")))
            return
        msg = good[0][1]
        rec = e["record"] = _record(msg)
        dois = {(m.get("DOI") or "").lower() for s, m in good}
        e["match_method"] = f"title search (similarity {good[0][0]:.2f})"
        if len(dois) > 1:
            e["status"] = "ambiguous"
            out.append(finding(M, "ambiguous_match", "info", "insufficient", block=b, key=e["raw"][:80],
                               evidence=[{"kind": "external", "note": L(d, d), "url": "https://doi.org/" + d} for d in sorted(dois)],
                               issue=L(f"Reference {n} matches {len(dois)} records (e.g. preprint and journal versions).", f"Referensi {n} cocok dengan {len(dois)} rekaman (mis. versi pracetak dan jurnal)."),
                               action=L("Choose the version you actually used and add its DOI.", "Pilih versi yang benar-benar dipakai dan tambahkan DOI-nya."),
                               method=L("Multiple high-similarity title matches.", "Beberapa judul dengan kemiripan tinggi.")))
    rec = e["record"]
    if e["status"] == "not_checked":
        e["status"] = "verified" if e["doi"] else "matched_approximately"
    mismatches = []
    if e["year"] and rec["year"] and abs(e["year"] - rec["year"]) > (1 if e["doi"] else 0):
        mismatches.append(("year", e["year"], rec["year"]))
    raw_n = norm_title(e["raw"])
    if rec["authors"] and norm_title(rec["authors"][0]) and norm_title(rec["authors"][0]) not in raw_n:
        mismatches.append(("first author", e["first_author"], rec["authors"][0]))
    vol = re.search(r"\b(\d{1,4})\s*\((\d{1,4}(?:[-–]\d+)?)\)", e["rest"]) or re.search(r"vol\.?\s*(\d+)(?:,\s*(?:no\.?|issue)\s*(\d+))?", e["rest"], re.I)
    if vol:
        if rec["volume"] and vol[1] != str(rec["volume"]):
            mismatches.append(("volume", vol[1], rec["volume"]))
        if rec["issue"] and vol[2] and vol[2].replace("–", "-") != str(rec["issue"]):
            mismatches.append(("issue", vol[2], rec["issue"]))
    pages = re.search(r"(?:pp?\.\s*|:\s*|\),\s*)(\d+)\s*[-–]\s*(\d+)", e["rest"])
    if pages and rec["pages"] and re.match(r"\d+-", str(rec["pages"])) and str(rec["pages"]).split("-")[0] != pages[1]:
        mismatches.append(("pages", f"{pages[1]}-{pages[2]}", rec["pages"]))
    if mismatches:
        detail = "; ".join(f"{f}: “{a}” → “{c}”" for f, a, c in mismatches)
        out.append(finding(M, "metadata_mismatch", "moderate" if e["doi"] else "minor", "external" if e["doi"] else "candidate",
                           block=b, key=(e["doi"] or e["raw"][:60]) + detail, source=rec["url"],
                           evidence=[{"kind": "external", "note": L(f"Publisher-deposited record: {rec['title']} — {rec['journal']} {rec['volume'] or ''}({rec['issue'] or ''}) {rec['pages'] or ''}, {rec['year']}", f"Rekaman penerbit: {rec['title']} — {rec['journal']} {rec['volume'] or ''}({rec['issue'] or ''}) {rec['pages'] or ''}, {rec['year']}"), "url": rec["url"]}],
                           issue=L(f"Reference {n} differs from the registry record — {detail}.", f"Referensi {n} berbeda dengan rekaman registri — {detail}."),
                           action=L("Confirm against the publisher's version of record; registry metadata can also contain errors.", "Pastikan dengan versi resmi penerbit; metadata registri juga bisa keliru."),
                           method=L("Field-by-field comparison (online-first and print years may differ).", "Perbandingan per kolom (tahun daring dan cetak bisa berbeda).")))
    for u in msg.get("updated-by") or []:
        kind = (u.get("type") or "").replace("-", "_")
        if kind not in _UPDATE_LABEL:
            continue
        sev, label = _UPDATE_LABEL[kind]
        date = "-".join(f"{p:02d}" for p in ((u.get("updated") or {}).get("date-parts") or [[]])[0])
        notice = "https://doi.org/" + (u.get("DOI") or e["doi"] or "")
        e["updates"].append({"type": kind, "date": date, "notice": notice, "source": u.get("source", "")})
        contextual = any(re.search(r"retract|withdr|retraksi|ditarik|expression of concern", c["sentence"], re.I) for c in e["cited_in"])
        if kind == "reinstatement" or contextual:
            sev = "info"
        ev = [{"kind": "external", "note": L(f"{label['en'].capitalize()} notice dated {date}, source: {u.get('source', 'publisher')}", f"Pemberitahuan {label['id']} tanggal {date}, sumber: {u.get('source', 'penerbit')}"), "url": notice}]
        ev += [{"kind": "manuscript", "block_id": c["block_id"], "quote": c["sentence"][:280], "note": L("Citation context", "Konteks sitasi")} for c in e["cited_in"][:3]]
        out.append(finding(M, f"status_{kind}", sev, "external" if e["doi"] else "candidate", block=b,
                           key=(e["doi"] or e["raw"][:60]) + kind + date, evidence=ev, source=notice,
                           issue=L(f"Reference {n} has a recorded {label['en']}{' (matched by title, confirm it is the same work)' if not e['doi'] else ''}.",
                                   f"Referensi {n} memiliki catatan {label['id']}{' (dicocokkan lewat judul, pastikan karyanya sama)' if not e['doi'] else ''}."),
                           action=L("Read the notice and decide in context. Citing it can be legitimate (history, critique, discussion of the notice); no misconduct is implied.",
                                    "Baca pemberitahuannya dan putuskan sesuai konteks. Menyitasinya bisa sah (sejarah, kritik, pembahasan notisnya); tidak menyiratkan pelanggaran."),
                           method=L("Crossref “updated-by” metadata (publisher and Retraction Watch).", "Metadata “updated-by” Crossref (penerbit dan Retraction Watch).")))
