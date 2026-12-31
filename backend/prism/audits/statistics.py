"""Statistical Prism: recompute p-values only where the reported information allows it."""
from __future__ import annotations

import math
import re

from scipy import stats

from ..schema import Document, L, evidence, finding
from ..textutil import decimals, normalize_numbers, sentence_at, sentences

M = "statistics"
_P = r"(?:[,;]\s*|\s+)(?:and\s+|dan\s+)?p(?:[- ]?value|[- ]?val)?\s*(?P<rel><=|>=|[<>=≤≥])\s*(?P<p>(?:0?\.\d+|[01](?:\.0+)?)(?:\s*[×x]\s*10\^?-\d+|[eE]-\d+)?)"
_NS = r"(?:[,;]\s*(?P<ns>n\.?s\.?))"
_V = r"(?P<v>-?\s?(?:\d+(?:\.\d+)?|\.\d+))"
_TESTS = {
    "t": re.compile(rf"(?<![A-Za-z])t\s*\(\s*(?P<df1>\d+(?:\.\d+)?)\s*\)\s*=\s*{_V}(?:{_P}|{_NS})"),
    "F": re.compile(rf"(?<![A-Za-z])F\s*\(\s*(?P<df1>\d+(?:\.\d+)?)\s*,\s*(?P<df2>\d+(?:\.\d+)?)\s*\)\s*=\s*{_V}(?:{_P}|{_NS})"),
    "chi2": re.compile(rf"(?:χ\s?[²2]|[Cc]hi[- ]?[Ss]quare[d]?|X²)\s*\(\s*(?P<df1>\d+)\s*(?:,\s*[Nn]\s*=\s*[\d,]+\s*)?\)\s*=\s*{_V}(?:{_P}|{_NS})"),
    "r": re.compile(rf"(?<![A-Za-z])r\s*\(\s*(?P<df1>\d+)\s*\)\s*=\s*{_V}(?:{_P}|{_NS})"),
    "z": re.compile(rf"(?<![A-Za-z])[zZ]\s*=\s*{_V}(?:{_P}|{_NS})"),
}


def p_value(test: str, v: float, df1: float = 0, df2: float = 0) -> float:
    if test == "t":
        return float(2 * stats.t.sf(abs(v), df1))
    if test == "F":
        return float(stats.f.sf(v, df1, df2))
    if test == "chi2":
        return float(stats.chi2.sf(v, df1))
    if test == "z":
        return float(2 * stats.norm.sf(abs(v)))
    if test == "r":
        if abs(v) >= 1:
            return 0.0
        return float(2 * stats.t.sf(abs(v) * math.sqrt(df1 / (1 - v * v)), df1))
    raise ValueError(test)


def _parse_p(s: str) -> tuple[float, int]:
    s = s.replace(" ", "")
    sci = re.match(r"([\d.]+)(?:[×x]10\^?|[eE])(-\d+)$", s)
    if sci:
        return float(sci[1]) * 10 ** int(sci[2]), 12
    return float(s), decimals(s)


def evaluate(test: str, value: str, rel: str, p_str: str, df1: float = 0, df2: float = 0) -> dict:
    """Compare a reported p with the range implied by the rounded test statistic."""
    value = value.replace(" ", "")
    v, half = float(value), 0.5 * 10 ** -decimals(value)
    mags = [max(abs(v) - half, 0), abs(v), abs(v) + half]
    if test == "F" or test == "chi2":
        mags = [max(v - half, 0), v, v + half]
    ps = [p_value(test, m, df1, df2) for m in mags]
    lo, mid, hi = min(ps), ps[1], max(ps)
    p, d = _parse_p(p_str)
    rel = {"≤": "<=", "≥": ">="}.get(rel, rel)

    def consistent(lo_, hi_):
        tol = 0.5 * 10 ** -d
        if rel == "=":
            if d >= 12:
                return lo_ * 0.9 <= p <= hi_ * 1.1
            return lo_ - tol - 1e-12 <= p <= hi_ + tol + 1e-12
        if rel in ("<", "<="):
            return lo_ < p or (rel == "<=" and lo_ <= p)
        return hi_ > p or (rel == ">=" and hi_ >= p)

    two = consistent(lo, hi)
    one_tailed = (not two) and test in ("t", "r", "z") and consistent(lo / 2, hi / 2)
    reported_sig = (p < 0.05 or (p == 0.05 and rel in ("<", "<="))) if rel in ("<", "<=", "=") else False
    if rel in (">", ">="):
        reported_sig = False
    decision_known = rel == "=" or (rel in ("<", "<=") and p <= 0.05) or (rel in (">", ">=") and p >= 0.05)
    flips = decision_known and reported_sig != (mid < 0.05) and not (lo < 0.05 <= hi)
    return {"computed": mid, "low": lo, "high": hi, "consistent": two, "one_tailed": one_tailed,
            "decision_error": (not two) and flips}


def _fmt(p: float) -> str:
    return f"{p:.3g}" if p >= 0.0001 else f"{p:.2e}"


def run(doc: Document):
    out, checks = [], []
    all_text = []
    n_p = 0
    for b in doc.blocks:
        if b.section == "references":
            continue
        t = normalize_numbers(b.text, doc.language)
        all_text.append(t)
        n_p += len(re.findall(r"(?<![A-Za-z])p(?:[- ]?value)?\s*(?:<=|>=|[<>=≤≥])\s*0?\.\d", t))
        covered = []
        for test, pat in _TESTS.items():
            for m in pat.finditer(t):
                g = m.groupdict()
                df1, df2 = float(g.get("df1") or 0), float(g.get("df2") or 0)
                rel, p_str = (g["rel"], g["p"]) if g["p"] else (">", "0.05")
                value = g["v"].replace(" ", "")
                if (test == "r" and abs(float(value)) > 1) or (test != "z" and df1 <= 0):
                    continue
                res = evaluate(test, value, rel, p_str, df1, df2)
                covered.append(m.span())
                shown = f"{g['rel']} {g['p']}" if g["p"] else "n.s."
                checks.append({"block_id": b.id, "page": b.page, "test": test, "statistic": value,
                               "df": [x for x in (df1, df2) if x], "reported_p": shown,
                               "computed_p": res["computed"], "consistent": res["consistent"],
                               "quote": b.text[m.start():m.end()]})
                if res["consistent"]:
                    continue
                s, e, sent = sentence_at(b.text, m.start())
                one_declared = res["one_tailed"] and re.search(r"one[- ](tailed|sided)|satu arah", doc.body_text(), re.I)
                if one_declared:
                    continue
                sev = "critical" if res["decision_error"] and not res["one_tailed"] else "major" if res["decision_error"] else "moderate"
                extra_en = " It matches a one-tailed test, which is not declared." if res["one_tailed"] else ""
                extra_id = " Nilai ini cocok dengan uji satu arah yang tidak dinyatakan." if res["one_tailed"] else ""
                flip_en = " The significance conclusion at α = .05 changes." if res["decision_error"] else ""
                flip_id = " Kesimpulan signifikansi pada α = 0,05 berubah." if res["decision_error"] else ""
                out.append(finding(
                    M, "p_value_mismatch", sev, "computed", block=b, start=s, end=e, key=b.text[m.start():m.end()],
                    evidence=[{"kind": "computation", "note": L(
                        f"{test} = {value}, df = {[int(x) if x == int(x) else x for x in (df1, df2) if x]} → two-tailed p = {_fmt(res['computed'])} (range {_fmt(res['low'])}–{_fmt(res['high'])} given rounding)",
                        f"{test} = {value}, df = {[int(x) if x == int(x) else x for x in (df1, df2) if x]} → p dua arah = {_fmt(res['computed'])} (rentang {_fmt(res['low'])}–{_fmt(res['high'])} akibat pembulatan)")}],
                    issue=L(f"Reported p {shown} does not match the recomputed p = {_fmt(res['computed'])}.{extra_en}{flip_en}",
                            f"p {shown} yang dilaporkan tidak cocok dengan hitung ulang p = {_fmt(res['computed'])}.{extra_id}{flip_id}"),
                    action=L("Re-run the analysis and check the statistic, degrees of freedom and p-value. Declare any correction or one-tailed test.",
                             "Jalankan ulang analisis; periksa statistik uji, derajat bebas, dan nilai p. Nyatakan koreksi atau uji satu arah bila ada."),
                    method=L("p recomputed with SciPy from the reported statistic and degrees of freedom.",
                             "p dihitung ulang dengan SciPy dari statistik uji dan derajat bebas yang dilaporkan.")))

        def flag(m, rule, sev, ver, issue, action, method):
            s, e, _ = sentence_at(b.text, m.start())
            out.append(finding(M, rule, sev, ver, block=b, start=s, end=e, key=b.text[s:e] + m.group(0),
                               issue=issue, action=action, method=method))

        rng = L("Range check.", "Cek rentang nilai.")
        fix = L("Correct the value.", "Perbaiki nilainya.")
        for m in re.finditer(r"(?<![A-Za-z])p\s*(=|<)\s*0?\.0+(?![\d])", t):
            flag(m, "p_zero", "minor", "deterministic",
                 L("A p-value cannot be exactly zero (or below zero).", "Nilai p tidak mungkin persis nol (atau di bawah nol)."),
                 L("Report it as p < .001.", "Tuliskan sebagai p < 0,001."), rng)
        for m in re.finditer(r"(?<![A-Za-z])p\s*=\s*([1-9]\d*(?:\.\d+)?)(?![\d])", t):
            if float(m[1]) > 1:
                flag(m, "p_impossible", "major", "deterministic",
                     L(f"p = {m[1]} is outside 0–1.", f"p = {m[1]} di luar rentang 0–1."), fix, rng)
        for m in re.finditer(r"(?:(?<![\w])R[²2]|\bAUC|\bAUROC|Cronbach['’]?s?\s+(?:alpha|α))\s*(?:=|of|was|sebesar)\s*([1-9]\d*\.\d+)", t):
            if 1 < float(m[1]) <= 10:
                flag(m, "bounded_metric", "major", "candidate",
                     L(f"{m.group(0)} exceeds 1.", f"{m.group(0)} melebihi 1."),
                     L("Check the value and its scale.", "Periksa nilai dan skalanya."), rng)
        for m in re.finditer(r"(?:\bSD|standard deviation|simpangan baku)\s*(?:=|of|sebesar)\s*-\d", t, re.I):
            flag(m, "negative_sd", "major", "deterministic",
                 L("A standard deviation cannot be negative.", "Simpangan baku tidak mungkin negatif."), fix, rng)
        for m in re.finditer(r"(marginally significant|trend(?:ed|ing)? (?:toward|towards)s? (?:statistical )?significance|approach(?:ed|ing) significance|cenderung signifikan|hampir signifikan)", t, re.I):
            flag(m, "marginal_significance", "minor", "candidate",
                 L("“Marginal” or “trending” significance wording overstates a non-significant result.",
                   "Frasa signifikansi “marginal/cenderung” melebih-lebihkan hasil yang tidak signifikan."),
                 L("Report the estimate with its interval and avoid implying significance.",
                   "Laporkan estimasi beserta intervalnya tanpa menyiratkan signifikan."),
                 L("Phrase detection.", "Deteksi frasa."))
        for m in re.finditer(r"\b(?:OR|HR|RR|odds ratio|hazard ratio|risk ratio)\s*(?:=|of|:)?\s*(\d+\.\d+)\s*[,;]?\s*[\(\[]?\s*95\s?%\s*CI\s*[:=,]?\s*[\(\[]?\s*(\d+\.\d+)\s*(?:,|;|to|–|-)\s*(\d+\.\d+)[\)\]]?\s*[,;]\s*p\s*([<>=])\s*(0?\.\d+)", t, re.I):
            lo, hi, rel, p = float(m[2]), float(m[3]), m[4], float(m[5])
            excl = lo > 1 or hi < 1
            sig = (rel == "<" and p <= 0.05) or (rel == "=" and p < 0.05)
            nonsig = (rel == ">" and p >= 0.05) or (rel == "=" and p > 0.05)
            if (excl and nonsig) or (not excl and sig and not (lo == 1 or hi == 1)):
                flag(m, "ci_p_conflict", "major", "candidate",
                     L("The 95% CI of this ratio and its p-value point to different significance conclusions.",
                       "IK 95% rasio ini dan nilai p mengarah ke kesimpulan signifikansi yang berbeda."),
                     L("Check both, and state if they come from different methods or adjustments.",
                       "Periksa keduanya; jelaskan jika berasal dari metode atau penyesuaian berbeda."),
                     L("Ratio CI compared against the null value 1.", "IK rasio dibandingkan dengan nilai nol 1."))

    text = "\n".join(all_text)
    first = next((b for b in doc.blocks if re.search(r"(?<![A-Za-z])p\s*[<>=≤≥]\s*0?\.\d", normalize_numbers(b.text, doc.language)) and b.section != "references"), None)
    tests_named = re.search(r"\bt[- ]tests?\b|ANOVA|uji[- ]t\b", text, re.I)

    def absent(pattern):
        return not re.search(pattern, text, re.I)

    def report(rule, sev, issue, action, searched):
        out.append(finding(M, rule, sev, "candidate", block=first, key=rule, issue=issue, action=action,
                           method=L(f"Whole-manuscript search for: {searched}.", f"Pencarian di seluruh naskah untuk: {searched}.")))

    if n_p and absent(r"effect size|cohen|η²|eta[- ]squared|odds ratio|hazard ratio|risk ratio|hedges|cliff|cram[eé]r|ukuran efek|R²|R2\b|β\s*=|\br\s*(\(\d+\))?\s*="):
        report("no_effect_size", "moderate",
               L("p-values are reported but no effect size was identified.", "Nilai p dilaporkan tetapi ukuran efek tidak teridentifikasi."),
               L("Report an effect size with uncertainty for each main comparison.", "Laporkan ukuran efek beserta ketidakpastiannya untuk tiap perbandingan utama."),
               "effect size, Cohen's d, η², OR/HR/RR, R², β")
    if n_p >= 5 and absent(r"bonferroni|holm\b|false discovery|benjamini|tukey|sidak|scheff|multiple (comparison|testing)|koreksi|perbandingan berganda"):
        report("no_multiplicity", "moderate",
               L(f"{n_p} p-values are reported without an identified multiple-comparison strategy.", f"{n_p} nilai p dilaporkan tanpa strategi perbandingan berganda yang teridentifikasi."),
               L("State the correction used, or justify why none is needed.", "Sebutkan koreksi yang dipakai, atau jelaskan mengapa tidak perlu."),
               "Bonferroni, Holm, Tukey, FDR, multiple comparisons")
    if tests_named and absent(r"normality|normally distributed|shapiro|kolmogorov|levene|homogeneity|assumption|normalitas|homogenitas|asumsi|non-?parametric"):
        report("no_assumptions", "info",
               L("Parametric tests are used but no assumption checks were identified.", "Uji parametrik digunakan tetapi pemeriksaan asumsi tidak teridentifikasi."),
               L("Describe how normality, variance homogeneity and independence were assessed.", "Jelaskan pemeriksaan normalitas, homogenitas varians, dan independensi."),
               "normality, Shapiro, Levene, assumption")
    unverifiable = max(0, n_p - sum(1 for c in checks if c["reported_p"] != "n.s."))
    if unverifiable:
        out.append(finding(M, "p_unverifiable", "info", "insufficient", key="p_unverifiable",
                           issue=L(f"{unverifiable} p-value(s) could not be independently recomputed (no complete statistic and degrees of freedom next to them).",
                                   f"{unverifiable} nilai p tidak dapat dihitung ulang (statistik uji dan derajat bebas lengkap tidak ada di dekatnya)."),
                           action=L("Consider reporting the test statistic and degrees of freedom with every p-value.",
                                    "Pertimbangkan melaporkan statistik uji dan derajat bebas pada setiap nilai p."),
                           method=L("Count of p-values without a recognised test report.", "Hitungan nilai p tanpa laporan uji yang dikenali.")))
    return out, checks
