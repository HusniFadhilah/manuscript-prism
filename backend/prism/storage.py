"""SQLite persistence with workspace isolation, retention and optional at-rest encryption.

A workspace is identified by a random secret held by the client; only its hash is stored.
Every query is scoped by that hash."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sqlite3
import threading
import uuid

from . import config

SCHEMA_VERSION = 1
SCHEMA = """
PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON; PRAGMA secure_delete=ON;
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS workspaces(id TEXT PRIMARY KEY, plan TEXT NOT NULL DEFAULT 'free', retention_days INTEGER NOT NULL DEFAULT 30, created TEXT);
CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY, workspace TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  parent TEXT, version INTEGER NOT NULL, filename BLOB, format TEXT, parsed BLOB NOT NULL, original BLOB NOT NULL, created TEXT);
CREATE TABLE IF NOT EXISTS audit_runs(id TEXT PRIMARY KEY, document TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  result BLOB NOT NULL, created TEXT);
CREATE TABLE IF NOT EXISTS review_actions(run TEXT NOT NULL REFERENCES audit_runs(id) ON DELETE CASCADE,
  fingerprint TEXT, status TEXT, note BLOB, at TEXT);
CREATE TABLE IF NOT EXISTS usage_records(workspace TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE, kind TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS http_cache(key TEXT PRIMARY KEY, value TEXT, at TEXT);
"""


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path=None, encryption_key: str | None = None):
        path = path or config.DATA_DIR / "prism.db"
        if str(path) != ":memory:":
            path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        key = config.ENCRYPTION_KEY if encryption_key is None else encryption_key
        self.fernet = None
        if key:
            from cryptography.fernet import Fernet
            self.fernet = Fernet(key.encode())
        with self.lock:
            self.db.executescript(SCHEMA)
            self.db.execute("INSERT OR IGNORE INTO meta VALUES('schema_version', ?)", (str(SCHEMA_VERSION),))
            self.db.commit()
        if str(path) != ":memory:":
            path.chmod(0o600)

    def _enc(self, data: bytes) -> bytes:
        return self.fernet.encrypt(data) if self.fernet else data

    def _dec(self, data: bytes) -> bytes:
        return self.fernet.decrypt(data) if self.fernet else data

    def _j(self, obj) -> bytes:
        return self._enc(json.dumps(obj, ensure_ascii=False).encode())

    def _uj(self, blob):
        return json.loads(self._dec(blob))

    def q(self, sql, args=()):
        with self.lock:
            rows = self.db.execute(sql, args).fetchall()
            self.db.commit()
            return rows

    # workspaces ----------------------------------------------------------
    def workspace(self, secret: str) -> str:
        wid = hashlib.sha256(secret.encode()).hexdigest()
        self.q("INSERT OR IGNORE INTO workspaces(id, created) VALUES(?,?)", (wid, now()))
        return wid

    def settings(self, wid):
        return dict(self.q("SELECT plan, retention_days FROM workspaces WHERE id=?", (wid,))[0])

    def set_retention(self, wid, days: int):
        self.q("UPDATE workspaces SET retention_days=? WHERE id=?", (days, wid))

    def delete_workspace(self, wid):
        self.q("DELETE FROM workspaces WHERE id=?", (wid,))
        self.q("VACUUM")

    def purge_expired(self):
        self.q("DELETE FROM documents WHERE id IN (SELECT d.id FROM documents d JOIN workspaces w ON w.id=d.workspace "
               "WHERE w.retention_days > 0 AND datetime(d.created) <= datetime('now', '-' || w.retention_days || ' days'))")
        self.q("DELETE FROM http_cache WHERE datetime(at) < datetime('now', '-7 days')")

    def record_usage(self, wid, kind):
        self.q("INSERT INTO usage_records VALUES(?,?,?)", (wid, kind, now()))

    def usage_this_month(self, wid, kind) -> int:
        return self.q("SELECT COUNT(*) FROM usage_records WHERE workspace=? AND kind=? AND substr(at,1,7)=?",
                      (wid, kind, now()[:7]))[0][0]

    # documents -----------------------------------------------------------
    def add_document(self, wid, parsed: dict, original: bytes, parent: str | None = None) -> str:
        did = uuid.uuid4().hex
        version = 1
        if parent:
            row = self.q("SELECT version FROM documents WHERE id=? AND workspace=?", (parent, wid))
            if not row:
                raise KeyError(parent)
            version = row[0][0] + 1
        self.q("INSERT INTO documents VALUES(?,?,?,?,?,?,?,?,?)",
               (did, wid, parent, version, self._enc(parsed["filename"].encode()), parsed["format"],
                self._j(parsed), self._enc(original), now()))
        return did

    def list_documents(self, wid):
        rows = self.q("SELECT d.id, d.parent, d.version, d.filename, d.format, d.created, "
                      "(SELECT id FROM audit_runs a WHERE a.document=d.id ORDER BY rowid DESC LIMIT 1) AS run "
                      "FROM documents d WHERE workspace=? ORDER BY d.rowid DESC", (wid,))
        return [{**dict(r), "filename": self._dec(r["filename"]).decode()} for r in rows]

    def get_document(self, wid, did) -> dict:
        r = self.q("SELECT parsed, version, parent, created FROM documents WHERE id=? AND workspace=?", (did, wid))
        if not r:
            raise KeyError(did)
        return {"id": did, "version": r[0]["version"], "parent": r[0]["parent"], "created": r[0]["created"],
                "parsed": self._uj(r[0]["parsed"])}

    def get_original(self, wid, did) -> tuple[bytes, str]:
        r = self.q("SELECT original, filename FROM documents WHERE id=? AND workspace=?", (did, wid))
        if not r:
            raise KeyError(did)
        return self._dec(r[0]["original"]), self._dec(r[0]["filename"]).decode()

    def delete_document(self, wid, did):
        self.get_document(wid, did)
        self.q("DELETE FROM documents WHERE id=? AND workspace=?", (did, wid))

    # audit runs ----------------------------------------------------------
    def add_run(self, wid, did, result: dict) -> str:
        self.get_document(wid, did)
        rid = uuid.uuid4().hex
        self.q("INSERT INTO audit_runs VALUES(?,?,?,?)", (rid, did, self._j(result), now()))
        return rid

    def get_run(self, wid, rid) -> dict:
        r = self.q("SELECT a.result, a.document FROM audit_runs a JOIN documents d ON d.id=a.document "
                   "WHERE a.id=? AND d.workspace=?", (rid, wid))
        if not r:
            raise KeyError(rid)
        result = self._uj(r[0]["result"])
        actions = {}
        for a in self.q("SELECT fingerprint, status, note FROM review_actions WHERE run=? ORDER BY rowid", (rid,)):
            actions[a["fingerprint"]] = (a["status"], self._dec(a["note"]).decode())
        for f in result["findings"]:
            if f["fingerprint"] in actions:
                f["review_status"], f["review_note"] = actions[f["fingerprint"]]
        result["id"], result["document_id"] = rid, r[0]["document"]
        return result

    def latest_run(self, wid, did) -> dict | None:
        r = self.q("SELECT a.id FROM audit_runs a JOIN documents d ON d.id=a.document WHERE d.id=? AND d.workspace=? "
                   "ORDER BY a.rowid DESC LIMIT 1", (did, wid))
        return self.get_run(wid, r[0][0]) if r else None

    def review(self, wid, rid, fp, status, note):
        run = self.get_run(wid, rid)
        if not any(f["fingerprint"] == fp for f in run["findings"]):
            raise KeyError(fp)
        self.q("INSERT INTO review_actions VALUES(?,?,?,?,?)", (rid, fp, status, self._enc(note.encode()), now()))

    # cache of public scholarly metadata ---------------------------------
    def cache_get(self, key):
        r = self.q("SELECT value FROM http_cache WHERE key=?", (hashlib.sha256(key.encode()).hexdigest(),))
        return json.loads(r[0][0]) if r else None

    def cache_put(self, key, value):
        self.q("INSERT OR REPLACE INTO http_cache VALUES(?,?,?)",
               (hashlib.sha256(key.encode()).hexdigest(), json.dumps(value), now()))
