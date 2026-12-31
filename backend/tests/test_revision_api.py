import io

import docx
import openpyxl
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from prism.api import create_app
from prism.audits import revision
from prism.parsing import parse
from prism.storage import Store
from sample import RESPONSE, REVIEWS, REVISED, SAMPLE_EN

KEY, OTHER = {"X-Workspace-Key": "a" * 40}, {"X-Workspace-Key": "b" * 40}


def test_compare_and_response_matrix():
    old, new = parse("a.md", SAMPLE_EN.encode()), parse("b.md", REVISED.encode())
    c = revision.compare(old, new)
    assert "limitations" in c["sections_added"]
    assert any("95.2%" in x["numbers_removed"] for x in c["changes"])
    rows = revision.respond(old, new, REVIEWS, RESPONSE)
    assert [r["status"] for r in rows] == ["addressed", "justified", "addressed", "verify"]
    assert revision.respond(old, old, "1. Please add a calibration analysis.")[0]["status"] == "not_identified"


def test_quote_not_in_revision_needs_verification():
    old = parse("a.md", SAMPLE_EN.encode())
    rows = revision.respond(old, old, "1. Discuss limits.", '1. Discuss limits.\nResponse: We added: "This sentence was never actually inserted anywhere."')
    assert rows[0]["status"] == "verify" and rows[0]["quotes"][0]["found"] is False


@pytest.fixture
def api(tmp_path, client_factory):
    store = Store(tmp_path / "t.db", encryption_key=Fernet.generate_key().decode())
    return TestClient(create_app(store, client_factory())), store, tmp_path


def _upload(c, text=SAMPLE_EN, headers=KEY, name="s.md"):
    r = c.post("/api/documents", files={"file": (name, text.encode())}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _audit(c, did, **opts):
    j = c.post(f"/api/documents/{did}/audits", json={"profile": "machine_learning", **opts}, headers=KEY).json()["job"]
    for _ in range(300):
        s = c.get(f"/api/jobs/{j}", headers=KEY).json()
        if s["state"] in ("done", "failed"):
            break
        import time
        time.sleep(0.05)
    assert s["state"] == "done", s
    return c.get(f"/api/runs/{s['run']}", headers=KEY).json()


def test_end_to_end_review_exports_and_isolation(api):
    c, store, tmp = api
    did = _upload(c)
    run = _audit(c, did, online=True, requirements={"max_abstract_words": 10})
    assert any(f["rule"] == "journal_max_abstract_words" for f in run["findings"])
    fp = run["findings"][0]["fingerprint"]
    assert c.put(f"/api/runs/{run['id']}/findings/{fp}", json={"status": "dismissed", "note": "=1+1"}, headers=KEY).status_code == 200
    assert c.get(f"/api/runs/{run['id']}", headers=KEY).json()["findings"][0]["review_status"] == "dismissed"

    for fmt in ("pdf", "docx", "xlsx", "csv", "md", "json"):
        for lang in ("en", "id"):
            r = c.get(f"/api/runs/{run['id']}/export/{fmt}?lang={lang}", headers=KEY)
            assert r.status_code == 200 and len(r.content) > 500, (fmt, r.text[:200])
    wb = openpyxl.load_workbook(io.BytesIO(c.get(f"/api/runs/{run['id']}/export/xlsx", headers=KEY).content))
    assert not any(cell.data_type == "f" for ws in wb for row in ws.iter_rows() for cell in row)
    docx.Document(io.BytesIO(c.get(f"/api/runs/{run['id']}/export/docx", headers=KEY).content))

    # tenant isolation: another workspace sees nothing
    assert c.get("/api/documents", headers=OTHER).json()["documents"] == []
    for url in (f"/api/documents/{did}", f"/api/documents/{did}/original", f"/api/runs/{run['id']}", f"/api/runs/{run['id']}/export/pdf"):
        assert c.get(url, headers=OTHER).status_code == 404
    assert c.delete(f"/api/documents/{did}", headers=OTHER).status_code == 404
    assert c.post(f"/api/documents/{did}/audits", json={}, headers=OTHER).status_code == 404
    assert c.post("/api/documents", files={"file": ("x.md", b"# x\n\ntext")}, data={"parent": did}, headers=OTHER).status_code == 404
    assert c.get("/api/documents").status_code == 401

    # encryption at rest
    blob = b"".join(p.read_bytes() for p in tmp.glob("t.db*"))
    assert b"Predicting Student Dropout" not in blob

    # deletion removes runs and reviews
    assert c.delete(f"/api/documents/{did}", headers=KEY).status_code == 204
    assert c.get(f"/api/runs/{run['id']}", headers=KEY).status_code == 404
    assert store.q("SELECT COUNT(*) FROM review_actions")[0][0] == 0


def test_compare_api_and_matrix_export(api):
    c, *_ = api
    a = _upload(c)
    b = c.post("/api/documents", files={"file": ("r.md", REVISED.encode())}, data={"parent": a}, headers=KEY).json()["id"]
    r = c.post("/api/compare", json={"old": a, "new": b, "comments": REVIEWS, "response": RESPONSE}, headers=KEY).json()
    assert len(r["matrix"]) == 4 and r["findings"]["persisting"]
    assert any(f["rule"] == "abstract_metric_table" for f in r["findings"]["no_longer_detected"])
    for fmt in ("csv", "md", "docx"):
        x = c.post("/api/compare", json={"old": a, "new": b, "comments": REVIEWS, "response": RESPONSE, "format": fmt}, headers=KEY)
        assert x.status_code == 200 and x.content


def test_retention_and_bad_upload(api):
    c, store, _ = api
    did = _upload(c)
    store.q("UPDATE documents SET created = datetime('now','-40 days') WHERE id=?", (did,))
    assert c.put("/api/settings", json={"retention_days": 30}, headers=KEY).status_code == 200
    assert c.get("/api/documents", headers=KEY).json()["documents"] == []
    bad = c.post("/api/documents", files={"file": ("x.pdf", b"nope")}, headers=KEY)
    assert bad.status_code == 422 and bad.json()["detail"]["id"]
    assert c.delete("/api/workspace", headers=KEY).status_code == 204
