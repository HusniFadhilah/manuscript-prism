"""Core data model: document blocks and the standardized evidence-linked finding."""
from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field

SEVERITIES = ["critical", "major", "moderate", "minor", "info"]
VERIFICATIONS = [
    "deterministic",    # arithmetic / string fact checked inside the manuscript
    "external",         # confirmed against an external scholarly record
    "computed",         # recomputed from reported statistics
    "interpretation",   # evidence-supported interpretation
    "candidate",        # heuristic concern, may be a false positive
    "insufficient",     # not enough information to check
    "expert",           # needs expert review
]
VERIFIED = {"deterministic", "external", "computed"}


def L(en: str, id: str) -> dict:
    """Bilingual message."""
    return {"en": en, "id": id}


@dataclass
class Block:
    id: str
    type: str                      # title|heading|paragraph|table|caption|reference|footnote
    text: str
    section: str = "front"         # canonical section key
    section_title: str = ""
    page: int | None = None
    para: int = 0                  # paragraph number within its section
    rows: list | None = None       # table cells
    label: str = ""                # e.g. "Table 2"
    confidence: str = "high"       # high|medium|low


@dataclass
class Document:
    filename: str
    format: str
    blocks: list[Block] = field(default_factory=list)
    title: str = ""
    language: str = "en"
    pages: int | None = None
    warnings: list[dict] = field(default_factory=list)
    bib: list[dict] = field(default_factory=list)   # parsed .bib entries (LaTeX)

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "Document":
        d = dict(d)
        d["blocks"] = [Block(**b) for b in d["blocks"]]
        return Document(**d)

    def in_sections(self, *keys: str, types=("paragraph", "caption", "footnote")):
        return [b for b in self.blocks if b.section in keys and b.type in types]

    def body_text(self) -> str:
        return "\n".join(b.text for b in self.blocks if b.section != "references")


def fingerprint(rule: str, key: str) -> str:
    norm = re.sub(r"\s+", " ", key.lower()).strip()
    return hashlib.sha1(f"{rule}|{norm}".encode()).hexdigest()[:16]


def finding(module: str, rule: str, severity: str, verification: str, *,
            issue: dict, action: dict, method: dict, block: Block | None = None,
            start: int | None = None, end: int | None = None,
            evidence: list | None = None, source: str = "", key: str = "") -> dict:
    # A "critical" label is reserved for directly verified problems.
    if severity == "critical" and verification not in VERIFIED:
        severity = "major"
    location = None
    excerpt = ""
    if block is not None:
        if start is None or end is None:
            start, end = 0, min(len(block.text), 280)
        excerpt = block.text[start:end]
        location = {"block_id": block.id, "page": block.page, "section": block.section,
                    "section_title": block.section_title, "paragraph": block.para,
                    "start": start, "end": end}
    return {
        "module": module, "rule": rule, "severity": severity, "verification": verification,
        "location": location, "excerpt": excerpt, "issue": issue, "action": action,
        "method": method, "evidence": evidence or [], "source": source,
        "fingerprint": fingerprint(rule, key or excerpt or issue["en"]),
        "review_status": "open", "review_note": "",
    }


def evidence(block: Block, start: int = 0, end: int | None = None, note: dict | None = None) -> dict:
    end = min(len(block.text), start + 280) if end is None else end
    return {"kind": "manuscript", "block_id": block.id, "page": block.page,
            "section": block.section, "quote": block.text[start:end], "note": note}
