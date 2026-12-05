"""Extract plain text from downloaded PDF or HTML files.

PDF: PyMuPDF (`pymupdf.open`, `page.get_text("text")`).
HTML: BeautifulSoup with the built-in html.parser.
The output keeps one line per source line, so the clause splitter can see
paragraph markers at line starts. Raw files are never modified.
"""

from __future__ import annotations

import re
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


def normalise(text: str) -> str:
    """Clean extracted text: spaces, page numbers, broken hyphenation, blank lines."""
    text = text.replace(" ", " ").replace("​", "").replace("\r", "")
    lines = []
    for raw in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", raw).strip()
        if not line or _PAGE_NO.match(line):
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
