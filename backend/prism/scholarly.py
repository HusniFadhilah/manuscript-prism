"""Minimal client for public scholarly metadata (Crossref, doi.org, DataCite).

Only bibliographic strings and DOIs are sent out, never manuscript body text."""
from __future__ import annotations

import json
import threading
import time
from urllib.parse import quote

import httpx

from . import config


class LookupError_(Exception):
    """The service could not be reached; the record status is unknown."""


class Scholarly:
    def __init__(self, cache=None, transport: httpx.BaseTransport | None = None, min_interval: float = 0.25):
        ua = "ManuscriptPrism/1.0"
        if config.CONTACT_EMAIL:
            ua += f" (mailto:{config.CONTACT_EMAIL})"
        self.http = httpx.Client(timeout=20, headers={"User-Agent": ua}, transport=transport, follow_redirects=True)
        self.cache = cache
        self.min_interval = min_interval
        self._lock = threading.Lock()
        self._last = 0.0

    def _get(self, url: str, params: dict | None = None):
        """Return (status, json|None). Serialised and paced to respect public rate limits."""
        key = url + "?" + json.dumps(params or {}, sort_keys=True)
        if self.cache is not None:
            hit = self.cache.cache_get(key)
            if hit is not None:
                return hit
        for attempt in range(4):
            with self._lock:
                wait = self.min_interval - (time.monotonic() - self._last)
                if wait > 0:
                    time.sleep(wait)
                self._last = time.monotonic()
                try:
                    r = self.http.get(url, params=params)
                except httpx.HTTPError as exc:
                    if attempt == 3:
                        raise LookupError_(str(exc)) from exc
                    continue
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(min(8, 2 ** attempt))
                continue
            if r.status_code not in (200, 404):
                raise LookupError_(f"HTTP {r.status_code}")
            try:
                data = r.json() if r.status_code == 200 else None
            except ValueError as exc:
                raise LookupError_("invalid response") from exc
            result = [r.status_code, data]
            if self.cache is not None:
                self.cache.cache_put(key, result)
            return result
        raise LookupError_("service unavailable")

    def crossref_work(self, doi: str) -> dict | None:
        status, data = self._get("https://api.crossref.org/works/" + quote(doi, safe="/"))
        return data["message"] if status == 200 else None

    def crossref_search(self, query: str) -> list[dict]:
        status, data = self._get("https://api.crossref.org/works", {
            "query.bibliographic": query[:400], "rows": 4,
            "select": "DOI,title,author,issued,container-title,volume,issue,page,type,updated-by"})
        return data["message"]["items"] if status == 200 else []

    def handle_exists(self, doi: str) -> bool:
        status, data = self._get("https://doi.org/api/handles/" + quote(doi, safe="/"))
        return status == 200 and bool(data) and data.get("responseCode") == 1

    def datacite_work(self, doi: str) -> dict | None:
        status, data = self._get("https://api.datacite.org/dois/" + quote(doi, safe="/"))
        if status != 200:
            return None
        a = data["data"]["attributes"]
        return {"DOI": a.get("doi"), "title": [t.get("title", "") for t in a.get("titles", [])],
                "author": [{"family": c.get("familyName") or c.get("name", "")} for c in a.get("creators", [])],
                "issued": {"date-parts": [[a.get("publicationYear")]]}, "container-title": [a.get("publisher", "") if isinstance(a.get("publisher"), str) else ""]}
