from fastapi.testclient import TestClient

from prism import config
from prism.api import create_app
from prism.storage import Store

PASSWORD = "correct-horse-battery"


def client(tmp_path, monkeypatch, password, require=False):
    monkeypatch.setattr(config, "PASSWORD", password)
    monkeypatch.setattr(config, "REQUIRE_PASSWORD", require)
    return TestClient(create_app(Store(tmp_path / "p.db")))


def test_open_without_password(tmp_path, monkeypatch):
    assert client(tmp_path, monkeypatch, "").get("/api/meta").status_code == 200


def test_password_guards_everything_but_health(tmp_path, monkeypatch):
    c = client(tmp_path, monkeypatch, PASSWORD)
    r = c.get("/api/meta")
    assert r.status_code == 401 and r.headers["www-authenticate"].startswith("Basic")
    assert c.get("/api/openapi.json").status_code == 401
    assert c.get("/").status_code == 401
    assert c.get("/api/meta", auth=("anyone", "wrong")).status_code == 401
    assert c.get("/api/meta", headers={"Authorization": "Basic !!!"}).status_code == 401
    assert c.get("/api/meta", auth=("anyone", PASSWORD)).status_code == 200
    assert c.get("/api/health").status_code == 200


def test_workspace_key_still_needed(tmp_path, monkeypatch):
    c = client(tmp_path, monkeypatch, PASSWORD)
    assert c.get("/api/documents", auth=("u", PASSWORD)).status_code == 401
    ok = c.get("/api/documents", auth=("u", PASSWORD), headers={"X-Workspace-Key": "k" * 40})
    assert ok.status_code == 200


def test_hosted_image_refuses_without_a_strong_password(tmp_path, monkeypatch):
    for password in ("", "short"):
        c = client(tmp_path, monkeypatch, password, require=True)
        assert c.get("/api/meta").status_code == 503
        assert c.get("/api/health").status_code == 200
