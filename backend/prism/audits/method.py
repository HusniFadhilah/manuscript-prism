"""Method Inspector, ML research audit and Conclusion Guard.

These are reporting-presence and wording heuristics. Every result is a candidate concern:
a missing phrase does not prove the procedure was not done."""
from __future__ import annotations

import re

from ..schema import Document, L, evidence, finding
from ..textutil import sentences

M = "method"

# key, label, cue regex, severity, profiles (None = all empirical)
_EMP = None
CHECKS = [
    ("design", L("research design", "desain penelitian"), r"(study|research|experimental) design|cross[- ]sectional|cohort|case[- ]control|quasi[- ]experiment|randomi[sz]ed|case study|phenomenolog|grounded theory|ethnograph|desain penelitian|jenis penelitian|pre-?test|survey|benchmark|experiments? (were|was) conducted", "moderate", _EMP),
    ("sampling", L("sampling procedure", "prosedur pengambilan sampel"), r"sampl(ing|ed) (method|technique|procedure|strategy)|randomly (selected|sampled|assigned)|purposive|convenience sampl|stratified|recruit|teknik (pengambilan )?sampel|sampling|secara acak", "major", {"quantitative", "qualitative", "mixed", "experimental"}),
    ("criteria", L("inclusion/exclusion criteria", "kriteria inklusi/eksklusi"), r"(inclusion|exclusion|eligibility|selection) criteria|were (included|excluded) if|kriteria (inklusi|eksklusi|pemilihan)", "moderate", {"quantitative", "mixed", "experimental"}),
    ("sample_size", L("sample-size justification", "justifikasi ukuran sampel"), r"power (analysis|calculation)|sample size (was )?(determined|calculated|justif|estimat)|g\*?power|saturation|slovin|lemeshow|perhitungan (besar|jumlah) sampel|kejenuhan", "moderate", {"quantitative", "qualitative", "mixed", "experimental"}),
    ("measurement", L("measurement validity and reliability", "validitas dan reliabilitas pengukuran"), r"reliabilit|validity|validat(ed|ion) (instrument|questionnaire|scale)|cronbach|inter-?rater|kappa|validitas|reliabilitas", "major", {"quantitative", "mixed"}),
    ("missing", L("missing-data handling", "penanganan data hilang"), r"missing (data|values?)|imputation|complete[- ]case|no missing|data hilang|imputasi", "moderate", {"quantitative", "mixed", "machine_learning"}),
    ("control", L("control or comparison condition", "kondisi kontrol atau pembanding"), r"control (group|condition|sample)|baseline|placebo|compared (with|to|against)|kelompok kontrol|pembanding", "major", {"experimental", "engineering"}),
    ("replication", L("replication or repeated runs", "replikasi atau pengulangan"), r"replicat|repeated|triplicate|independent (runs|experiments)|n\s*=\s*\d+ (runs|trials)|diulang|pengulangan|ulangan", "moderate", {"experimental", "engineering"}),
    ("randomization", L("randomization or allocation", "randomisasi atau alokasi"), r"randomi[sz]|random(ly)? (assign|allocat)|counterbalanc|acak", "moderate", {"experimental"}),
    ("participants", L("participant selection", "pemilihan partisipan"), r"participants? (were|was) (selected|recruited|chosen)|purposive|snowball|informan|partisipan dipilih|pemilihan (informan|partisipan)", "major", {"qualitative"}),
    ("coding", L("coding / analysis procedure", "prosedur pengodean / analisis"), r"coding|codebook|thematic analysis|content analysis|pengodean|analisis tematik|reduksi data", "major", {"qualitative", "mixed"}),
    ("reflexivity", L("researcher reflexivity", "refleksivitas peneliti"), r"reflexiv|positionality|researcher'?s? (role|position|bias)|refleksivitas|posisi peneliti", "moderate", {"qualitative"}),
    ("trust", L("trustworthiness procedures", "prosedur keabsahan data"), r"triangulation|member[- ]check|audit trail|trustworthiness|credibility|triangulasi|keabsahan data", "moderate", {"qualitative", "mixed"}),
    ("dataset", L("dataset provenance", "asal-usul dataset"), r"data ?set (was |is )?(obtained|collected|from|sourced|downloaded)|publicly available data|repository|kaggle|uci\b|data (were|was) (collected|obtained)|dataset (diperoleh|diambil|bersumber)|sumber data", "major", {"machine_learning", "computational"}),
    ("preprocessing", L("preprocessing procedure", "prosedur prapemrosesan"), r"pre-?process|normali[sz]|standardi[sz]|data cleaning|augmentation|prapemrosesan|pembersihan data", "moderate", {"machine_learning", "computational"}),
    ("split", L("train/validation/test protocol", "protokol data latih/validasi/uji"), r"train(ing)?[- ](and |/ )?(validation|test)|test(ing)? (set|data)|hold[- ]?out|cross[- ]validation|k-fold|\d+-fold|data (latih|uji)|validasi silang", "major", {"machine_learning"}),
    ("hyper", L("hyperparameter selection", "pemilihan hyperparameter"), r"hyper-?parameter|grid search|random search|bayesian optim|learning rate|number of (trees|layers|epochs)", "moderate", {"machine_learning"}),
    ("baseline", L("baseline comparison", "perbandingan baseline"), r"baseline|compared (with|to|against)|benchmark|state[- ]of[- ]the[- ]art|pembanding|dibandingkan", "major", {"machine_learning"}),
    ("uncertainty", L("uncertainty of performance estimates", "ketidakpastian estimasi kinerja"), r"±|confidence interval|standard (deviation|error)|bootstrap|interval kepercayaan|simpangan baku|wilcoxon|friedman|mcnemar|statistical(ly)? (test|significan)", "major", {"machine_learning"}),
    ("seed", L("random seed", "random seed"), r"random seed|seed(ed)? (=|of|value)|fixed seed|random_state", "minor", {"machine_learning", "computational"}),
    ("environment", L("software versions", "versi perangkat lunak"), r"(python|pytorch|tensorflow|keras|scikit-learn|sklearn|matlab|spss|stata|jasp|\bR\b)\s*(version|v\.?|versi)?\s*\d+(\.\d+)*", "minor", {"machine_learning", "computational", "quantitative", "engineering"}),
]


def run(doc: Document, profile: str):
    scope = [b for b in doc.blocks if b.section != "references"]
    text = "\n".join(b.text for b in scope)
    anchor = next((b for b in scope if b.section == "methods" and b.type == "paragraph"), None)
    out, checklist = [], []
    if profile in ("systematic_review", "meta_analysis", "other"):
        applicable = []
    else:
        applicable = [c for c in CHECKS if c[4] is None or profile in c[4]]
    for key, label, cue, sev, _ in applicable:
        hit = next(((b, m) for b in scope for m in [re.search(cue, b.text, re.I)] if m), None)
        checklist.append({"key": key, "label": label, "status": "present" if hit else "not_identified",
                          "block_id": hit[0].id if hit else None})
        if not hit:
            out.append(finding(
                M, f"method_{key}", sev, "candidate", block=anchor, key=key,
                issue=L(f"No description of {label['en']} was identified.", f"Tidak ditemukan uraian tentang {label['id']}."),
                action=L(f"Describe the {label['en']}, or explain why it does not apply.", f"Uraikan {label['id']}, atau jelaskan mengapa tidak berlaku."),
                method=L("Keyword search for standard reporting wording; absence of wording is not proof the step was skipped.",
                         "Pencarian kata kunci pelaporan baku; tidak adanya frasa bukan bukti langkah tersebut tidak dilakukan.")))
    if profile in ("machine_learning", "computational"):
        out += _ml(scope, text)
    out += _conclusions(doc, text)
    return out, checklist


def _ml(scope, text):
    out = []
    sents = [(b, s, e, t) for b in scope if b.type == "paragraph" for s, e, t in sentences(b.text)]

    def flag(rule, sev, hit, issue, action, why):
        b, s, e, _ = hit
        out.append(finding("ml", rule, sev, "candidate", block=b, start=s, end=e, issue=issue, action=action, method=why))

    order = L("Order and wording of pipeline statements. Confirm against the actual code.",
              "Urutan dan susunan kalimat tentang alur kerja. Konfirmasi dengan kode sebenarnya.")
    split_re = r"split|partition|divided into|cross[- ]validation|\d+-fold|hold[- ]?out|dibagi|validasi silang"
    first_split = next((i for i, x in enumerate(sents) if re.search(split_re, x[3], re.I) and x[0].section == "methods"), None)
    for i, x in enumerate(sents):
        b, _, _, t = x
        if b.section != "methods" or re.search(r"within (each )?(the )?(training|fold)|only on the training|training (data|set) only|hanya pada data latih|di dalam (setiap )?fold", t, re.I):
            continue
        steps = [("fs", r"feature selection|seleksi fitur|selected features", L("Feature selection", "Seleksi fitur")),
                 ("smote", r"SMOTE|oversampl|undersampl|class balancing", L("Resampling", "Resampling")),
                 ("scale", r"(normali[sz]|standardi[sz])(ed|ation|asi|e)\b|min-?max|z-?score", L("Scaling", "Penskalaan"))]
        for key, cue, label in steps:
            whole = re.search(r"(entire|whole|full|complete) data ?set|all (the )?data|seluruh (data|dataset)", t, re.I)
            performed = re.search(r"\b(was|were)\s+(then\s+|first\s+)?(applied|performed|conducted|carried out|normali[sz]ed|standardi[sz]ed|scaled|selected|oversampled)\b|dilakukan|diterapkan", t, re.I)
            before = first_split is not None and ((i < first_split and performed) or re.search(r"before (the )?(split|cross|partition)|prior to (split|cross|partition)|sebelum (pembagian|dibagi)", t, re.I))
            if re.search(cue, t, re.I) and (whole or before):
                flag(f"leakage_{key}", "major", x,
                     L(f"{label['en']} appears to be applied before, or outside, the data split (possible leakage).",
                       f"{label['id']} tampaknya diterapkan sebelum atau di luar pembagian data (potensi kebocoran)."),
                     L("Fit this step on training folds only, or state clearly that it already is.",
                       "Lakukan langkah ini hanya pada data latih/fold latih, atau nyatakan dengan jelas bila sudah demikian."), order)
    random_split = next((x for x in sents if re.search(r"random(ly)?[^.]{0,40}(split|divided|partition)|random(ized)? (split|cross)|dibagi secara acak", x[3], re.I)), None)
    grouped = re.search(r"group(ed)?[- ]?(k-?fold|cross|split)|subject[- ](wise|independent)|patient[- ](wise|level)|leave-one-(subject|site|group|patient)|spatial (cross|block)|chronolog|time[- ]series split|temporal (split|validation)|walk-forward", text, re.I)
    if random_split and not grouped:
        if re.search(r"(multiple|repeated|several) (images|samples|recordings|measurements|scans|observations) (per|from (the same|each))", text, re.I):
            flag("leakage_group", "major", random_split,
                 L("Repeated observations per subject are described, but the split is random with no grouped validation.",
                   "Ada pengukuran berulang per subjek, tetapi pembagian data acak tanpa validasi berkelompok."),
                 L("Keep all observations of one subject in the same partition.", "Tempatkan semua observasi satu subjek pada partisi yang sama."), order)
        if re.search(r"spatial|geograph|remote sensing|satellite|land ?(use|cover)|latitude|spasial|citra satelit", text, re.I):
            flag("spatial_validation", "moderate", random_split,
                 L("Spatial data with a random split: nearby samples may be correlated across partitions.",
                   "Data spasial dengan pembagian acak: sampel berdekatan bisa berkorelasi lintas partisi."),
                 L("Consider spatial block or region-held-out validation if the model is meant for new locations.",
                   "Pertimbangkan validasi blok spasial atau wilayah terpisah bila model ditujukan untuk lokasi baru."), order)
        if re.search(r"time[- ]series|forecast|predict(ing)? future|temporal data|peramalan|deret waktu", text, re.I):
            flag("temporal_validation", "major", random_split,
                 L("Time-dependent data with a random split can leak future information.",
                   "Data bergantung waktu dengan pembagian acak dapat membocorkan informasi masa depan."),
                 L("Use a chronological split or justify why random splitting matches the deployment setting.",
                   "Gunakan pembagian kronologis atau jelaskan mengapa pembagian acak sesuai kondisi penerapan."), order)
    imbalance = next((x for x in sents if re.search(r"(class )?imbalanc|tidak seimbang", x[3], re.I)), None)
    if imbalance and not re.search(r"F1|balanced accuracy|AUC|precision|recall|presisi", text, re.I):
        flag("imbalance_metric", "major", imbalance,
             L("Class imbalance is mentioned but only imbalance-sensitive metrics appear.", "Ketidakseimbangan kelas disebut tetapi metrik yang sesuai tidak ditemukan."),
             L("Report precision, recall, F1 or AUC per class.", "Laporkan presisi, recall, F1, atau AUC per kelas."), order)
    return out


_CAUSAL = r"\b(causes?|caused|leads? to|led to|results? in|due to the effect of|improves?|reduces?|increases?|menyebabkan|mengakibatkan|meningkatkan|menurunkan)\b"
_ABSOLUTE = r"\b(prove[sdn]?|proves that|definitively|undoubtedly|always|in all cases|universally|guarantees?|completely solves?|membuktikan|pasti|selalu)\b"
_NOVEL = r"\b(for the first time|the first (study|work|paper|model|approach|method)|unprecedented|never been (studied|done)|belum pernah (dilakukan|diteliti)|pertama kali(nya)?)\b"


def _conclusions(doc, text):
    out = []
    observational = re.search(r"cross[- ]sectional|correlat|observational|retrospective|survey|korelasi|potong lintang", text, re.I)
    experimental = re.search(r"randomi[sz]ed|random(ly)? assign|controlled (trial|experiment)|quasi[- ]experiment|eksperimen|intervention", text, re.I)
    obs_block = next(((b, m) for b in doc.blocks if b.section != "references" for m in [re.search(r"cross[- ]sectional|correlat\w*|observational|retrospective|korelasi\w*", b.text, re.I)] if m), None)
    for b in doc.blocks:
        if b.type != "paragraph" or b.section not in ("conclusion", "abstract", "discussion"):
            continue
        for s, e, t in sentences(b.text):
            def flag(rule, sev, issue, action, ev=None):
                out.append(finding("conclusion", rule, sev, "candidate", block=b, start=s, end=e, issue=issue, action=action,
                                   evidence=ev, method=L("Wording heuristic in the abstract, discussion and conclusion.",
                                                         "Heuristik pilihan kata pada abstrak, pembahasan, dan kesimpulan.")))
            if observational and not experimental and re.search(_CAUSAL, t, re.I) and not re.search(r"may|might|could|associat|dapat|mungkin|berhubungan", t, re.I):
                flag("causal_language", "major",
                     L("Causal wording in a study that appears observational or correlational.", "Bahasa kausal pada studi yang tampaknya observasional/korelasional."),
                     L("Use association language unless the design supports causal inference.", "Gunakan bahasa asosiasi kecuali desain mendukung inferensi kausal."),
                     [evidence(obs_block[0], max(0, obs_block[1].start() - 60), None, L("Design wording found here", "Frasa desain ditemukan di sini"))] if obs_block else None)
            if re.search(_ABSOLUTE, t, re.I) and b.section != "discussion":
                flag("absolute_claim", "moderate",
                     L("Absolute wording may go beyond the evidence.", "Pernyataan mutlak mungkin melampaui bukti."),
                     L("Qualify the claim with the conditions under which it was observed.", "Beri batasan sesuai kondisi saat hasil diperoleh."))
            if re.search(_NOVEL, t, re.I):
                flag("novelty_claim", "moderate",
                     L("Priority claim that this tool cannot verify.", "Klaim kebaruan/pertama yang tidak dapat diverifikasi alat ini."),
                     L("Document the literature search behind the claim or soften it (“to our knowledge”).",
                       "Dokumentasikan pencarian literatur pendukung atau lunakkan (“sejauh pengetahuan kami”)."))
    return out
