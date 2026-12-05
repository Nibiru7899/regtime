"""Split the plain text of a Direction into numbered clauses with stable IDs.

Numbering levels, outermost first (any level may be skipped):
    num        "5."     -> para_no "5"
    paren_num  "(11)"   -> "5(11)"
    alpha      "(a)"    -> "5(11)(a)"
    roman      "(i)"    -> "5(11)(a)(i)"

Each clause keeps only its own text (up to its first child), so a whole
paragraph is the clause plus every clause whose para_no starts with it.
A line that looks like a marker but breaks the numbering order is treated as
ordinary text, so that wrapped sentences such as "...see\n5. of..." do not
start false clauses.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, replace
from pathlib import Path

LEVELS = ("num", "paren_num", "alpha", "roman")

NUM_RE = re.compile(r"^(\d+)([A-Z]{0,3})\.\s+(.*)$")
PAREN_RE = re.compile(r"^\((\d+)([A-Z]{0,3})\)\s*(.*)$")
LETTER_RE = re.compile(r"^\(([a-z]{1,6})\)\s*(.*)$")
ROMAN_RE = re.compile(r"^[ivxl]+$")
ROMAN_VALUES = {"i": 1, "v": 5, "x": 10, "l": 50}


@dataclass(frozen=True)
class Clause:
    """One numbered unit of a document."""

    ref_no: str
    para_no: str
    text: str
    order: int  # position in the document, for stable output

    @property
    def clause_id(self) -> str:
        """Stable ID: '<ref_no>:<para_no>'."""
        return f"{self.ref_no}:{self.para_no}"


def roman_to_int(s: str) -> int:
    """Convert a lower-case roman numeral (i..l range) to an int."""
    total = 0
    for i, ch in enumerate(s):
        v = ROMAN_VALUES[ch]
        if i + 1 < len(s) and ROMAN_VALUES[s[i + 1]] > v:
            total -= v
        else:
            total += v
    return total


def _letter_key(s: str) -> tuple[int, str]:
    return (len(s), s)


def _next_letter(s: str) -> str | None:
    if len(s) == 1 and s < "z":
        return chr(ord(s) + 1)
    return None


@dataclass
class _Frame:
    level: str
    label: str  # how it appears in para_no, e.g. "11" or "a"
    key: tuple  # sort key used to check that siblings go up


def _first_key(level: str) -> tuple:
    return {"num": (1, ""), "paren_num": (1, ""), "alpha": (1, "a"), "roman": (1,)}[level]


def _classify(line: str, stack: list[_Frame]) -> tuple[str, str, tuple, str] | None:
    """Return (level, label, key, rest_of_line) if the line starts a clause."""
    m = NUM_RE.match(line)
    if m:
        return "num", m[1] + m[2], (int(m[1]), m[2]), m[3]
    m = PAREN_RE.match(line)
    if m:
        return "paren_num", m[1] + m[2], (int(m[1]), m[2]), m[3]
    m = LETTER_RE.match(line)
    if not m:
        return None
    tok, rest = m[1], m[2]
    levels = {f.level: f for f in stack}
    alpha_ok = "alpha" in levels and _next_letter(levels["alpha"].label) == tok
    if ROMAN_RE.match(tok):
        # "(i)" right after "(h)" is a letter; otherwise roman wins when it fits.
        if alpha_ok:
            return "alpha", tok, _letter_key(tok), rest
        return "roman", tok, (roman_to_int(tok),), rest
    if len(tok) > 2:
        return None  # e.g. "(see)" is text, not a marker
    return "alpha", tok, _letter_key(tok), rest


def _accept(level: str, key: tuple, stack: list[_Frame]) -> int | None:
    """Return the stack depth to cut to before pushing, or None to reject."""
    for depth, frame in enumerate(stack):
        if frame.level == level:
            return depth if key > frame.key else None
    # New, deeper level: must start at its first value, and be deeper than the top.
    if stack and LEVELS.index(level) < LEVELS.index(stack[-1].level):
        return None
    if level != "num" and key != _first_key(level):
        return None
    if level == "num" and stack:
        return None  # a num level always exists once started
    return len(stack)


def _para_no(stack: list[_Frame]) -> str:
    parts = []
    for f in stack:
        parts.append(f.label if f.level == "num" else f"({f.label})")
    return "".join(parts)


def split_clauses(ref_no: str, text: str, start_stack: list[_Frame] | None = None,
                  start_order: int = 0) -> list[Clause]:
    """Split document text into clauses.

    `start_stack` lets an amendment's new text be parsed as the body of an
    existing paragraph (used by versions.py): text before the first marker
    belongs to that paragraph and markers nest under it. Without it, text
    before the first marker becomes a clause with para_no 'preamble'.
    """
    stack: list[_Frame] = list(start_stack or [])
    clauses: list[Clause] = []
    current_no = _para_no(stack) if stack else "preamble"
    buf: list[str] = []
    order = start_order

    def flush() -> None:
        nonlocal order
        body = " ".join(buf).strip()
        if body or current_no != "preamble":
            clauses.append(Clause(ref_no, current_no, body, order))
            order += 1
        buf.clear()

    for raw in text.splitlines():
        line = raw.strip()
        while line:
            hit = _classify(line, stack)
            depth = _accept(hit[0], hit[2], stack) if hit else None
            if hit is None or depth is None:
                buf.append(line)
                break
            level, label, key, rest = hit
            flush()
            del stack[depth:]
            stack.append(_Frame(level, label, key))
            current_no = _para_no(stack)
            line = rest.strip()  # the rest may itself open a child, e.g. "5. (1) ..."
    flush()
    return clauses


def stack_for(para_no: str) -> list[_Frame]:
    """Rebuild the numbering stack of a para_no such as '5(11)(a)' (parent context)."""
    frames: list[_Frame] = []
    m = re.match(r"^(\d+)([A-Z]{0,3})", para_no)
    if not m:
        raise ValueError(f"bad para_no: {para_no}")
    frames.append(_Frame("num", m[1] + m[2], (int(m[1]), m[2])))
    for tok in re.findall(r"\(([^)]+)\)", para_no[m.end():]):
        pm = re.match(r"^(\d+)([A-Z]{0,3})$", tok)
        if pm:
            frames.append(_Frame("paren_num", tok, (int(pm[1]), pm[2])))
        elif ROMAN_RE.match(tok) and frames[-1].level == "alpha":
            frames.append(_Frame("roman", tok, (roman_to_int(tok),)))
        else:
            frames.append(_Frame("alpha", tok, _letter_key(tok)))
    return frames


def load_corrections(path: Path) -> list[dict[str, str]]:
    """Read data/corrections.csv (empty list if missing)."""
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def apply_corrections(clauses: list[Clause], corrections: list[dict[str, str]]) -> list[Clause]:
    """Apply hand fixes: rename a para_no, or replace a piece of text in a clause."""
    out = []
    for c in clauses:
        for fix in corrections:
            if fix["ref_no"] != c.ref_no or fix["para_no"] != c.para_no:
                continue
            if fix["field"] == "para_no" and fix["wrong"] == c.para_no:
                c = replace(c, para_no=fix["right"])
            elif fix["field"] == "text" and fix["wrong"] in c.text:
                c = replace(c, text=c.text.replace(fix["wrong"], fix["right"]))
        out.append(c)
    return out
