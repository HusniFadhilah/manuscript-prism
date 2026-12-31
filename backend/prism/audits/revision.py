"""Revision Tracker: version comparison and response-to-reviewers alignment."""
from __future__ import annotations

import math
import re
from collections import Counter
from difflib import SequenceMatcher

from ..schema import Document, L
from ..textutil import normalize_numbers, sentences
from .references import author_year_citations, numeric_citations

_STOP = set("""the a an and or of to in on for with is are was were be been this that these those we our you your it its as by
from at not has have had will would should could can may please also more than into about they their them there which what
how why who when where authors author reviewer comment paper manuscript study section page line revised revision added thank
yang dan di ke dari untuk pada dengan ini itu adalah atau kami penulis naskah mohon agar sudah telah akan dapat lebih juga
bagian halaman terima kasih saran komentar penelaah""".split())


def _words(s: str):
    return [w.rstrip("s") if len(w) > 4 else w for w in re.findall(r"[a-zà-þ][a-zà-þ0-9\-]{2,}", s.lower()) if w not in _STOP]


def _units(doc: Document):
    return [b for b in doc.blocks if b.type in ("title", "heading", "paragraph", "caption", "table", "reference")]


def _cites(text: str):
    out = set()
    for *_, nums in numeric_citations(text):
        out |= {f"[{n}]" for n in nums}
    out |= {f"{n} ({y})" for *_, n, y in author_year_citations(text)}
    out |= set(re.findall(r"@[^;\]\s]+", text))
    return out


def _numbers(text: str, lang: str):
    return Counter(re.findall(r"(?<![\w.\[])\d+(?:\.\d+)?%?", normalize_numbers(re.sub(r"\[[^\]]*\]", " ", text), lang)))


def compare(old: Document, new: Document) -> dict:
    a, b = _units(old), _units(new)
    norm = lambda s: re.sub(r"\s+", " ", s).strip().lower()  # noqa: E731
    sm = SequenceMatcher(None, [norm(x.text) for x in a], [norm(x.text) for x in b], autojunk=False)
    changes = []

    def entry(kind, o=None, n=None):
        ot, nt = o.text if o else "", n.text if n else ""
        x = n or o
        nums_o, nums_n = _numbers(ot, old.language), _numbers(nt, new.language)
        co, cn = _cites(ot) if x.type != "reference" else set(), _cites(nt) if x.type != "reference" else set()
        tags = []
        if x.type == "table":
            tags.append("table")
        if x.type == "caption" and x.label.startswith("Figure"):
            tags.append("figure")
        if x.section == "methods":
            tags.append("methods")
        if x.section == "conclusion":
            tags.append("conclusion")
        if x.type == "reference":
            tags.append("references")
        if o and n and nums_o != nums_n:
            tags.append("numbers")
        if co != cn:
            tags.append("citations")
        changes.append({
            "kind": kind, "tags": tags, "type": x.type, "section": x.section,
            "old": ot, "new": nt, "old_block": o.id if o else None, "new_block": n.id if n else None,
            "old_page": o.page if o else None, "new_page": n.page if n else None,
            "numbers_removed": sorted((nums_o - nums_n).elements()) if o and n else [],
            "numbers_added": sorted((nums_n - nums_o).elements()) if o and n else [],
            "citations_removed": sorted(co - cn), "citations_added": sorted(cn - co),
        })

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        olds, news = list(a[i1:i2]), list(b[j1:j2])
        pairs = sorted(((SequenceMatcher(None, o.text, n.text, autojunk=False).ratio(), i, j)
                        for i, o in enumerate(olds) for j, n in enumerate(news)
                        if SequenceMatcher(None, o.text, n.text, autojunk=False).quick_ratio() > 0.45), reverse=True) \
            if len(olds) * len(news) <= 2500 else []
        used_o, used_n = set(), set()
        for r, i, j in pairs:
            if r > 0.45 and i not in used_o and j not in used_n:
                used_o.add(i)
                used_n.add(j)
                entry("modified", olds[i], news[j])
        for i, o in enumerate(olds):
            if i not in used_o:
                entry("removed", o=o)
        for j, n in enumerate(news):
            if j not in used_n:
                entry("added", n=n)
    heads = lambda d: {re.sub(r"^\W*[\d.]+\s*", "", x.text).strip().lower() for x in d.blocks if x.type == "heading"}  # noqa: E731
    return {"changes": changes,
            "sections_added": sorted(heads(new) - heads(old)), "sections_removed": sorted(heads(old) - heads(new)),
            "counts": dict(Counter(c["kind"] for c in changes))}


def diff_findings(old: list[dict], new: list[dict]) -> dict:
    """What happened to earlier findings. "Not detected" is not the same as "fixed"."""
    base = lambda f: f["fingerprint"]  # noqa: E731
    n = {base(f) for f in new}
    o = {base(f) for f in old}
    return {"no_longer_detected": [f for f in old if base(f) not in n],
            "persisting": [f for f in new if base(f) in o],
            "new": [f for f in new if base(f) not in o]}


# ------------------------------------------------------------ response to reviewers
_HEAD = re.compile(r"^\s*(?:reviewer|referee|penelaah|mitra bestari)\s*#?\s*(\d+|[A-E])\b\s*[:.\-]?\s*(.*)$", re.I)
_ITEM = re.compile(r"^\s*(?:(?:comment|point|komentar|poin|C|R\d+[.\-])\s*#?\s*(\d+(?:\.\d+)*)\s*[:.)\-]?|(\d{1,2}(?:\.\d+)*)\s*[.)]|[-•*]\s)\s*(.*)$", re.I)
_REPLY = re.compile(r"^\s*(?:(?:author(?:s['’]?)?\s+)?(?:response|reply)|answer|tanggapan|jawaban|respons)\s*(?:\d+(?:\.\d+)*)?\s*[:.\-]\s*(.*)$", re.I)


def parse_items(text: str) -> list[dict]:
    """Split reviewer comments (or a response letter) into numbered items."""
    items, reviewer, cur, mode, auto = [], "1", None, "comment", 0
    for line in text.replace("\r\n", "\n").split("\n"):
        h = _HEAD.match(line)
        if h:
            reviewer, cur, auto = h[1], None, 0
            line = h[2]
        if not line.strip():
            continue
        r = _REPLY.match(line)
        if r and cur is not None:
            mode = "reply"
            cur["reply"] = (cur["reply"] + " " + r[1]).strip()
            continue
        m = _ITEM.match(line)
        if m:
            auto += 1
            cur = {"reviewer": reviewer, "number": m[1] or m[2] or str(auto), "text": m[3].strip(), "reply": ""}
            items.append(cur)
            mode = "comment"
        elif cur is None:
            auto += 1
            cur = {"reviewer": reviewer, "number": str(auto), "text": line.strip(), "reply": ""}
            items.append(cur)
            mode = "comment"
        else:
            key = "reply" if mode == "reply" else "text"
            cur[key] = (cur[key] + " " + line.strip()).strip()
    return [i for i in items if i["text"]]


def _cosine(a: Counter, b: Counter, idf) -> float:
    dot = sum(a[w] * b[w] * idf.get(w, 1) ** 2 for w in a.keys() & b.keys())
    na = math.sqrt(sum((a[w] * idf.get(w, 1)) ** 2 for w in a))
    nb = math.sqrt(sum((b[w] * idf.get(w, 1)) ** 2 for w in b))
    return dot / (na * nb) if na and nb else 0.0


def respond(old: Document, new: Document, comments: str, response: str = "") -> list[dict]:
    items = parse_items(comments)
    replies = parse_items(response) if response.strip() else []
    diff = compare(old, new)
    changed = [c for c in diff["changes"] if c["kind"] != "removed"]
    old_text = re.sub(r"\W+", " ", " ".join(b.text for b in old.blocks)).lower()
    new_text = re.sub(r"\W+", " ", " ".join(b.text for b in new.blocks)).lower()
    docs = [set(_words(c["new"])) for c in changed] or [set()]
    df = Counter(w for d in docs for w in d)
    idf = {w: math.log((1 + len(docs)) / (1 + n)) + 1 for w, n in df.items()}
    by_no = {(r["reviewer"], r["number"]): r for r in replies}
    rows = []
    for it in items:
        rep = by_no.get((it["reviewer"], it["number"]))
        reply, align = "", "none"
        if it["reply"]:
            reply, align = it["reply"], "inline"
        elif rep:
            reply, align = (rep["reply"] or rep["text"]), "number"
        elif replies:
            best = max(replies, key=lambda r: _cosine(Counter(_words(it["text"])), Counter(_words(r["text"] + " " + r["reply"])), {}))
            if _cosine(Counter(_words(it["text"])), Counter(_words(best["text"] + " " + best["reply"])), {}) > 0.2:
                reply, align = (best["reply"] or best["text"]), "similarity"
        query = Counter(_words(it["text"] + " " + reply))
        scored = []
        for c in changed:
            added = c["new"]
            if c["kind"] == "modified":
                before = {s.strip() for *_, s in sentences(c["old"])}
                added = " ".join(s for *_, s in sentences(c["new"]) if s.strip() not in before) or c["new"]
            score = _cosine(query, Counter(_words(added)), idf)
            shared = set(query) & set(_words(added))
            if score >= 0.12 and len(shared) >= 2:
                scored.append((score, c, sorted(shared, key=lambda w: -idf.get(w, 1))[:6]))
        scored.sort(key=lambda x: -x[0])
        # Verbatim passages quoted by the authors must exist in the revised manuscript.
        quotes = [{"text": q, "found": re.sub(r"\W+", " ", q).strip().lower() in new_text,
                   "was_already_there": re.sub(r"\W+", " ", q).strip().lower() in old_text}
                  for q in re.findall(r"[“\"]([^”\"]{25,})[”\"]", reply)]
        claims_change = bool(re.search(r"\b(added|revised|changed|updated|modified|included|rewrote|corrected|expanded|removed|now (reads|states|includes)|ditambahkan|menambahkan|direvisi|merevisi|diubah|diperbaiki|memperbaiki|dihapus)\b", reply, re.I))
        rebuts = bool(re.search(r"respectfully (disagree|decline)|we disagree|did not (change|add|revise)|not (necessary|possible|feasible|appropriate)|beyond the scope|we (have )?retain|tidak (dapat|setuju|diubah|memungkinkan)|di luar (cakupan|lingkup)", reply, re.I))
        strength = scored[0][0] if scored else 0
        missing_quote = any(not q["found"] for q in quotes)
        if rebuts and len(reply.split()) >= 12 and not (claims_change and strength >= 0.2):
            status = "justified"
            why = L("The response gives a reasoned justification instead of a change.", "Respons memberi alasan alih-alih perubahan.")
        elif missing_quote:
            status = "verify"
            why = L("Text quoted in the response was not found in the revised manuscript.", "Teks yang dikutip dalam respons tidak ditemukan di naskah revisi.")
        elif (any(q["found"] and not q["was_already_there"] for q in quotes)) or (strength >= 0.22 and reply):
            status = "addressed"
            why = L("A response exists and related new or changed text was found.", "Ada respons dan teks baru/berubah yang terkait ditemukan.")
        elif scored:
            status = "partial"
            why = L("Related changes are weak, or there is no response to go with them.", "Perubahan terkait lemah, atau tidak disertai respons.")
        elif claims_change:
            status = "verify"
            why = L("The response says something changed, but no related change was detected.", "Respons menyatakan ada perubahan, tetapi perubahan terkait tidak terdeteksi.")
        elif reply:
            status = "verify"
            why = L("A response exists but its evidence in the revision cannot be determined automatically.", "Ada respons, tetapi buktinya di revisi tidak dapat ditentukan otomatis.")
        else:
            status = "not_identified"
            why = L("No response and no related change were found.", "Tidak ditemukan respons maupun perubahan terkait.")
        rows.append({"reviewer": it["reviewer"], "number": it["number"], "comment": it["text"], "response": reply,
                     "alignment": align, "status": status, "reason": why, "quotes": quotes,
                     "evidence": [{"block_id": c["new_block"], "page": c["new_page"], "section": c["section"],
                                   "text": c["new"][:400], "kind": c["kind"], "shared_terms": s, "score": round(sc, 2)}
                                  for sc, c, s in scored[:3]]})
    return rows
