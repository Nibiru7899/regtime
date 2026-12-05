"""Extract links between clauses and documents.

Link types (see context.md):
    amends / deletes / inserts  from an amendment to the target clause (built from Change objects)
    refers_to                   a clause mentions another paragraph or another Direction by title
    defines                     a definition clause -> a clause that uses the defined term

A reference that cannot be matched to a known clause or document is returned
as unresolved, with the reason. Nothing is guessed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from src.ingest.amendments import REF, Change, resolve_ref
from src.ingest.clauses import Clause

CHANGE_LINK = {"replace": "amends", "amend_words": "amends", "append": "amends",
               "delete": "deletes", "insert": "inserts"}

_REF_RE = re.compile(REF, re.I)
# A Direction title ends with "Directions, <year>" (or "Direction, <year>").
_TITLE_RE = re.compile(r"(?:Reserve Bank of India|Master Direction)[^.;]{5,200}?Directions?,\s*\d{4}")
_DEF_RE = re.compile(r"^[\"“']([^\"”']{2,80})[\"”']\s+(?:means|includes|shall mean)\b", re.I)


@dataclass(frozen=True)
class Link:
    """One edge of the document graph."""

    from_clause: str
    to_clause_or_doc: str
    type: str


@dataclass(frozen=True)
class Unresolved:
    """A reference we could not match."""

    from_clause: str
    mention: str
    reason: str


def _norm_title(t: str) -> str:
    t = t.replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", t).strip().lower()


def change_links(changes: list[Change]) -> list[Link]:
    """amends / deletes / inserts links from an amendment document to target clauses."""
    return [
        Link(c.amendment_ref, f"{c.target_ref}:{c.para_no}", CHANGE_LINK[c.change_type])
        for c in changes if c.para_no
    ]


def reference_links(clauses: list[Clause], known_clause_ids: set[str],
                    titles: dict[str, str]) -> tuple[list[Link], list[Unresolved]]:
    """refers_to links from clause text.

    `titles` maps a document title -> ref_no (from the manifest). Paragraph
    mentions are resolved inside the clause's own document. A mention such as
    "paragraph 3 of the X Directions, 2025" is resolved in that document.
    """
    norm_titles = {_norm_title(t): ref for t, ref in titles.items()}
    links: list[Link] = []
    unresolved: list[Unresolved] = []
    for c in clauses:
        seen: set[str] = set()
        title_spans = []
        for tm in _TITLE_RE.finditer(c.text):
            title_spans.append((tm.start(), tm.end(), tm.group(0)))
            ref = _match_title(tm.group(0), norm_titles)
            if ref is None:
                unresolved.append(Unresolved(c.clause_id, tm.group(0), "title not in manifest"))
            elif ref != c.ref_no and ref not in seen:
                links.append(Link(c.clause_id, ref, "refers_to"))
                seen.add(ref)
        for rm in _REF_RE.finditer(c.text):
            para = resolve_ref(rm.group(0))
            if para.startswith("("):  # "sub-paragraph (3)" inside paragraph 80 means 80(3)
                top = re.match(r"^\d+[A-Z]*", c.para_no)
                if not top:
                    continue
                para = top[0] + para
            doc = c.ref_no
            after = c.text[rm.end():rm.end() + 250]
            om = re.match(r"\s+of\s+(?:the\s+)?(.+)", after)
            if om:
                for s, e, title in title_spans:
                    if s >= rm.end() and s - rm.end() < 15:
                        doc = _match_title(title, norm_titles) or ""
                        break
            target = f"{doc}:{para}"
            if not doc:
                unresolved.append(Unresolved(c.clause_id, rm.group(0), "document title not in manifest"))
            elif target == c.clause_id or target in seen:
                continue
            elif target in known_clause_ids:
                links.append(Link(c.clause_id, target, "refers_to"))
                seen.add(target)
            else:
                unresolved.append(Unresolved(c.clause_id, rm.group(0), f"no clause {target}"))
    return links, unresolved


def _match_title(mention: str, norm_titles: dict[str, str]) -> str | None:
    """Exact match after normalising; also allows a manifest title to end the mention."""
    m = _norm_title(mention)
    if m in norm_titles:
        return norm_titles[m]
    for t, ref in norm_titles.items():
        if m.endswith(t) or t.endswith(m):
            return ref
    return None


def definition_links(clauses: list[Clause]) -> list[Link]:
    """defines links: definition clause -> every clause in the same document using the term."""
    defs: dict[tuple[str, str], str] = {}
    for c in clauses:
        m = _DEF_RE.match(c.text)
        if m:
            defs[(c.ref_no, m[1].strip())] = c.clause_id
    links = []
    for (ref, term), def_id in defs.items():
        pat = re.compile(rf"\b{re.escape(term)}(?:s|es)?\b", re.I)  # allow plurals
        for c in clauses:
            if c.ref_no == ref and c.clause_id != def_id and pat.search(c.text):
                links.append(Link(def_id, c.clause_id, "defines"))
    return links
