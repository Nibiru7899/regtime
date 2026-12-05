"""Extract plain text from downloaded PDF or HTML files.

PDF: PyMuPDF (`pymupdf.open`, `page.get_text("text")`).
HTML: BeautifulSoup with the built-in html.parser.
The output keeps one line per source line, so the clause splitter can see
paragraph markers at line starts. Raw files are never modified.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pymupdf
from bs4 import BeautifulSoup

_PAGE_NO = re.compile(r"^(?:page\s+)?\d+(?:\s+of\s+\d+)?$", re.I)


def pdf_text(path: Path) -> str:
    """Text of every page, in order."""
    with pymupdf.open(path) as doc:
        return "\n".join(page.get_text("text") for page in doc)


def html_text(path: Path) -> str:
    """Visible text of an HTML page, one block per line."""
    soup = BeautifulSoup(path.read_bytes(), "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return soup.get_text("\n")


def _running_headers(lines: list[str]) -> set[str]:
    """A full Direction title repeated on 3+ pages is a page header, not text."""
    title = re.compile(r"^Reserve Bank of India \(.+\).*Directions, \d{4}\S*(?:\s*\(Revised\))?$")
    counts = Counter(lines)
    return {l for l, n in counts.items() if n >= 3 and title.match(l)}


def normalise(text: str) -> str:
    """Clean extracted text: spaces, page numbers, running headers, broken hyphenation."""
    text = text.replace(" ", " ").replace("​", "").replace("\r", "")
    cleaned = [re.sub(r"[ \t]+", " ", raw).strip() for raw in text.split("\n")]
    headers = _running_headers(cleaned)
    lines: list[str] = []
    for line in cleaned:
        if not line or _PAGE_NO.match(line) or line in headers:
            continue
        # A word split at a line end ("sub-" / "paragraph") is rejoined, keeping the hyphen,
        # because we cannot tell "sub-paragraph" from a split "regu-lation" safely.
        if lines and re.search(r"\w-$", lines[-1]) and line[:1].islower():
            line = lines.pop() + line
        lines.append(line)
    return "\n".join(lines) + "\n"


def extract(path: Path) -> str:
    """Normalised text of a PDF or HTML file."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        raw = pdf_text(path)
    elif suffix in {".html", ".htm", ".aspx"}:
        raw = html_text(path)
    elif suffix == ".txt":
        raw = path.read_text(encoding="utf-8")
    else:
        raise ValueError(f"unsupported file type: {path.name}")
    return normalise(raw)


def safe_name(ref_no: str) -> str:
    """File-system-safe name for a reference number."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", ref_no).strip("_")
