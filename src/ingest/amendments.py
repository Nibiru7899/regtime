"""Turn amendment wording into structured changes.

Recognised wording (common Indian drafting style; extend the patterns when
real amendments show other forms, and record misses in corrections.csv):

    replace      "paragraph 5(11) shall be substituted with/by the following: ..."
                 "for paragraph 5(11), the following shall be substituted: ..."
    amend_words  "in paragraph 5(11), for the words 'A', the words 'B' shall be substituted"
    delete       "paragraph 5(11) shall be deleted/omitted"
    insert       "after paragraph 5(11), the following paragraph shall be inserted: (11A) ..."

Paragraph references may be chained: "clause (i) of sub-paragraph (a) of
paragraph 5(11)" -> "5(11)(a)(i)". Anything not understood is reported as
unparsed, never guessed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

CHANGE_TYPES = ("replace", "amend_words", "delete", "insert")

_UNIT = r"(?:paragraph|sub-paragraph|clause|sub-clause|item|para)"
_PARA = r"\d+[A-Z]{0,3}(?:\s*\([0-9A-Za-z]+\))*"
_TOK = r"\([0-9A-Za-z]+\)"
# e.g. "clause (i) of sub-paragraph (a) of paragraph 5(11)" or "paragraph 5(11)(a)"
REF = rf"(?:{_UNIT}\s+{_TOK}\s+of\s+)*{_UNIT}\s+{_PARA}"
_Q = r"[\"'“”‘’]"

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("amend_words", re.compile(
        rf"in\s+(?P<ref>{REF})\s*,?\s*for\s+the\s+words?\s+{_Q}(?P<old>.+?){_Q}\s*,?\s*"
        rf"the\s+words?\s+{_Q}(?P<new>.+?){_Q}\s+shall\s+be\s+substituted", re.I | re.S)),
    ("replace", re.compile(
        rf"(?P<ref>{REF})\s+shall\s+be\s+substituted\s+(?:with|by)\s+the\s+following", re.I)),
    ("replace", re.compile(
        rf"for\s+(?:the\s+existing\s+)?(?P<ref>{REF})\s*,?\s*the\s+following\s+shall\s+be\s+substituted", re.I)),
    ("delete", re.compile(
        rf"(?P<ref>{REF})\s+shall\s+be\s+(?:deleted|omitted)", re.I)),
    ("insert", re.compile(
        rf"after\s+(?P<ref>{REF})\s*,?\s*the\s+following\s+(?:new\s+)?{_UNIT}s?"
        rf"(?:\s+(?P<newref>{_PARA}|{_TOK}))?\s+shall\s+be\s+inserted", re.I)),
]


@dataclass
class Change:
    """One change an amendment makes to a target Direction."""

    amendment_ref: str
    target_ref: str
    change_type: str
    para_no: str
    anchor_para: str = ""
    new_text: str = ""
    old_words: str = ""
    new_words: str = ""
    source: str = field(default="", repr=False)  # the instruction as written


def resolve_ref(ref: str) -> str:
    """'clause (i) of sub-paragraph (a) of paragraph 5(11)' -> '5(11)(a)(i)'."""
    ref = re.sub(r"\s+", " ", ref.strip())
    parts = re.split(r"\s+of\s+", ref, flags=re.I)
    base = re.sub(rf"^{_UNIT}\s+", "", parts[-1], flags=re.I).replace(" ", "")
    for inner in reversed(parts[:-1]):
        base += re.sub(rf"^{_UNIT}\s+", "", inner, flags=re.I).replace(" ", "")
    return base


def _strip_new_text(text: str) -> str:
    """Tidy the text that follows an instruction: drop ':' and outer quotes."""
    text = text.strip().lstrip(":-–— ").strip()
    # Drop the list number of the NEXT instruction, e.g. "... text.' 2." or "(iii)".
    text = re.sub(r"\s*(?:\d+\.|\([0-9a-z]+\))\s*$", "", text).strip()
    if len(text) >= 2 and text[0] in "\"'“‘" and text[-1] in "\"'”’":
        text = text[1:-1].strip()
    return text


def _sibling_para(anchor: str, label: str) -> str:
    """Build the new paragraph number from the anchor and an inserted label.

    anchor '5(11)', label '(11A)' -> '5(11A)'; anchor '219', label '219A' -> '219A'.
    """
    label = label.replace(" ", "")
    if not label.startswith("("):
        return label
    m = re.match(r"^(.*)(\([^)]+\))$", anchor)
    parent = m[1] if m else anchor
    return parent + label


_LEADING_MARKER = re.compile(rf"^(?:{_PARA}\.|{_TOK})\s*")


def parse_amendment(amendment_ref: str, target_ref: str, text: str) -> tuple[list[Change], list[str]]:
    """Find every change instruction in an amendment's text.

    Returns (changes, unparsed) where unparsed lists sentences that mention
    "substituted/deleted/omitted/inserted" but matched no pattern.
    """
    flat = re.sub(r"\s+", " ", text)
    hits: list[tuple[int, int, str, re.Match[str]]] = []
    for kind, pat in PATTERNS:
        for m in pat.finditer(flat):
            if any(s <= m.start() < e for s, e, _, _ in hits):
                continue  # already covered by an earlier, more specific pattern
            hits.append((m.start(), m.end(), kind, m))
    hits.sort(key=lambda h: h[0])

    changes: list[Change] = []
    for i, (start, end, kind, m) in enumerate(hits):
        para = resolve_ref(m["ref"])
        next_start = hits[i + 1][0] if i + 1 < len(hits) else len(flat)
        tail = _strip_new_text(flat[end:next_start])
        ch = Change(amendment_ref, target_ref, kind, para, source=flat[start:end])
        if kind == "amend_words":
            ch.old_words, ch.new_words = m["old"].strip(), m["new"].strip()
        elif kind == "replace":
            ch.new_text = _LEADING_MARKER.sub("", tail, count=1)
        elif kind == "insert":
            ch.anchor_para = para
            label = m["newref"]
            if not label:
                lead = _LEADING_MARKER.match(tail)
                label = lead.group(0).strip().rstrip(".") if lead else ""
            ch.para_no = _sibling_para(para, label) if label else ""
            ch.new_text = _LEADING_MARKER.sub("", tail, count=1)
        changes.append(ch)

    unparsed = []
    covered = [(s, e) for s, e, _, _ in hits]
    for sm in re.finditer(r"[^.;]*\b(?:substituted|deleted|omitted|inserted)\b[^.;]*", flat, re.I):
        if not any(s <= sm.end() and sm.start() <= e for s, e in covered):
            unparsed.append(sm.group(0).strip())
    return changes, unparsed
