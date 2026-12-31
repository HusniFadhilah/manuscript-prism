"""Runtime configuration. Everything is overridable through environment variables."""
import os
from pathlib import Path


def _int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


DATA_DIR = Path(os.environ.get("PRISM_DATA_DIR", Path(__file__).resolve().parents[1] / "data"))
MAX_UPLOAD_BYTES = _int("PRISM_MAX_UPLOAD_BYTES", 25_000_000)
MAX_UNZIPPED_BYTES = _int("PRISM_MAX_UNZIPPED_BYTES", 100_000_000)
MAX_ZIP_MEMBERS = _int("PRISM_MAX_ZIP_MEMBERS", 800)
MAX_PAGES = _int("PRISM_MAX_PAGES", 500)
MAX_OCR_PAGES = _int("PRISM_MAX_OCR_PAGES", 30)
OCR_LANG = os.environ.get("PRISM_OCR_LANG", "eng")
MAX_REFERENCES_ONLINE = _int("PRISM_MAX_REFERENCES_ONLINE", 150)
CONTACT_EMAIL = os.environ.get("PRISM_CONTACT_EMAIL", "")
ENCRYPTION_KEY = os.environ.get("PRISM_ENCRYPTION_KEY", "")   # Fernet key; optional at-rest encryption
ENFORCE_PLANS = os.environ.get("PRISM_ENFORCE_PLANS", "0") == "1"
PASSWORD = os.environ.get("PRISM_PASSWORD", "")              # site-wide password; empty = open
REQUIRE_PASSWORD = os.environ.get("PRISM_REQUIRE_PASSWORD", "0") == "1"
STATIC_DIR = Path(os.environ.get("PRISM_STATIC_DIR", Path(__file__).resolve().parents[2] / "frontend" / "out"))
