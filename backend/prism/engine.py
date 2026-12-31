"""Audit orchestration: run selected modules, report real progress and honest coverage."""
from __future__ import annotations

import datetime as dt

from . import config
from .audits import method, numbers, references, statistics, structure
from .schema import SEVERITIES, VERIFIED, Document, L

AUDIT_TYPES = {
    "quick": ["structure", "numbers"],
    "reference": ["references"],
    "statistical": ["numbers", "statistics"],
    "methodology": ["method", "structure"],
    "reproducibility": ["method", "structure"],
    "full": ["structure", "numbers", "statistics", "method", "references"],
}
NOT_IMPLEMENTED = ["claim_to_source", "visual_evidence", "argument_trace", "novelty_radar",
                   "reproducibility_lab", "reviewer_room", "ai_assisted", "billing"]


def run_audit(doc: Document, options: dict, client=None, progress=None) -> dict:
    profile = options.get("profile") if options.get("profile") in structure.PROFILES else "other"
    audit_type = options.get("audit_type") if options.get("audit_type") in AUDIT_TYPES else "full"
    modules = AUDIT_TYPES[audit_type]
    online = bool(options.get("online")) and client is not None
    findings, coverage = [], []
    result = {"checklist": [], "method_checklist": [], "statistics": [], "references": [], "submission": []}

    def stage(name, detail=""):
        if progress:
            progress(name, detail)

    def done(module, status="completed", note=None):
        coverage.append({"module": module, "status": status, "note": note})

    for module in modules:
        stage(module)
        if module == "structure":
            f, result["checklist"] = structure.run(doc, profile)
            if audit_type == "reproducibility":
                f = [x for x in f if x["rule"] in ("missing_data_availability", "missing_code_availability")]
            findings += f
            done(module)
        elif module == "numbers":
            findings += numbers.run(doc)
            done(module, note=L("Figures and images are not read.", "Gambar dan grafik tidak dibaca."))
        elif module == "statistics":
            f, result["statistics"] = statistics.run(doc)
            findings += f
            done(module, note=None if result["statistics"] else L("No test reports with statistic and df were found to recompute.",
                                                                  "Tidak ada laporan uji dengan statistik dan df untuk dihitung ulang."))
        elif module == "method":
            f, result["method_checklist"] = method.run(doc, profile)
            if audit_type == "reproducibility":
                keep = {"method_dataset", "method_preprocessing", "method_split", "method_hyper", "method_seed", "method_environment", "method_uncertainty"}
                f = [x for x in f if x["rule"] in keep]
            findings += f
            done(module, note=L("Heuristic reporting checks only.", "Hanya pemeriksaan pelaporan heuristik."))
        elif module == "references":
            entries = references.extract_entries(doc)
            findings += references.reconcile(doc, entries)
            if not entries:
                done(module, "needs_input", L("No reference list recognised.", "Daftar pustaka tidak dikenali."))
            elif online:
                findings += references.verify(doc, entries, client, config.MAX_REFERENCES_ONLINE,
                                              lambda i, n: stage("references", f"{i}/{n}"))
                skipped = max(0, len(entries) - config.MAX_REFERENCES_ONLINE)
                failed = sum(e["status"] == "lookup_failed" for e in entries)
                done(module, "partial" if skipped or failed else "completed",
                     L(f"{skipped} over limit, {failed} lookups failed.", f"{skipped} melebihi batas, {failed} pencarian gagal.") if skipped or failed else None)
            else:
                done(module, "partial", L("Offline: only citation/list consistency. DOIs and publication status were NOT checked.",
                                          "Luring: hanya konsistensi sitasi. DOI dan status publikasi TIDAK diperiksa."))
            result["references"] = entries
    if options.get("requirements"):
        f, result["submission"] = structure.submission_check(doc, options["requirements"])
        findings += f
        done("submission")

    order = {s: i for i, s in enumerate(SEVERITIES)}
    pos = {b.id: i for i, b in enumerate(doc.blocks)}
    findings.sort(key=lambda x: (order[x["severity"]], pos.get((x["location"] or {}).get("block_id"), 10 ** 9)))
    seen: dict[str, int] = {}
    for i, f in enumerate(findings, 1):
        seen[f["fingerprint"]] = seen.get(f["fingerprint"], 0) + 1
        if seen[f["fingerprint"]] > 1:
            f["fingerprint"] += f"-{seen[f['fingerprint']]}"
        f["id"] = f"MP-{i:03d}"
    result.update(
        findings=findings, coverage=coverage, profile=profile, audit_type=audit_type, online=online,
        created=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        summary=summarize(findings, result), warnings=doc.warnings)
    return result


def summarize(findings, result) -> dict:
    count = lambda pred: sum(1 for f in findings if pred(f))  # noqa: E731
    return {
        "total": len(findings),
        "by_severity": {s: count(lambda f: f["severity"] == s) for s in SEVERITIES},
        "verified": count(lambda f: f["verification"] in VERIFIED),
        "candidates": count(lambda f: f["verification"] in ("candidate", "interpretation")),
        "insufficient": count(lambda f: f["verification"] in ("insufficient", "expert")),
        "unresolved_references": sum(e["status"] in ("unresolved", "ambiguous", "lookup_failed") for e in result["references"]),
        "statistics_recomputed": len(result["statistics"]),
    }


def limitations():
    return [
        L("Automated checks cover only what could be extracted; an absence of findings is not evidence of correctness.",
          "Pemeriksaan otomatis hanya mencakup yang berhasil diekstrak; tidak adanya temuan bukan bukti kebenaran."),
        L("Candidate concerns are heuristics and need author judgment.", "Indikasi (candidate) adalah heuristik dan memerlukan penilaian penulis."),
        L("No quality score, plagiarism check, AI-writing detection or acceptance prediction is produced.",
          "Tidak ada skor mutu, cek plagiarisme, deteksi tulisan AI, atau prediksi penerimaan."),
        L("Figures, images, equations and claim-to-source support are not verified.",
          "Gambar, persamaan, dan dukungan sumber terhadap klaim tidak diverifikasi."),
    ]
