"""Synthetic benchmark with known ground truth for the offline numerical, statistical and citation rules.

    python benchmarks/synthetic.py [--n 200] [--seed 7] [--write DIR] [--report FILE]

Documents are generated, never real research. The generator was written by the same author as the rules,
so results are an optimistic upper bound and say nothing about performance on real manuscripts.
"""
import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from prism.engine import run_audit  # noqa: E402
from prism.parsing import parse  # noqa: E402

RULES = ["percentage_mismatch", "sample_size_conflict", "subgroup_total", "p_value_mismatch", "ci_excludes_estimate",
         "table_total", "f1_inconsistent", "citation_without_entry", "uncited_reference", "abstract_metric_table"]


def make(rng: random.Random, lang: str, errors: set[str]) -> str:
    ID = lang == "id"
    dec = (lambda s: s.replace(".", ",")) if ID else (lambda s: s)
    n = rng.randrange(120, 3000, 2)
    female = rng.randrange(n // 4, 3 * n // 4)
    male = n - female - (rng.randrange(3, 30) if "subgroup_total" in errors else 0)
    drop = rng.randrange(10, n // 2)
    pct = 100 * drop / n
    if "percentage_mismatch" in errors:
        pct = abs(pct + rng.choice([-1, 1]) * rng.uniform(0.6, 8))
        if abs(pct - 100 * drop / n) < 0.6:
            pct += 2
    abs_n = n - rng.randrange(5, 60) if "sample_size_conflict" in errors else n
    acc = round(rng.uniform(70, 95), 1)
    abs_acc = round(acc + rng.uniform(1.2, 4), 1) if "abstract_metric_table" in errors else acc
    base = round(acc - rng.uniform(2, 8), 1)
    df = rng.randrange(20, 300)
    t = round(rng.uniform(0.3, 3.5), 2)
    p = float(2 * stats.t.sf(t, df))
    if "p_value_mismatch" in errors:
        p = p + 0.2 if p < 0.5 else p - 0.2
    p_str = "< .001" if p < 0.001 else "= " + f"{p:.3f}"[1:]
    lo = round(rng.uniform(0.1, 1.0), 2)
    hi = round(lo + rng.uniform(0.3, 1.2), 2)
    est = round(hi + rng.uniform(0.1, 0.6), 2) if "ci_excludes_estimate" in errors else round((lo + hi) / 2, 2)
    a, b = rng.randrange(20, 300), rng.randrange(20, 300)
    total = a + b + (rng.randrange(2, 20) if "table_total" in errors else 0)
    pr, rc = round(rng.uniform(0.6, 0.95), 2), round(rng.uniform(0.6, 0.95), 2)
    f1 = 2 * pr * rc / (pr + rc) + (rng.choice([-1, 1]) * rng.uniform(0.04, 0.1) if "f1_inconsistent" in errors else 0)
    cites = [1, 2, 3]
    if "uncited_reference" in errors:
        cites.remove(rng.choice(cites))
    if "citation_without_entry" in errors:
        cites.append(rng.randrange(4, 9))
    cite = " ".join(f"[{c}]" for c in cites)
    refs = "\n".join(f"[{i}] {who} ({yr}). {title}. Fictional Journal, {i}(1), 1-9." for i, who, yr, title in
                     [(1, "Ananta, R.", 2019, "Invented study of attendance"), (2, "Brook, L.", 2020, "Imaginary analysis of retention"),
                      (3, "Citra, D.", 2021, "Hypothetical model of engagement")])
    pc, ps, es, los, his, f1s = (dec(x) for x in (f"{pct:.1f}", p_str, f"{est:.2f}", f"{lo:.2f}", f"{hi:.2f}", f"{f1:.2f}"))
    ts, prs, rcs, accs, abss, bases = (dec(x) for x in (f"{t:.2f}", f"{pr:.2f}", f"{rc:.2f}", str(acc), str(abs_acc), str(base)))
    if ID:
        sample = rng.choice([f"Penelitian ini melibatkan sebanyak {abs_n} siswa.", f"Data diperoleh dari total {abs_n} siswa."])
        methods = rng.choice([f"Sampel terdiri atas total {n} siswa, yaitu {female} perempuan dan {male} laki-laki.",
                              f"Sebanyak {n} siswa dilibatkan, dengan {female} perempuan dan {male} laki-laki."])
        dropped = rng.choice([f"Sebanyak {drop} dari {n} siswa ({pc}%) berhenti sekolah.", f"Kelompok yang berhenti berjumlah {drop}/{n} ({pc}%) dari seluruh data."])
        heads = ("Abstrak", "Pendahuluan", "Metode", "Hasil", "Daftar Pustaka")
        intro = f"Penelitian terdahulu membahas masalah ini dengan berbagai cara {cite}."
        abstract = f"{sample} Model yang diusulkan mencapai akurasi {abss}% pada data uji."
        results = (f"{dropped} Akurasi model adalah {accs}% sebagaimana Tabel 1. Perbedaan antar kelompok diuji, t({df}) = {ts}, p {ps}. "
                   f"Rasio odds yang diperoleh adalah OR = {es} (95% CI: {los}-{his}). Presisi {prs}, recall {rcs}, dan F1 {f1s} pada kelas positif.")
    else:
        sample = rng.choice([f"We used a total of {abs_n} students.", f"The study included {abs_n} students.", f"Data from {abs_n} students were analysed."])
        methods = rng.choice([f"We included a total of {n} students, of whom {female} female and {male} male students.",
                              f"The sample comprised {n} students ({female} female and {male} male).",
                              f"Participants were {n} students; {female} were female and {male} were male."])
        dropped = rng.choice([f"Of these, {drop} of {n} ({pc}%) dropped out.", f"Dropout was observed in {drop}/{n} ({pc}%) cases.",
                              f"In total, {pc}% ({drop}/{n}) left school."])
        heads = ("Abstract", "Introduction", "Methods", "Results", "References")
        intro = f"Earlier studies addressed this problem in several ways {cite}."
        abstract = f"{sample} The proposed model achieved an accuracy of {abss}% on the test data."
        results = (f"{dropped} The model accuracy was {accs}% as shown in Table 1. The groups differed, t({df}) = {ts}, p {ps}. "
                   f"The odds ratio was OR = {es} (95% CI: {los}-{his}). Precision was {prs}, recall was {rcs} and F1 was {f1s} for the positive class.")
    caption = "Tabel" if ID else "Table"
    table2 = f"{caption} 2. Counts.\n\n| Group | n |\n|---|---|\n| A | {a} |\n| B | {b} |\n| Total | {total} |"
    table1 = f"{caption} 1. Performance.\n\n| Model | Accuracy |\n|---|---|\n| Baseline | {bases} |\n| Proposed | {accs} |"
    mention = f"Tabel 2 memuat jumlah kelompok." if ID else "Table 2 lists the group counts."
    return "\n\n".join(["# A generated fictional manuscript", heads[0], abstract, heads[1], intro, heads[2], methods, heads[3],
                        results, table1, mention, table2, heads[4], refs]) + "\n"


def evaluate(n: int, seed: int, write: Path | None = None) -> dict:
    rng = random.Random(seed)
    counts = defaultdict(lambda: defaultdict(int))
    clean_docs = clean_alarms = 0
    examples = []
    for i in range(n):
        lang = "id" if i % 4 == 3 else "en"
        errors = set() if i % 3 == 0 else set(rng.sample(RULES, rng.randint(1, 3)))
        text = make(rng, lang, errors)
        if write:
            (write / f"doc{i:04d}.md").write_text(text)
            (write / f"doc{i:04d}.json").write_text(json.dumps({"lang": lang, "errors": sorted(errors)}))
        found = {f["rule"] for f in run_audit(parse("d.md", text.encode()), {"profile": "quantitative"})["findings"]} & set(RULES)
        if not errors:
            clean_docs += 1
            clean_alarms += bool(found)
        for rule in RULES:
            key = "tp" if rule in errors and rule in found else "fn" if rule in errors else "fp" if rule in found else "tn"
            counts[rule][key] += 1
            counts[f"lang:{lang}"][key] += 1
            counts["overall"][key] += 1
            if key in ("fp", "fn") and len(examples) < 20:
                examples.append({"doc": i, "lang": lang, "rule": rule, "kind": key})

    def metrics(c):
        precision = c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else None
        recall = c["tp"] / (c["tp"] + c["fn"]) if c["tp"] + c["fn"] else None
        f1 = 2 * precision * recall / (precision + recall) if precision and recall else None
        return {**{k: c[k] for k in ("tp", "fp", "fn")}, "precision": precision, "recall": recall, "f1": f1}

    return {"documents": n, "seed": seed, "clean_documents": clean_docs, "clean_documents_with_alarm": clean_alarms,
            "rules": {k: metrics(v) for k, v in counts.items()}, "error_examples": examples}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--write", type=Path)
    ap.add_argument("--report", type=Path)
    a = ap.parse_args()
    if a.write:
        a.write.mkdir(parents=True, exist_ok=True)
    result = evaluate(a.n, a.seed, a.write)
    print(json.dumps(result, indent=1))
    if a.report:
        a.report.write_text(json.dumps(result, indent=1) + "\n")
