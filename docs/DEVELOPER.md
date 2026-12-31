# Developer notes

## Layout

```
backend/prism/   api.py (FastAPI), engine.py (orchestration), parsing.py, sections.py, schema.py,
                 audits/{numbers,statistics,structure,method,references,revision}.py,
                 scholarly.py, storage.py (SQLite), reports.py, plans.py, config.py
frontend/        Next.js static export; FastAPI serves frontend/out
benchmarks/      synthetic error benchmark
e2e/             Playwright run against a temporary data directory
```

## Data model

A `Document` is an ordered list of `Block`s (id, type, text, section, paragraph, page, table rows). A finding
(`schema.finding()`) records module, rule, severity, verification state, block id, character offsets, issue and
action in EN and ID, method, evidence and a fingerprint. The fingerprint keeps review decisions and revision
comparison stable. A finding cannot stay `critical` unless its verification state is a verified one.

## Adding a rule

1. Emit `finding(...)` from a module in `audits/`, anchored to a block and character range.
2. Use `candidate` for anything heuristic. Give both EN and ID text.
3. Add a positive and a negative test. For numeric rules, add an injector to `benchmarks/synthetic.py`.

## API

Every data route needs the header `X-Workspace-Key` (32–128 URL-safe characters). Interactive docs: `/api/docs`.
Audits run in a two-thread in-process pool and are polled at `/api/jobs/{id}`; run one server worker.

## Front-end development

```bash
(cd backend && uvicorn prism.api:app --port 8000)
(cd frontend && NEXT_PUBLIC_API=http://127.0.0.1:8000 npm run dev)
```

The API sends no CORS headers, so the dev server needs a proxy or CORS middleware added locally.
The production path (build, then serve through FastAPI) needs neither.
