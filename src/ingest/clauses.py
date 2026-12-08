"""Split the plain text of a Direction into numbered clauses with stable IDs.

Numbering levels, outermost first (any level may be skipped):
    num        "5."     -> para_no "5"
    paren_num  "(11)"   -> "5(11)"
    alpha      "(a)"    -> "5(11)(a)"
    roman      "(i)"    -> "5(11)(a)(i)"   (also inserted items such as "(va)")
    upper      "(A)"    -> only in amendment text, e.g. "(xv)(A)"

Each clause keeps only its own text (up to its first child), so a whole
paragraph is the clause plus every clause whose para_no starts with it.
A line that looks like a marker but breaks the numbering order is treated as
ordinary text, so that wrapped sentences such as "...see\n5. of..." do not
start false clauses.

Every clause records the chapter ("XI") and section ("Q") it sits in, because
amendments can change whole chapters or sections.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, replace
from pathlib import Path

LEVELS = ("num", "paren_num", "alpha", "roman", "upper")

NUM_RE = re.compile(r"^(\d+)([A-Z]{0,3})\.(?:\s+(.*))?$")  # "4." may sit alone on a line
PAREN_RE = re.compile(r"^\((\d+)([A-Z]{0,3})\)\s*(.*)$")
LETTER_RE = re.compile(r"^\(([a-z]{1,6})\)\s*(.*)$")
UPPER_RE = re.compile(r"^\(([A-Z])\)\s*(.*)$")
ROMAN_RE = re.compile(r"^([ivxl]+)([a-h]{0,2})$")  # "vii", or an inserted "va" / "xxiic"
ROMAN_VALUES = {"i": 1, "v": 5, "x": 10, "l": 50}

# Headings are not part of any paragraph. Table-of-contents lines (dot leaders) are excluded,
# and so are wrapped sentences such as "Chapter XVI of these Directions".
CHAPTER_RE = re.compile(r"^Chapter\s+([IVXL]+[A-Z]?)(?:\([A-Z]\))?(?:\s*[-–:]|\s+(?=[A-Z(])|$)(?!.*\.{4})")
SECTION_RE = re.compile(r"^(?:[A-Z](?:\.\d+)+\.?(?:\s.{0,100})?|[A-Z]\.\s+[A-Z].{0,100}|[A-Z]\.)$")  # "A.1", "Q.3.2 Issue", "B. Applicability", bare "I."
ANNEX_RE = re.compile(r"^Annex(?:ure)?\s*[-–]?\s*([IVXL]+)$")
MAX_JUMP = 25  # a sibling number further ahead than this is text (e.g. a year)


@dataclass(frozen=True)
class Clause:
    """One numbered unit of a document."""

    ref_no: str
    para_no: str
    text: str
    order: int  # position in the document, for stable output
    chapter: str = ""  # e.g. "XI"
    section: str = ""  # e.g. "Q"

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


def _roman_key(tok: str) -> tuple[int, str]:
    m = ROMAN_RE.match(tok)
    assert m
    return (roman_to_int(m[1]), m[2])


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
    return {"num": (1, ""), "paren_num": (1, ""), "alpha": (1, "a"), "roman": (1, ""),
            "upper": (1, "A")}[level]


def _classify(line: str, stack: list[_Frame], relaxed: bool = False) -> tuple[str, str, tuple, str] | None:
    """Return (level, label, key, rest_of_line) if the line starts a clause."""
    m = NUM_RE.match(line)
    if m:
        return "num", m[1] + m[2], (int(m[1]), m[2]), m[3] or ""
    m = PAREN_RE.match(line)
    if m:
        return "paren_num", m[1] + m[2], (int(m[1]), m[2]), m[3]
    if relaxed:
        m = UPPER_RE.match(line)
        if m:
            return "upper", m[1], _letter_key(m[1]), m[2]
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
        return "roman", tok, _roman_key(tok), rest
    if len(tok) > 2:
        return None  # e.g. "(see)" is text, not a marker
    return "alpha", tok, _letter_key(tok), rest


def _accept(level: str, key: tuple, stack: list[_Frame], relaxed: bool = False) -> int | None:
    """Return the stack depth to cut to before pushing, or None to reject.

    `relaxed` is for amendment text, where inserted items such as "(va)" or
    "(14)" do not start at the first value of their level.
    """
    for depth, frame in enumerate(stack):
        if frame.level == level:
            if key <= frame.key:
                return None
            if level in ("num", "paren_num") and key[0] - frame.key[0] > MAX_JUMP:
                return None
            return depth
    if relaxed:
        return len(stack)  # any new level may open, at any value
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
                  start_order: int = 0, relaxed: bool = False, chapter: str = "") -> list[Clause]:
    """Split document text into clauses.

    `start_stack` lets an amendment's new text be parsed as the body of an
    existing paragraph: text before the first marker belongs to that paragraph
    and markers nest under it. Without it, text before the first marker becomes
    a clause with para_no 'preamble'. `relaxed` accepts inserted numbering
    such as "(va)" (see _accept); `chapter` is the chapter the text starts in.

    Headings: a chapter heading and its intro text (before its first paragraph)
    become clause 'Chapter XIII'; section headings ("A.1", "B. Applicability")
    are left out of paragraph text but recorded as the clauses' section. From
    the first "Annex - I" heading on, each annex is one clause ('Annex-I'),
    because annexes restart their numbering.
    """
    stack: list[_Frame] = list(start_stack or [])
    clauses: list[Clause] = []
    current_no = _para_no(stack) if stack else "preamble"
    buf: list[str] = []
    order = start_order
    in_annex = False
    annex_no = ""
    title_next = False
    section = ""
    clause_chapter, clause_section = chapter, section

    def flush() -> None:
        nonlocal order
        body = " ".join(buf).strip()
        optional = current_no == "preamble" or current_no.startswith(("Chapter ", "Annex-"))
        if body or not optional:
            clauses.append(Clause(ref_no, current_no, body, order, clause_chapter, clause_section))
            order += 1
        buf.clear()

    def start(no: str) -> None:
        nonlocal current_no, clause_chapter, clause_section
        flush()
        current_no, clause_chapter, clause_section = no, chapter, section

    for raw in text.splitlines():
        line = raw.strip()
        am = ANNEX_RE.match(line)
        if am:
            chapter = section = ""
            annex_no = f"Annex-{am[1]}"
            start(annex_no)
            in_annex = True
            continue
        if in_annex:
            # Annex numbering restarts, so annexes are split at their section headings instead:
            # "B.6 Guarantees on behalf of ..." -> clause "Annex-IV/B.6".
            if SECTION_RE.match(line) and not NUM_RE.match(line):
                label = line.split()[0].rstrip(".")
                no, n = f"{annex_no}/{label}", 2
                while any(c.para_no == no for c in clauses) or no == current_no:
                    no, n = f"{annex_no}/{label}-{n}", n + 1
                section = label
                start(no)
            buf.append(line)
            continue
        cm = CHAPTER_RE.match(line)
        if cm:
            chapter, section = cm[1], ""
            start(f"Chapter {cm[1]}")
            buf.append(line)  # keep the chapter title as the start of its intro clause
            continue
        if title_next:
            title_next = False
            if len(line) < 80 and not _classify(line, stack) and not line.endswith("."):
                continue  # the title of a bare "A.1" heading on its own line
        if SECTION_RE.match(line) and not NUM_RE.match(line):
            section = line[0]
            title_next = " " not in line  # bare "A.1": its title is on the next line
            continue
        while line:
            hit = _classify(line, stack, relaxed)
            depth = _accept(hit[0], hit[2], stack, relaxed) if hit else None
            if hit is None or depth is None:
                buf.append(line)
                break
            level, label, key, rest = hit
            del stack[depth:]
            stack.append(_Frame(level, label, key))
            start(_para_no(stack))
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
        elif re.fullmatch(r"[A-Z]", tok):
            frames.append(_Frame("upper", tok, _letter_key(tok)))
        elif ROMAN_RE.match(tok) and (frames[-1].level != "alpha" or len(tok) > 1 or tok in "ivxl"):
            frames.append(_Frame("roman", tok, _roman_key(tok)))
        else:
            frames.append(_Frame("alpha", tok, _letter_key(tok)))
    return frames


def parent_para(para_no: str) -> str:
    """'5(11)(a)' -> '5(11)'; '5(11)' -> '5'; '5' -> ''."""
    m = re.match(r"^(.*)\([^()]+\)$", para_no)
    return m[1] if m else ""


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
