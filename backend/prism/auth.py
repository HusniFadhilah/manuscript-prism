"""Optional site-wide password (HTTP Basic auth) for hosted deployments."""
from __future__ import annotations

import asyncio
import base64
import binascii
import secrets

from fastapi import Request
from fastapi.responses import PlainTextResponse

from . import config

OPEN_PATHS = {"/api/health"}   # the host's health check carries no credentials
MIN_LENGTH = 12


def _password_from(header: str) -> str | None:
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "basic":
        return None
    try:
        decoded = base64.b64decode(value, validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        return None
    return decoded.partition(":")[2]


async def check(request: Request) -> PlainTextResponse | None:
    """Return a refusal response, or None when the request may proceed."""
    if request.url.path in OPEN_PATHS or not (config.PASSWORD or config.REQUIRE_PASSWORD):
        return None
    if len(config.PASSWORD) < MIN_LENGTH:
        return PlainTextResponse(f"Set PRISM_PASSWORD (at least {MIN_LENGTH} characters) and redeploy.", 503)
    given = _password_from(request.headers.get("authorization", ""))
    if given is not None:
        if secrets.compare_digest(given.encode(), config.PASSWORD.encode()):
            return None
        await asyncio.sleep(1)   # slows down guessing
    return PlainTextResponse("Password required", 401,
                             headers={"WWW-Authenticate": 'Basic realm="Manuscript Prism", charset="UTF-8"'})
