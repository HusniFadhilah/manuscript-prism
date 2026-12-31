# Manuscript Prism

**Every Claim. Every Citation. Every Detail.**

A local-first manuscript auditing app. Each finding points to a passage in the manuscript and states the rule,
computation or external record behind it. It does not score quality, detect plagiarism or AI writing, or predict
acceptance. No AI model or paid API is used.

> **Ringkasan (Bahasa Indonesia).** Aplikasi audit naskah ilmiah: konsistensi angka, hitung ulang nilai p,
> pemeriksaan referensi (Crossref/DOI/retraksi), kelengkapan struktur dan metode, pelacakan revisi, dan ekspor
> laporan. Antarmuka tersedia dalam Bahasa Indonesia dan Inggris. Jalankan `./run.sh`, lalu buka
> <http://127.0.0.1:8000>. Temuan berstatus *candidate* adalah indikasi yang perlu dinilai penulis.

## Run

Requirements: Python 3.11+ (tested on 3.13), Node 20+ (tested on 22), and optionally `tesseract` for scanned PDFs.

```bash
./run.sh            # creates .venv, installs, builds the web app, serves on 127.0.0.1:8000
# or
docker build -t manuscript-prism . && docker run -p 127.0.0.1:8000:8000 -e PRISM_PASSWORD='at-least-12-characters' -v prism-data:/data manuscript-prism
```

The image was built and run locally with the browser test. It has not been deployed to a hosting service.
For Railway, see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md#railway).

## Implemented

| Module | What it does |
|---|---|
| Document Engine | DOCX, PDF (text layer, OCR fallback), LaTeX, Markdown, TXT, ZIP; stable passage locations |
| Reference Prism | Parses the list, matches citations, finds duplicates and malformed DOIs; with consent, checks Crossref, doi.org and DataCite, including retraction notices |
| Number Trace | Sample sizes, percentages, subgroup and table totals, abstract against body and tables, F1 against precision and recall |
| Structure Inspector | Expected sections and statements per research profile; submission limits |
| Statistical Prism | Recomputes p for reported t, F, χ², z and r; confidence interval sanity; reporting gaps |
| Method checks | Heuristic reporting checklist, including possible data leakage wording |
| Revision Tracker | Compares two versions; reviewer-comment response matrix |
| Workspace | Findings, manuscript and detail panels with linked highlighting; accept, modify, dismiss |
| Reports | PDF, DOCX, XLSX, CSV, Markdown, JSON (EN or ID) |

## Not implemented

Claim-to-source verification, visual (figure/image) evidence, argument trace, novelty radar, reproducibility lab
(no uploaded code is ever run), reviewer room, AI-assisted mode, user accounts, live billing, and any
"Science Ghost" integration. The plan tiers in `backend/prism/plans.py` have no prices and are not enforced
unless `PRISM_ENFORCE_PLANS=1`.

## Test

```bash
pip install -r backend/requirements-dev.txt && (cd backend && python -m pytest)
(cd frontend && npm ci && npm test && npm run typecheck && npm run build)
playwright install chromium && python e2e/run_e2e.py        # add --online to query Crossref
python benchmarks/synthetic.py --seed 101 --report benchmarks/results-synthetic.json
```

## Documentation

[Developer](docs/DEVELOPER.md) · [Methodology](docs/METHODOLOGY.md) · [Privacy](docs/PRIVACY.md) ·
[Deployment](docs/DEPLOYMENT.md) · [Benchmarks](docs/BENCHMARK.md)

No licence file is included; choose one before publishing the source.
