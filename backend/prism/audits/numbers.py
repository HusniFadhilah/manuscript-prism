"""Number Trace: deterministic reconciliation of numerical reporting."""
from __future__ import annotations

import re

from ..schema import Document, L, evidence, finding
from ..textutil import INT, decimals, normalize_numbers, sentence_at, sentences, to_int

M = "numbers"


def _blocks(doc: Document):
    for b in doc.blocks:
        if b.section != "references" and b.type in ("paragraph", "caption", "footnote"):
            yield b, normalize_numbers(b.text, doc.language)


def _round_ok(actual: float, reported: str) -> bool:
    """True when `reported` is a legitimate rounding (or truncation) of `actual`."""
    d = decimals(reported)
    unit = 10 ** -d
    return abs(actual - float(reported)) <= unit / 2 + 1e-9 or abs(int(actual / unit) * unit - float(reported)) < 1e-9


# ------------------------------------------------------------ percentages
_PCT = r"(?P<p>\d{1,3}(?:\.\d+)?)\s?(?:%|percent\b|persen\b)"
_PCT_FORMS = [
    re.compile(rf"(?P<k>{INT})\s+(?:out of|of the|of|dari)\s+(?P<n>{INT})(?:\s+[A-Za-z\-]+){{0,3}}?\s*\(\s*{_PCT}"),
    re.compile(rf"(?P<k>{INT})\s?/\s?(?P<n>{INT})\s*\(\s*{_PCT}"),
    re.compile(rf"{_PCT}\s*\(\s*(?P<k>{INT})\s?(?:/|of|out of|dari)\s?(?P<n>{INT})\b"),
    re.compile(rf"(?P<k>{INT})\s+(?:out of|dari)\s+(?P<n>{INT})(?:\s+[A-Za-z\-]+){{0,3}}?,?\s+(?:or|atau|yaitu)\s+{_PCT}"),
]


def check_percentages(doc):
    out, seen = [], set()
    for b, t in _blocks(doc):
        for pat in _PCT_FORMS:
            for m in pat.finditer(t):
                k, n, p = to_int(m["k"]), to_int(m["n"]), m["p"]
                if (b.id, m.start("p")) in seen or n == 0:
                    continue
                seen.add((b.id, m.start("p")))
                actual = 100 * k / n
                if k <= n and _round_ok(actual, p):
                    continue
                s, e, _ = sentence_at(b.text, m.start())
                out.append(finding(
                    M, "percentage_mismatch", "major" if abs(actual - float(p)) >= 1 or k > n else "moderate",
                    "deterministic", block=b, start=s, end=e, key=f"{k}/{n}={p}",
                    issue=L(f"{k}/{n} equals {actual:.2f}%, but the text reports {p}%.",
                            f"{k}/{n} sama dengan {actual:.2f}%, tetapi teks menuliskan {p}%."),
                    action=L("Check the numerator, denominator and percentage against the source data.",
                             "Periksa pembilang, penyebut, dan persentase terhadap data sumber."),
                    method=L("Arithmetic recomputation allowing for rounding.",
                             "Hitung ulang aritmetika dengan toleransi pembulatan.")))
    return out


# ------------------------------------------------------------ subgroup totals
_UNIT = r"(?:participants|patients|subjects|students|respondents|samples|images|observations|records|individuals|" \
        r"peserta|pasien|subjek|siswa|mahasiswa|responden|sampel|citra|data|guru|orang)"
_PAIRS = [("male", "female"), ("men", "women"), ("boys", "girls"), ("males", "females"), ("laki-laki", "perempuan"),
          ("pria", "wanita")]


def check_groups(doc):
    out = []
    for b, t in _blocks(doc):
        for s, e, sent in sentences(t):
            total = re.search(rf"(?P<n>{INT})\s+(?:[A-Za-z\-]+\s+){{0,2}}?{_UNIT}\b", sent, re.I)
            if not total:
                continue
            n = to_int(total["n"])
            rest = sent[total.end():]
            parts, label = None, ""
            for a, c in _PAIRS:
                x = re.search(rf"(?P<v>{INT})\s+(?:(?:were|are|was)\s+)?(?:\([^)]*\)\s*)?{a}\b(?!-)", rest, re.I) or \
                    re.search(rf"\b{a}\s*[:=]\s*(?P<v>{INT})", rest, re.I)
                y = re.search(rf"(?P<v>{INT})\s+(?:(?:were|are|was)\s+)?(?:\([^)]*\)\s*)?{c}\b", rest, re.I) or \
                    re.search(rf"\b{c}\s*[:=]\s*(?P<v>{INT})", rest, re.I)
                if x and y:
                    parts, label = [to_int(x["v"]), to_int(y["v"])], f"{a} + {c}"
                    break
            if not parts:
                split = {}
                for name, pat in (("train", r"train(?:ing)?|latih|pelatihan"), ("val", r"validation|validasi"),
                                  ("test", r"test(?:ing)?|uji|pengujian")):
                    x = re.search(rf"(?P<v>{INT})\s+(?:(?:[A-Za-z\-]+\s+){{0,2}}?(?:for|as|untuk|sebagai)\s+(?:the\s+)?(?:data\s+)?)?(?:{pat})\b", rest, re.I) or \
                        re.search(rf"\b(?:{pat})(?:\s+(?:set|data))?\s*(?:\(\s*(?:n\s*=\s*)?|[:=]\s*)(?P<v>{INT})(?!\s*%)", rest, re.I)
                    if x:
                        split[name] = to_int(x["v"])
                if "train" in split and "test" in split and not re.search(r"%|augment|augmentasi|fold", rest, re.I):
                    parts, label = list(split.values()), "data split"
            if parts and sum(parts) != n:
                out.append(finding(
                    M, "subgroup_total", "major", "deterministic", block=b, start=s, end=e, key=f"{n}:{parts}",
                    issue=L(f"Subgroups ({label}: {' + '.join(map(str, parts))} = {sum(parts)}) do not add up to the stated total of {n}.",
                            f"Subkelompok ({label}: {' + '.join(map(str, parts))} = {sum(parts)}) tidak sama dengan total {n} yang disebutkan."),
                    action=L("Reconcile the counts, or explain exclusions, overlap or missing values.",
                             "Cocokkan jumlahnya, atau jelaskan eksklusi, tumpang tindih, atau data hilang."),
                    method=L("Sum of explicitly paired subgroups in one sentence.",
                             "Penjumlahan subkelompok berpasangan dalam satu kalimat.")))
    return out


# ------------------------------------------------------------ sample size across sections
_TOTAL_CUE = re.compile(r"a total of|in total|total of|enrol|recruit|sample (?:of|size)|consist(?:s|ed) of|compris|"
                        r"included|data ?set|sebanyak|total|berjumlah|terdiri|jumlah sampel|participants (?:were|are)|melibatkan|dilibatkan", re.I)


def check_sample_sizes(doc):
    seen: dict[str, list] = {}
    for b, t in _blocks(doc):
        if b.section not in ("abstract", "methods", "results", "conclusion"):
            continue
        for s, e, sent in sentences(t):
            if not _TOTAL_CUE.search(sent) or re.search(r"exclu|remain|after|drop|subset|each|per |masing|tiap|setelah|dikeluarkan", sent, re.I):
                continue
            m = re.search(rf"(?P<n>{INT})\s+(?:[A-Za-z\-]+\s+){{0,2}}?(?P<u>{_UNIT})\b", sent, re.I)
            if m and to_int(m["n"]) >= 10:
                seen.setdefault(m["u"].lower(), []).append((b, s, e, to_int(m["n"])))
    out = []
    for unit, hits in seen.items():
        abstract = [h for h in hits if h[0].section == "abstract"]
        methods = [h for h in hits if h[0].section == "methods"] or [h for h in hits if h[0].section == "results"]
        if not abstract or not methods:
            continue
        a, ref = abstract[0], methods[0]
        if a[3] not in {h[3] for h in methods}:
            out.append(finding(
                M, "sample_size_conflict", "major", "candidate", block=a[0], start=a[1], end=a[2], key=f"{unit}:{a[3]}:{ref[3]}",
                evidence=[evidence(ref[0], ref[1], ref[2])],
                issue=L(f"The abstract reports {a[3]} {unit}, while the {ref[0].section} section reports {ref[3]}.",
                        f"Abstrak menyebut {a[3]} {unit}, sedangkan bagian {ref[0].section} menyebut {ref[3]}."),
                action=L("Confirm both numbers. If they describe different stages or datasets, say so explicitly.",
                         "Pastikan kedua angka. Jika merujuk tahap atau dataset berbeda, nyatakan dengan jelas."),
                method=L("Comparison of total-count statements across sections.",
                         "Perbandingan pernyataan jumlah total antarbagian.")))
    return out


# ------------------------------------------------------------ metrics: abstract vs body/tables
METRICS = {
    "accuracy": r"accuracy|akurasi", "precision": r"precision|presisi", "recall": r"recall|sensitivity|sensitivitas",
    "f1": r"f1[- ]?score|f1|f-measure", "auc": r"(?:roc[- ])?auc|auroc|area under", "rmse": r"rmse|root mean squared? error",
    "mae": r"mae|mean absolute error", "r2": r"r[²2](?![\w])|r-squared|koefisien determinasi",
    "specificity": r"specificity|spesifisitas",
}
_VAL = r"(?P<v>\d+(?:\.\d+)?|\.\d+)(?P<pct>\s?%)?"
_LINK = r"(?:\s+(?:of|was|is|reached|reaching|achieved|sebesar|mencapai|adalah)|\s*[:=]|\s+score\s+of|\s+score)\s*(?:approximately\s+|about\s+)?"


def metric_mentions(text: str):
    """(metric, value_string, is_percent, start, end) for explicit metric-value statements."""
    out = []
    for name, alt in METRICS.items():
        for pat in (rf"(?<![\w-])(?:{alt}){_LINK}{_VAL}(?![\d])",
                    rf"(?<![\w.]){_VAL}\s+(?:classification\s+|overall\s+|test\s+)?(?:{alt})\b",
                    # bare "akurasi 75.6%" or "F1 0.72": only unambiguous values
                    rf"(?<![\w-])(?:{alt})\s+(?P<v>\d+(?:\.\d+)?(?=\s?%)|0\.\d+)(?P<pct>\s?%)?"):
            for m in re.finditer(pat, text, re.I):
                if not any(o[3] <= m.start("v") < o[4] and o[0] == name for o in out):
                    out.append((name, m["v"], bool(m["pct"]), m.start(), m.end()))
    return out


def _numbers_in(text: str):
    return [float(x) for x in re.findall(r"(?<![\w.])\d+(?:\.\d+)?|(?<![\w.\d])\.\d+", text)]


def _supported(value: str, is_pct: bool, pool: list[float]) -> bool:
    for x in pool:
        for cand in (x, x * 100, x / 100):
            scale_ok = cand == x or is_pct or float(value) <= 1 or cand > 1
            if scale_ok and _round_ok(cand, value):
                return True
    return False


def table_metrics(doc):
    """metric -> [(value, block)] from tables whose header row or first column names a metric."""
    out: dict[str, list] = {}
    for b in doc.blocks:
        if b.type != "table" or not b.rows or len(b.rows) < 2:
            continue
        rows = [[normalize_numbers(c, doc.language) for c in r] for r in b.rows]
        for name, alt in METRICS.items():
            pat = rf"(?<![\w-])(?:{alt})"
            for col, head in enumerate(rows[0]):
                if re.search(pat, head, re.I):
                    for r in rows[1:]:
                        if col < len(r):
                            out.setdefault(name, []).extend((v, b) for v in _numbers_in(r[col])[:1])
            for r in rows[1:]:
                if r and re.search(pat, r[0], re.I):
                    for c in r[1:]:
                        out.setdefault(name, []).extend((v, b) for v in _numbers_in(c)[:1])
    return out


def unread_tables(doc) -> list[str]:
    """Table numbers the text mentions but whose content was not extracted."""
    have = {b.label for b in doc.blocks if b.type == "table" and b.label}
    want = {f"Table {n}" for b in doc.blocks if b.type == "paragraph"
            for n in re.findall(r"\b(?:Table|Tabel)\s+(\d+)", b.text)}
    return sorted(want - have, key=lambda s: int(s.split()[1]))


def check_abstract(doc):
    """Every metric / percentage / decimal in the abstract should be traceable to the body."""
    body, tables = [], []
    for b in doc.blocks:
        if b.section in ("abstract", "references", "keywords", "front"):
            continue
        nums = _numbers_in(normalize_numbers(b.text, doc.language))
        body += nums
        if b.type == "table":
            tables += nums
    if len(body) < 3:
        return []
    out = []
    unread = unread_tables(doc)
    pending = []  # untraced values that may simply sit in a table we could not read
    tm = table_metrics(doc)
    for b, t in _blocks(doc):
        if b.section != "abstract":
            continue
        flagged = []
        for name, v, pct, s, e in metric_mentions(t):
            values = tm.get(name, [])
            if values and not _supported(v, pct, [x for x, _ in values]):
                near = sorted(values, key=lambda x: abs(x[0] - float(v) / (100 if pct and x[0] <= 1 else 1)))[0]
                a, z, _ = sentence_at(b.text, s)
                flagged.append((s, e))
                out.append(finding(
                    M, "abstract_metric_table", "major", "candidate", block=b, start=a, end=z, key=f"{name}:{v}",
                    evidence=[evidence(near[1])],
                    issue=L(f"The abstract reports {name} = {v}{'%' if pct else ''}, but no table column or row for {name} contains it (closest: {near[0]:g}).",
                            f"Abstrak melaporkan {name} = {v}{'%' if pct else ''}, tetapi tidak ada kolom/baris {name} di tabel yang memuatnya (terdekat: {near[0]:g})."),
                    action=L("Verify the abstract value against the results tables, or state which dataset or setting it refers to.",
                             "Verifikasi nilai abstrak terhadap tabel hasil, atau nyatakan dataset/pengaturan yang dirujuk."),
                    method=L("Abstract metric matched against table columns/rows of the same metric.",
                             "Metrik abstrak dicocokkan dengan kolom/baris tabel untuk metrik yang sama.")))
        for m in re.finditer(r"(?<![\w.])(\d+\.\d+)(\s?%)?|(?<![\w.])(\d{1,3})(\s?%)", t):
            v, pct = (m[1] or m[3]), bool(m[2] or m[4])
            if any(s <= m.start() < e for s, e in flagged) or _supported(v, pct, body):
                continue
            if re.search(r"(p|α|alpha)\s*[<>=≤≥]\s*$", t[:m.start()]):
                continue
            a, z, _ = sentence_at(b.text, m.start())
            if unread:
                pending.append((b, a, z, f"{v}{'%' if pct else ''}"))
                continue
            out.append(finding(
                M, "abstract_number_untraced", "moderate", "candidate", block=b, start=a, end=z, key=f"{v}{pct}",
                issue=L(f"The abstract value {v}{'%' if pct else ''} was not found anywhere in the body or tables.",
                        f"Nilai {v}{'%' if pct else ''} di abstrak tidak ditemukan di isi maupun tabel naskah."),
                action=L("Report the value in the results, or correct the abstract. Derived values should be shown in the body.",
                         "Laporkan nilai tersebut di bagian hasil, atau perbaiki abstrak. Nilai turunan sebaiknya ditampilkan di isi."),
                method=L("Every abstract percentage/decimal searched in body text and extracted tables.",
                         "Setiap persentase/desimal abstrak dicari di teks isi dan tabel yang terekstrak.")))
    if pending:
        b, a, z, _ = pending[0]
        values = ", ".join(dict.fromkeys(p[3] for p in pending))
        tables = ", ".join(unread)
        out.append(finding(
            M, "abstract_number_unverified", "minor", "needs_review", block=b, start=a, end=z, key=values,
            issue=L(f"These abstract values were not found in the body text: {values}. {tables} could not be read from the file, so they may be there.",
                    f"Nilai abstrak berikut tidak ditemukan di teks isi: {values}. {tables} tidak dapat dibaca dari berkas, jadi mungkin ada di sana."),
            action=L("Check these values against the tables by hand, or upload the DOCX or LaTeX source.",
                     "Periksa nilai tersebut di tabel secara manual, atau unggah sumber DOCX/LaTeX."),
            method=L("Abstract percentages/decimals searched in body text; referenced tables were not extracted.",
                     "Persentase/desimal abstrak dicari di teks isi; tabel yang dirujuk tidak terekstrak.")))
    return out


def check_table_references(doc):
    """'Table 2 ... accuracy of 95.2%' must be found in Table 2."""
    tables = {b.label: b for b in doc.blocks if b.type == "table" and b.label}
    out = []
    for b, t in _blocks(doc):
        if b.type != "paragraph":
            continue
        for s, e, sent in sentences(t):
            refs = set(re.findall(r"\b(?:Table|Tabel)\s+(\d+)", sent))
            if len(refs) != 1 or f"Table {next(iter(refs))}" not in tables:
                continue
            tbl = tables[f"Table {next(iter(refs))}"]
            pool = _numbers_in(normalize_numbers(tbl.text, doc.language))
            for name, v, pct, ms, _ in metric_mentions(sent):
                if pool and "." in v and not _supported(v, pct, pool):
                    out.append(finding(
                        M, "table_reference_mismatch", "major", "candidate", block=b, start=s, end=e,
                        key=f"{tbl.label}:{name}:{v}", evidence=[evidence(tbl)],
                        issue=L(f"The sentence cites {tbl.label} for {name} = {v}, but that value is not in the extracted table.",
                                f"Kalimat merujuk {tbl.label} untuk {name} = {v}, tetapi nilai itu tidak ada di tabel terekstrak."),
                        action=L("Compare the sentence with the table.", "Bandingkan kalimat dengan tabel."),
                        method=L("Lookup of the sentence value inside the referenced table.",
                                 "Pencarian nilai kalimat di dalam tabel yang dirujuk.")))
    return out


def check_table_totals(doc):
    out = []
    for b in doc.blocks:
        if b.type != "table" or not b.rows or len(b.rows) < 4:
            continue
        rows = [[normalize_numbers(c, doc.language) for c in r] for r in b.rows]
        last = rows[-1]
        if not last or not re.match(r"\s*(total|jumlah)\b", last[0], re.I):
            continue
        for col in range(1, len(last)):
            vals = [re.match(rf"\s*({INT})\s*(?:\(.*\))?\s*$", r[col]) if col < len(r) else None for r in rows[1:]]
            if len(vals) < 3 or not all(vals):
                continue
            nums = [to_int(v[1]) for v in vals]
            if sum(nums[:-1]) != nums[-1]:
                out.append(finding(
                    M, "table_total", "major", "deterministic", block=b, key=f"{b.label}:{col}:{nums}",
                    issue=L(f"Column “{b.rows[0][col] if col < len(b.rows[0]) else col}” sums to {sum(nums[:-1])}, but the total row says {nums[-1]}.",
                            f"Kolom “{b.rows[0][col] if col < len(b.rows[0]) else col}” berjumlah {sum(nums[:-1])}, tetapi baris total menulis {nums[-1]}."),
                    action=L("Correct the cells or the total; note overlapping categories if intended.",
                             "Perbaiki sel atau total; beri catatan jika kategori memang tumpang tindih."),
                    method=L("Column summation against the total row.", "Penjumlahan kolom terhadap baris total.")))
    return out


_CI = re.compile(
    r"(?P<est>-?\d+(?:\.\d+)?)\s*[,;]?\s*[\(\[]?\s*9[059]\s?%\s*(?:CI|confidence interval|interval kepercayaan|IK)\s*[:=,]?\s*[\(\[]?\s*"
    r"(?P<lo>-?\d+(?:\.\d+)?)\s*(?:,|;|to|–|—|-|hingga|sampai)\s*(?P<hi>-?\d+(?:\.\d+)?)", re.I)


def check_intervals(doc):
    out = []
    for b, t in _blocks(doc):
        for m in _CI.finditer(t):
            est, lo, hi = float(m["est"]), float(m["lo"]), float(m["hi"])
            if lo <= est <= hi:
                continue
            s, e, _ = sentence_at(b.text, m.start())
            out.append(finding(
                M, "ci_excludes_estimate", "major", "deterministic", block=b, start=s, end=e, key=m.group(0),
                issue=L(f"The estimate {est:g} is not inside its reported confidence interval [{lo:g}, {hi:g}].",
                        f"Estimasi {est:g} berada di luar interval kepercayaan yang dilaporkan [{lo:g}, {hi:g}]."),
                action=L("Re-check the estimate and both interval bounds (including signs).",
                         "Periksa ulang estimasi dan kedua batas interval (termasuk tanda)."),
                method=L("Bound check: lower ≤ estimate ≤ upper.", "Cek batas: bawah ≤ estimasi ≤ atas.")))
    return out


def check_f1(doc):
    out = []
    for b, t in _blocks(doc):
        for s, e, sent in sentences(t):
            found = {}
            for name, v, pct, *_ in metric_mentions(sent):
                if name in ("precision", "recall", "f1"):
                    found.setdefault(name, []).append(float(v) / 100 if pct or float(v) > 1 else float(v))
            if len(found) == 3 and all(len(v) == 1 for v in found.values()):
                p, r, f = found["precision"][0], found["recall"][0], found["f1"][0]
                if p + r and abs(2 * p * r / (p + r) - f) > 0.01:
                    out.append(finding(
                        M, "f1_inconsistent", "moderate", "candidate", block=b, start=s, end=e, key=f"{p}:{r}:{f}",
                        issue=L(f"F1 from precision {p:.3f} and recall {r:.3f} is {2 * p * r / (p + r):.3f}, not {f:.3f}.",
                                f"F1 dari presisi {p:.3f} dan recall {r:.3f} adalah {2 * p * r / (p + r):.3f}, bukan {f:.3f}."),
                        action=L("Check the values. If they are macro/weighted averages, state the averaging method.",
                                 "Periksa nilai. Jika berupa rata-rata macro/weighted, nyatakan metode perataannya."),
                        method=L("Harmonic-mean identity; averaging across classes can legitimately break it.",
                                 "Identitas rata-rata harmonik; perataan antarkelas bisa sah membuatnya berbeda.")))
    return out


def run(doc: Document):
    return (check_percentages(doc) + check_groups(doc) + check_sample_sizes(doc) + check_abstract(doc)
            + check_table_references(doc) + check_table_totals(doc) + check_intervals(doc) + check_f1(doc))
