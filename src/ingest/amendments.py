"""Turn amendment wording into structured changes.

Change types and the counting rules the gold file follows:
    replace      a paragraph, or a whole chapter (para_no "Chapter V"), substituted
    amend_words  some words in a paragraph substituted
    delete       a paragraph deleted (a chapter deleted "except ..." gives one row per
                 paragraph actually deleted, see expand_changes)
    insert       one row per new paragraph or definition (a new chapter or section
                 gives one row per top-level paragraph in it; an annex is "Annex-V")
    append       an Explanation / proviso / note added to a paragraph

Recognised wording (found in the SFB Credit Facilities amendments):
    In paragraph 4(1) of 'Chapter I' ..., the following modifications shall be effected:   (context)
    In 'Chapter II - ...' of the Directions, the following amendments shall be effected:   (context)
    Sub-paragraph (vii) shall be substituted with the following: ...   (relative to the context)
    paragraph 137A shall be substituted with the following paragraph, namely: ...
    for paragraph 7, the following shall be substituted: ...
    In paragraph 3(1), for the words "A", the words "B" shall be substituted
    Sub-paragraph 5(12) shall be deleted / omitted
    All Sections and Paragraphs - except Section M ... and Paragraphs 197 ... - shall be deleted
    After sub-paragraph 13, the following sub-paragraph shall be inserted: (14) ...
    The following sub-paragraphs shall be inserted: (va) ... (vb) ...
    Following definitions shall be inserted after sub-para 4(1)(xv) ... - (xv)(A) ...
    A new Section 'Q. ...' shall be inserted after paragraph 201 as given below: ...
    A new Chapter 'XIA - ...' shall be inserted as given below: ...
    After Chapter II of the Directions, a new Chapter IIA shall be inserted as below: ...
    Chapter V - ... of the Directions shall be deleted, and substituted with a new chapter as under: ...
    'Annex V' as placed in Annexure to this Amendment Directions shall be inserted ...
    In paragraph 78, an Explanation shall be added as under: ...

Anything not understood is reported as unparsed, never guessed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

from src.ingest.clauses import Clause, parent_para, split_clauses, stack_for

CHANGE_TYPES = ("replace", "amend_words", "delete", "insert", "append")

_UNIT = r"(?:sub-paragraph|sub-para|paragraph|para|sub-clause|clause|item)"
_PARA = r"\d+(?-i:[A-Z]{0,3})(?:\s*\([0-9A-Za-z]+\))*"  # suffix letters are capitals even under re.I
_TOK = r"\([0-9A-Za-z]+\)(?:\s*\([0-9A-Za-z]+\))*"
# "clause (i) of sub-paragraph (a) of paragraph 5(11)", "paragraph 5(11)(a)", or relative "Sub-paragraph (vii)"
REF = rf"(?:{_UNIT}\s+{_TOK}\s+of\s+)*{_UNIT}\s+(?:{_PARA}|{_TOK})"
_Q = r"[\"'“”‘’]"
_QT = r"[‘'\"“’][^’'\"”‘]{1,150}[’'\"”]"  # a quoted title
_CHAP = r"Chapter\s+[IVXL]+[A-Z]?"
_INTRO = r"(?:\s+as\s+(?:under|follows|given\s+below|below))?(?:\s*,?\s*namely)?\s*[:–-]?"
_SB = r"shall\s+be"

PATTERNS: list[tuple[str, re.Pattern[str]]] = [(k, re.compile(p, re.I)) for k, p in [
    ("context", rf"\bIn\s+(?:(?P<ref>{REF})(?:\s+of\s+{_QT})?|{_QT})(?:\s+of\s+the\s+Directions)?\s*,?\s*"
                rf"the\s+following\s+(?:modifications|amendments|changes)\s+{_SB}\s+(?:effected|made)\s*:?"),
    ("amend_words", rf"\bIn\s+(?P<ref>{REF})\s*,?\s*for\s+the\s+words?\s+{_Q}(?P<old>.+?){_Q}\s*,?\s*"
                    rf"the\s+words?\s+{_Q}(?P<new>.+?){_Q}\s+{_SB}\s+substituted"),
    ("append", rf"\bIn\s+(?P<ref>{REF})\s*,?\s*(?:an?\s+|the\s+following\s+)?(?:Explanation|proviso|note)s?\s+"
               rf"{_SB}\s+(?:added|inserted)(?:\s+at\s+the\s+end)?{_INTRO}"),
    ("replace_chapter", rf"(?P<chap>{_CHAP})\b[^:.]{{0,100}}?\s+of\s+the\s+Directions\s+{_SB}\s+(?:deleted|repealed)"
                        rf"\s*,?\s*and\s+substituted\s+(?:with|by)\s+a\s+new\s+chapter{_INTRO}"),
    ("delete_except", rf"All\s+Sections\s+and\s+Paragraphs\s*[–-]\s*except\s+(?P<exc>[\s\S]+?)\s*[–-]\s*{_SB}\s+(?:deleted|omitted)\.?"),
    ("insert_block", rf"\bA\s+new\s+(?P<what>Section|Chapter)\s+{_QT}\s+{_SB}\s+inserted"
                     rf"(?:\s+after\s+(?:(?P<ref>{REF})|(?P<chap>{_CHAP})))?{_INTRO}"),
    ("insert_block", rf"\bAfter\s+(?P<chap>{_CHAP})\s+of\s+the\s+Directions\s*,?\s*a\s+new\s+(?P<what>Chapter)\s+"
                     rf"[IVXL]+[A-Z]?\s+{_SB}\s+inserted{_INTRO}"),
    ("insert_after", rf"\bAfter\s+(?P<ref>{REF})\s*,?\s*the\s+following\s+(?:new\s+)?{_UNIT}s?"
                     rf"(?:\s+(?P<newref>{_PARA}|{_TOK}))?\s+{_SB}\s+inserted{_INTRO}"),
    ("insert_list", rf"\b(?:The\s+)?following\s+(?:new\s+)?(?:definitions?|{_UNIT}s?)\s+{_SB}\s+inserted"
                    rf"(?:\s+after\s+(?P<ref>{REF}))?[^:–]{{0,100}}?[:–]"),
    ("insert_annex", rf"{_Q}?(?P<annex>Annex\s*[-–]?\s*[IVXL]+){_Q}?\s+as\s+placed\s+in\s+(?:the\s+)?Annexure\s+to\s+"
                     rf"(?:this|these)\s+Amendment\s+Directions?\s+{_SB}\s+inserted(?:\s+in\s+the\s+Directions)?\.?"),
    ("replace", rf"(?P<ref>{REF})\s+{_SB}\s+substituted\s+(?:with|by)\s+the\s+following(?:\s+{_UNIT}s?)?{_INTRO}"),
    ("replace", rf"\bfor\s+(?:the\s+existing\s+)?(?P<ref>{REF})\s*,?\s*the\s+following\s+{_SB}\s+substituted{_INTRO}"),
    ("delete", rf"(?P<ref>{REF})\s+{_SB}\s+(?:deleted|omitted)\.?"),
]]

# The amendment's own closing words, e.g. "4. The above amendments shall come into force ...".
_TERMINATOR = re.compile(r"(?m)^\s*\d+\.\s+(?:The\s+above|These)\b[^.]{0,150}?\bcomes?\s+into\s+(?:force|effect)", re.I)
_ANNEXURE = re.compile(r"(?m)^\s*Annexure\s*$")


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
    new_clauses: list[Clause] = field(default_factory=list, repr=False)
    except_sections: tuple[str, ...] = ()
    except_paras: tuple[str, ...] = ()


def resolve_ref(ref: str) -> str:
    """'clause (i) of sub-paragraph (a) of paragraph 5(11)' -> '5(11)(a)(i)'."""
    ref = re.sub(r"\s+", " ", ref.strip())
    parts = re.split(r"\s+of\s+", ref, flags=re.I)
    base = re.sub(rf"^{_UNIT}\s+", "", parts[-1], flags=re.I).replace(" ", "")
    for inner in reversed(parts[:-1]):
        base += re.sub(rf"^{_UNIT}\s+", "", inner, flags=re.I).replace(" ", "")
    return base


def _top(para: str) -> str:
    m = re.match(r"^\d+[A-Z]*", para)
    return m[0] if m else ""


def _depth(para: str) -> int:
    return 1 + para.count("(") if _top(para) else 0


def _own_marker(para: str) -> re.Pattern[str]:
    """Regex for a paragraph's own marker at the start of its new text: '137A.' or '(vii)'."""
    if "(" in para:
        return re.compile(r"^\s*" + re.escape(para[para.rindex("("):]) + r"\s*")
    return re.compile(r"^\s*" + re.escape(para) + r"\.\s*")


_LONE_MARKER = re.compile(r"^(?:\d+(?:\(\d+\))?\s*)?(?:\([0-9a-z]+\))?\.?$", re.I)
_NUMBERED_HEADING = re.compile(r"^\d+\.\s+\S.{0,100}[^.]$")


def clean_payload(text: str) -> str:
    """Tidy the new text that follows an instruction.

    Drops the next instruction's list marker ("(ii)", "3(1) (ii)", "4."), a
    numbered heading such as "4. Repeal and substitution of Chapter V", and the
    outer quotes.
    """
    lines = text.strip().lstrip(":–- ").splitlines()
    while lines and (_LONE_MARKER.match(lines[-1].strip()) or _NUMBERED_HEADING.match(lines[-1].strip())
                     or lines[-1].strip() in {"“", "”", '"', "'"}):
        lines.pop()
    out = "\n".join(l.strip() for l in lines).strip()
    out = re.sub(r"^[“\"'‘’]\s*", "", out)
    out = re.sub(r"\s*[”\"'’“]+$", "", out)
    return out


def _fragment(target: str, text: str, under: str = "", chapter: str = "", relaxed: bool = True) -> list[Clause]:
    """Parse new text, optionally as the body of / items under paragraph `under`."""
    clauses = split_clauses(target, text, start_stack=stack_for(under) if under else None,
                            relaxed=relaxed, chapter=chapter)
    return [c for c in clauses if c.para_no != "preamble"]


def _group_items(clauses: list[Clause], depth: int) -> list[tuple[str, list[Clause]]]:
    """Group parsed new clauses into one item per clause at `depth` (with its children).

    A chapter heading clause joins the next item. An empty item whose only
    content is one child (e.g. "(xv)" + "(A) ...") becomes that child.
    """
    groups: list[tuple[str, list[Clause]]] = []
    pending: list[Clause] = []
    for c in clauses:
        d = _depth(c.para_no)
        if d == 0:  # chapter heading or annex
            pending.append(c)
            continue
        if d == depth:
            groups.append((c.para_no, pending + [c]))
            pending = []
        elif groups:
            head, members = groups[-1]
            head_clause = members[-1] if len(members) and members[-1].para_no == head else None
            if head_clause and not head_clause.text and d == depth + 1 and c.para_no.startswith(head + "("):
                groups[-1] = (c.para_no, members[:-1] + [c])  # "(xv)" was only a prefix
            else:
                members.append(c)
    return groups


def _chapter_of(m: re.Match[str]) -> str:
    cm = re.search(r"Chapter\s+([IVXL]+[A-Z]?)\b", m.group(0))
    return cm[1] if cm else ""


def _annex_label(s: str) -> str:
    return "Annex-" + re.sub(r"^Annex\s*[-–]?\s*", "", s.strip(), flags=re.I)


def parse_amendment(amendment_ref: str, target_ref: str, text: str) -> tuple[list[Change], list[str]]:
    """Find every change instruction in an amendment's text.

    Returns (changes, unparsed). Unparsed lists instruction-like sentences no
    pattern understood, and instructions whose paragraph could not be resolved.
    """
    hits: list[tuple[int, int, str, re.Match[str]]] = []
    for kind, pat in PATTERNS:
        for m in pat.finditer(text):
            if any(s <= m.start() < e or m.start() <= s < m.end() for s, e, _, _ in hits):
                continue  # already covered by an earlier, more specific pattern
            hits.append((m.start(), m.end(), kind, m))
    hits.sort(key=lambda h: h[0])

    end_of_ops = len(text)
    annexure = ""
    if hits:
        term = _TERMINATOR.search(text, hits[0][1])
        if term:
            end_of_ops = term.start()
            am = _ANNEXURE.search(text, term.start())
            annexure = text[am.end():].strip() if am else ""
        hits = [h for h in hits if h[0] < end_of_ops]

    changes: list[Change] = []
    unparsed: list[str] = []
    ctx_para = ctx_chapter = last_para = ""

    def resolve(ref: str) -> str:
        p = resolve_ref(ref)
        unit_sub = re.match(r"^sub-para", ref.strip(), re.I) is not None
        if p.startswith("("):  # relative: "Sub-paragraph (vii)" inside "In paragraph 4(1) ..."
            return ctx_para + p if ctx_para else ""
        if unit_sub and re.fullmatch(r"\d+", p):  # "sub-paragraph 13" next to "5(12)" means 5(13)
            base = ctx_para or _top(last_para)
            return f"{base}({p})" if base else ""
        return p

    for i, (start, end, kind, m) in enumerate(hits):
        next_start = hits[i + 1][0] if i + 1 < len(hits) else end_of_ops
        payload = clean_payload(text[end:next_start])
        source = re.sub(r"\s+", " ", m.group(0)).strip()
        new: list[Change] = []

        def add(change_type: str, para: str, **kw) -> None:
            new.append(Change(amendment_ref, target_ref, change_type, para, source=source, **kw))

        if kind == "context":
            ctx_para = resolve(m["ref"]) if m["ref"] else ""
            ctx_chapter = _chapter_of(m) or ctx_chapter
            continue
        ref = m.groupdict().get("ref")
        para = resolve(ref) if ref else ""
        if ref and not para:
            unparsed.append(f"cannot resolve {ref!r} (no context paragraph): {source}")
            continue

        if kind == "amend_words":
            add("amend_words", para, old_words=m["old"].strip(), new_words=m["new"].strip())
        elif kind == "append":
            add("append", para, new_text=re.sub(r"\s+", " ", payload))
        elif kind == "delete":
            add("delete", para)
        elif kind == "replace":
            body = _own_marker(para).sub("", payload, count=1)
            add("replace", para, new_clauses=_fragment(target_ref, body, under=para, chapter=ctx_chapter))
        elif kind == "replace_chapter":
            label = _chapter_of(m)
            add("replace", f"Chapter {label}",
                new_clauses=_fragment(target_ref, payload, chapter=label, relaxed=False))
        elif kind == "delete_except":
            if not ctx_chapter:
                unparsed.append(f"chapter-wide delete without a chapter: {source}")
                continue
            exc = m["exc"]
            add("delete", f"Chapter {ctx_chapter}",
                except_sections=tuple(re.findall(r"Section\s+([A-Z])\b", exc)),
                except_paras=tuple(re.findall(r"\b(\d+[A-Z]*)\b", re.sub(r"Section\s+[A-Z]\b", "", exc))))
        elif kind == "insert_block":
            chapter = ctx_chapter if m["what"].lower() == "section" else ""
            anchor = para or (f"Chapter {m['chap'].split()[-1]}" if m["chap"] else "")
            for head, members in _group_items(_fragment(target_ref, payload, chapter=chapter, relaxed=False), 1):
                add("insert", head, anchor_para=anchor, new_clauses=members)
                anchor = head
        elif kind == "insert_after":
            parent = parent_para(para)
            if m["newref"]:
                label = m["newref"].replace(" ", "")
                new_para = label if not label.startswith("(") else parent + label
                body = _own_marker(new_para).sub("", payload, count=1)
                add("insert", new_para, anchor_para=para,
                    new_clauses=_fragment(target_ref, body, under=new_para, chapter=ctx_chapter))
            else:
                anchor = para
                for head, members in _group_items(_fragment(target_ref, payload, under=parent, chapter=ctx_chapter),
                                                  _depth(para)):
                    add("insert", head, anchor_para=anchor, new_clauses=members)
                    anchor = head
        elif kind == "insert_list":
            parent = parent_para(para) if para else ctx_para
            if not parent:
                unparsed.append(f"insert without a parent paragraph: {source}")
                continue
            anchor = para
            for head, members in _group_items(_fragment(target_ref, payload, under=parent, chapter=ctx_chapter),
                                              _depth(parent) + 1):
                add("insert", head, anchor_para=anchor, new_clauses=members)
                anchor = head
        elif kind == "insert_annex":
            label = _annex_label(m["annex"])
            if not annexure:
                unparsed.append(f"annex text not found: {source}")
                continue
            add("insert", label, new_clauses=[Clause(target_ref, label, re.sub(r"\s+", " ", annexure), 0)])

        if not new:
            unparsed.append(f"no new paragraphs found in the text after: {source}")
        for ch in new:
            if not ch.new_text and ch.new_clauses:
                ch.new_text = " ".join(f"[{c.para_no}] {c.text}" for c in ch.new_clauses)
            if _top(ch.para_no):
                last_para = ch.para_no
        changes += new

    covered = [(s, e) for s, e, _, _ in hits]
    flat_ops = text[:end_of_ops]
    # Only sentences that read like instructions ("... shall be deleted"), not text that happens
    # to contain "substituted", are reported.
    for sm in re.finditer(r"[^.;:]*\bshall\s+be\s+(?:substituted|deleted|omitted|inserted|added|replaced)\b[^.;:]*",
                          flat_ops, re.I):
        if not any(s < sm.end() and sm.start() < e for s, e in covered):
            unparsed.append(re.sub(r"\s+", " ", sm.group(0)).strip())
    return changes, unparsed


def expand_changes(changes: list[Change], base: dict[str, list[Clause]]) -> list[Change]:
    """Turn a chapter-wide 'delete except ...' into one delete per paragraph deleted.

    Needs the target Direction's clauses (with chapter and section). A chapter
    replaced as a whole stays one change.
    """
    out: list[Change] = []
    for ch in changes:
        if ch.change_type == "delete" and ch.para_no.startswith("Chapter "):
            chapter = ch.para_no.split()[-1]
            for c in base.get(ch.target_ref, []):
                if (c.chapter == chapter and re.fullmatch(r"\d+[A-Z]*", c.para_no)
                        and c.section not in ch.except_sections and c.para_no not in ch.except_paras):
                    out.append(replace(ch, para_no=c.para_no, except_sections=(), except_paras=()))
        else:
            out.append(ch)
    return out
