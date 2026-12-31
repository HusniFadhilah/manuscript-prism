"""HTTP API. Run with: uvicorn prism.api:app"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import auth, config, engine, plans, reports
from .audits import revision
from .parsing import UploadError, parse
from .schema import Document, L
from .scholarly import Scholarly
from .storage import Store

log = logging.getLogger("prism")


class AuditOptions(BaseModel):
    profile: str = "other"
    audit_type: str = "full"
    online: bool = False
    requirements: dict[str, int] | None = None


class ReviewIn(BaseModel):
    status: str = Field(pattern="^(open|accepted|dismissed|modified|verify)$")
    note: str = Field(default="", max_length=4000)


class SettingsIn(BaseModel):
    retention_days: int = Field(ge=0, le=3650)


class CompareIn(BaseModel):
    old: str
    new: str
    comments: str = Field(default="", max_length=200_000)
    response: str = Field(default="", max_length=400_000)
    format: str = ""
    lang: str = "en"


def create_app(store: Store | None = None, scholarly: Scholarly | None = None) -> FastAPI:
    app = FastAPI(title="Manuscript Prism", version="1.0.0", docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
    store = store or Store()
    client = scholarly or Scholarly(cache=store)
    pool = ThreadPoolExecutor(max_workers=2)
    jobs: dict[str, dict] = {}
    jobs_lock = threading.Lock()
    last_purge = [0.0]

    def workspace(x_workspace_key: str = Header(default="")) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_\-]{32,128}", x_workspace_key):
            raise HTTPException(401, "Missing or invalid workspace key")
        if time.monotonic() - last_purge[0] > 3600 or not last_purge[0]:
            last_purge[0] = time.monotonic()
            store.purge_expired()
        return store.workspace(x_workspace_key)

    @app.middleware("http")
    async def harden(request: Request, call_next):
        refused = await auth.check(request)
        if refused:
            return refused
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > config.MAX_UPLOAD_BYTES * 2 + 1_000_000:
            return JSONResponse({"detail": "Request too large"}, 413)
        resp = await call_next(request)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "SAMEORIGIN"
        resp.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.exception_handler(KeyError)
    async def not_found(_, __):
        return JSONResponse({"detail": "Not found"}, 404)

    @app.exception_handler(UploadError)
    async def bad_upload(_, exc: UploadError):
        return JSONResponse({"detail": exc.message}, 422)

    def read_upload(file: UploadFile) -> tuple[str, bytes]:
        name = re.sub(r"[^\w .\-()]", "_", (file.filename or "upload").replace("\\", "/").split("/")[-1])[-150:]
        return name, file.file.read(config.MAX_UPLOAD_BYTES + 1)

    def safe_parse(name, data) -> Document:
        try:
            return parse(name, data)
        except UploadError:
            raise
        except Exception as exc:  # never log manuscript content
            log.warning("parse failed: %s", type(exc).__name__)
            raise UploadError(L("The file could not be processed.", "Berkas tidak dapat diproses.")) from None

    @app.get("/api/health")
    def health():
        return {"ok": True}

    @app.get("/api/meta")
    def meta():
        return {"profiles": engine.structure.PROFILES, "audit_types": list(engine.AUDIT_TYPES),
                "not_implemented": engine.NOT_IMPLEMENTED, "plans": plans.load(), "billing_active": False,
                "encryption_at_rest": bool(store.fernet), "max_upload_bytes": config.MAX_UPLOAD_BYTES,
                "external_ai": False}

    @app.get("/api/documents")
    def documents(ws: str = Depends(workspace)):
        return {"documents": store.list_documents(ws), "settings": store.settings(ws)}

    @app.post("/api/documents", status_code=201)
    def upload(file: UploadFile = File(...), parent: str = Form(""), ws: str = Depends(workspace)):
        name, data = read_upload(file)
        doc = safe_parse(name, data)
        did = store.add_document(ws, doc.to_dict(), data, parent or None)
        return {"id": did, "title": doc.title, "warnings": doc.warnings, "blocks": len(doc.blocks), "language": doc.language}

    @app.post("/api/extract-text")
    def extract_text(file: UploadFile = File(...), ws: str = Depends(workspace)):
        """Plain text of a reviewer-comment or response file (not stored)."""
        name, data = read_upload(file)
        if name.lower().endswith((".txt", ".md")):
            return {"text": data.decode("utf-8", "replace")[:400_000]}
        doc = safe_parse(name, data)
        return {"text": "\n".join(b.text for b in doc.blocks)[:400_000]}

    @app.get("/api/documents/{did}")
    def document(did: str, ws: str = Depends(workspace)):
        d = store.get_document(ws, did)
        return {**d, "run": store.latest_run(ws, did)}

    @app.get("/api/documents/{did}/original")
    def original(did: str, ws: str = Depends(workspace)):
        data, name = store.get_original(ws, did)
        is_pdf = data.startswith(b"%PDF")
        ascii_name = name.encode("ascii", "replace").decode()
        return Response(data, media_type="application/pdf" if is_pdf else "application/octet-stream",
                        headers={"Content-Disposition": f'{"inline" if is_pdf else "attachment"}; filename="{ascii_name}"'})

    @app.delete("/api/documents/{did}", status_code=204)
    def delete_document(did: str, ws: str = Depends(workspace)):
        store.delete_document(ws, did)

    @app.delete("/api/workspace", status_code=204)
    def delete_workspace(ws: str = Depends(workspace)):
        store.delete_workspace(ws)

    @app.put("/api/settings")
    def settings(body: SettingsIn, ws: str = Depends(workspace)):
        store.set_retention(ws, body.retention_days)
        store.purge_expired()
        return store.settings(ws)

    @app.post("/api/documents/{did}/audits", status_code=202)
    def start_audit(did: str, options: AuditOptions, ws: str = Depends(workspace)):
        d = store.get_document(ws, did)
        if config.ENFORCE_PLANS:
            plan = plans.load()[store.settings(ws)["plan"]]
            if plan["audit_types"] != "all" and options.audit_type not in plan["audit_types"]:
                raise HTTPException(402, "Audit type not included in this plan")
            if plan["audits_per_month"] is not None and store.usage_this_month(ws, "audit") >= plan["audits_per_month"]:
                raise HTTPException(429, "Monthly audit limit reached")
        jid = uuid.uuid4().hex
        with jobs_lock:
            if sum(j["ws"] == ws and j["state"] in ("queued", "running") for j in jobs.values()) >= 2:
                raise HTTPException(429, "Two audits are already running")
            for k in [k for k, j in jobs.items() if j["state"] in ("done", "failed")][:-50]:
                del jobs[k]
            jobs[jid] = {"ws": ws, "state": "queued", "stage": "", "detail": "", "run": None}
        store.record_usage(ws, "audit")

        def work():
            job = jobs[jid]
            job["state"] = "running"
            try:
                result = engine.run_audit(Document.from_dict(d["parsed"]), options.model_dump(), client,
                                          lambda stage, detail: job.update(stage=stage, detail=detail))
                job["run"] = store.add_run(ws, did, result)
                job["state"] = "done"
            except Exception as exc:
                log.error("audit failed: %s", type(exc).__name__)
                job["state"] = "failed"

        pool.submit(work)
        return {"job": jid}

    @app.get("/api/jobs/{jid}")
    def job_status(jid: str, ws: str = Depends(workspace)):
        job = jobs.get(jid)
        if not job or job["ws"] != ws:
            raise KeyError(jid)
        return {k: job[k] for k in ("state", "stage", "detail", "run")}

    @app.get("/api/runs/{rid}")
    def get_run(rid: str, ws: str = Depends(workspace)):
        return store.get_run(ws, rid)

    @app.put("/api/runs/{rid}/findings/{fp}")
    def review(rid: str, fp: str, body: ReviewIn, ws: str = Depends(workspace)):
        store.review(ws, rid, fp, body.status, body.note)
        return {"ok": True}

    @app.get("/api/runs/{rid}/export/{fmt}")
    def export(rid: str, fmt: str, lang: str = "en", ws: str = Depends(workspace)):
        if fmt not in reports.EXPORTERS:
            raise HTTPException(404, "Unknown format")
        if config.ENFORCE_PLANS:
            allowed = plans.load()[store.settings(ws)["plan"]]["exports"]
            if allowed != "all" and fmt not in allowed:
                raise HTTPException(402, "Export format not included in this plan")
        run = store.get_run(ws, rid)
        fn, mime = reports.EXPORTERS[fmt]
        data = fn(run, store.get_document(ws, run["document_id"]), "id" if lang == "id" else "en")
        return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="manuscript-prism-audit.{fmt}"'})

    @app.post("/api/compare")
    def compare(body: CompareIn, ws: str = Depends(workspace)):
        old = Document.from_dict(store.get_document(ws, body.old)["parsed"])
        new = Document.from_dict(store.get_document(ws, body.new)["parsed"])
        rows = revision.respond(old, new, body.comments, body.response) if body.comments.strip() else []
        if body.format:
            if body.format not in ("csv", "md", "docx") or not rows:
                raise HTTPException(422, "Matrix export needs reviewer comments and csv, md or docx")
            data, mime = reports.matrix_export(rows, body.format, "id" if body.lang == "id" else "en")
            return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="response-matrix.{body.format}"'})
        result = revision.compare(old, new)
        result["matrix"] = rows
        # Re-run offline modules on both versions so the comparison is like for like.
        before, after = store.latest_run(ws, body.old), store.latest_run(ws, body.new)
        opts = {"profile": (before or after or {}).get("profile", "other"), "audit_type": "full", "online": False}
        result["findings"] = revision.diff_findings(engine.run_audit(old, opts)["findings"], engine.run_audit(new, opts)["findings"])
        return result

    if config.STATIC_DIR.is_dir():
        app.mount("/", StaticFiles(directory=config.STATIC_DIR, html=True), name="web")
    return app


app = create_app()
