"""Small, dependency-free text helpers (English and Bahasa Indonesia)."""
from __future__ import annotations

import re

ID_WORDS = {"yang", "dan", "dengan", "untuk", "pada", "dari", "ini", "penelitian", "adalah", "dalam",
            "tidak", "dapat", "hasil", "sebanyak", "terhadap", "menunjukkan", "oleh", "bahwa"}
EN_WORDS = {"the", "and", "with", "for", "from", "this", "study", "that", "were", "was", "results",
            "are", "our", "we", "which"}

_ABBR = re.compile(r"(?:\b(?:e\.g|i\.e|et al|al|fig|figs|eq|eqs|vs|no|vol|dr|prof|approx|cf|ref|refs|dkk|hal)\.|\b[A-Z]\.)$", re.I)


def detect_language(text: str) -> str:
    words = re.findall(r"[a-z]+", text.lower())[:6000]
    ids = sum(w in ID_WORDS for w in words)
    ens = sum(w in EN_WORDS for w in words)
    return "id" if ids > ens else "en"


def sentences(text: str):
    """Yield (start, end, sentence) with offsets into the original text."""
    start = 0
    for m in re.finditer(r"[.!?](?=\s+[\"'(\[]?[A-Z0-9χ])", text):
        end = m.end()
        if _ABBR.search(text[start:end]):
            continue
        yield start, end, text[start:end]
        start = end
        while start < len(text) and text[start].isspace():
            start += 1
    if start < len(text):
        yield start, len(text), text[start:]


def sentence_at(text: str, pos: int):
    for s, e, t in sentences(text):
        if s <= pos < e:
            return s, e, t
    return max(0, pos - 100), min(len(text), pos + 150), text[max(0, pos - 100):pos + 150]


def normalize_numbers(text: str, language: str) -> str:
    """Length-preserving normalization so character offsets stay valid.

    Indonesian manuscripts use a decimal comma; convert it to a point, but never inside
    square brackets (numeric citation lists such as [1,2])."""
    text = text.replace("−", "-").replace("\u00a0", " ")
    if language != "id":
        return text
    spans = [m.span() for m in re.finditer(r"\[[^\]]*\]", text)]

    def repl(m):
        if any(a <= m.start() < b for a, b in spans):
            return m.group(0)
        thousands = re.fullmatch(r"[1-9]\d{0,2},\d{3}", m.group(0))
        if thousands and not re.search(r"[=<>≤≥]\s*-?$", text[:m.start()]):
            return m.group(0)
        return m.group(0).replace(",", ".")

    text = re.sub(r"(?<!\d)(?<!\d,)\d+,\d+(?!\d|,\d)", repl, text)
    # "p = ,376": a decimal comma without a leading zero, only directly after a comparison sign
    return re.sub(r"([=<>≤≥]\s?),(?=\d)", r"\1.", text)


def to_int(s: str) -> int:
    return int(re.sub(r"[.,\s]", "", s))


def decimals(s: str) -> int:
    return len(s.split(".")[1]) if "." in s else 0


INT = r"(?<![\d.,])(?:\d{1,3}(?:[,.]\d{3})+|\d+)(?![\d]|[.,]\d)"
NUM = r"(?<![\w.])-?(?:\d+(?:\.\d+)?|\.\d+)"
