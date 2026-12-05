"""Build dated clause versions by applying amendments in effective-date order.

A version is in force on date d when  valid_from <= d < valid_to
(valid_to None = still in force). Early adoption is kept as a flag on the
document; versions use the effective date that applies to everyone.

A change that cannot be applied (target missing, words not found, paragraph
already exists) is returned as an error and leaves the text unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date

from src.ingest.amendments import Change
from src.ingest.clauses import Clause, split_clauses, stack_for


@dataclass(frozen=True)
class ClauseVersion:
    """The text of one clause over one date range."""

    ref_no: str
    para_no: str
    text: str
    valid_from: date
    valid_to: date | None
    source_ref: str  # document that produced this text (the Direction or an amendment)
    chapter: str = ""
    section: str = ""

    @property
    def clause_id(self) -> str:
        return f"{self.ref_no}:{self.para_no}"

    @property
    def version_id(self) -> str:
        return f"{self.clause_id}@{self.valid_from.isoformat()}"


def in_force(v: ClauseVersion, on: date) -> bool:
    """True if the version applies on date `on` (half-open interval)."""
    return v.valid_from <= on and (v.valid_to is None or on < v.valid_to)


def as_of(versions: list[ClauseVersion], on: date) -> list[ClauseVersion]:
    """All versions in force on a date."""
    return [v for v in versions if in_force(v, on)]


def _in_subtree(para: str, root: str) -> bool:
    """'5(11)(a)' is in the subtree of '5(11)'; '5(11A)' and '5(1)' are not of each other."""
    return para == root or para.startswith(root + "(")


@dataclass(frozen=True)
class DatedChange:
    """A change plus the date it takes effect."""

    change: Change
    effective: date


def build_versions(base: list[Clause], base_effective: date,
                   changes: list[DatedChange]) -> tuple[list[ClauseVersion], list[str]]:
    """Start from a Direction's clauses and apply dated changes in order."""
    versions: list[ClauseVersion] = [
        ClauseVersion(c.ref_no, c.para_no, c.text, base_effective, None, c.ref_no, c.chapter, c.section)
        for c in base
    ]
    errors: list[str] = []

    def live(ref: str, test) -> list[int]:
        return [i for i, v in enumerate(versions) if v.ref_no == ref and v.valid_to is None and test(v)]

    def close(idx: list[int], d: date) -> None:
        for i in idx:
            versions[i] = replace(versions[i], valid_to=d)

    def add(ref: str, clauses: list[Clause], d: date, src: str, chapter: str, section: str) -> None:
        for c in clauses:
            versions.append(ClauseVersion(ref, c.para_no, c.text, d, None, src,
                                          c.chapter or chapter, c.section or section))

    def new_clauses(ch: Change) -> list[Clause]:
        if ch.new_clauses:
            return ch.new_clauses
        return split_clauses(ch.target_ref, ch.new_text, start_stack=stack_for(ch.para_no), relaxed=True)

    for dc in sorted(changes, key=lambda x: x.effective):  # stable: keeps document order on ties
        ch, d = dc.change, dc.effective
        ref = ch.target_ref
        where = f"{ch.amendment_ref} {ch.change_type} {ref}:{ch.para_no or '?'}"
        if not ch.para_no:
            errors.append(f"{where}: paragraph number not found")
            continue

        if ch.para_no.startswith("Chapter ") and ch.change_type == "replace":
            chapter = ch.para_no.split()[-1]
            targets = live(ref, lambda v: v.chapter == chapter)
            if not targets:
                errors.append(f"{where}: no clauses in force in that chapter")
                continue
            close(targets, d)
            add(ref, new_clauses(ch), d, ch.amendment_ref, chapter, "")
            continue

        targets = live(ref, lambda v: _in_subtree(v.para_no, ch.para_no))
        own = [i for i in targets if versions[i].para_no == ch.para_no]

        if ch.change_type == "insert":
            parts = new_clauses(ch)
            clash = [c.para_no for c in parts if live(ref, lambda v, p=c.para_no: v.para_no == p)]
            if own or clash:
                errors.append(f"{where}: paragraph already exists ({', '.join(clash) or ch.para_no})")
                continue
            anchor = live(ref, lambda v: v.para_no == ch.anchor_para) if ch.anchor_para else []
            near = versions[anchor[0]] if anchor else None
            add(ref, parts, d, ch.amendment_ref, near.chapter if near else "", near.section if near else "")
            continue
        if not own:
            errors.append(f"{where}: no clause in force to change")
            continue
        target = versions[own[0]]
        if ch.change_type == "delete":
            close(targets, d)
        elif ch.change_type == "replace":
            close(targets, d)
            add(ref, new_clauses(ch), d, ch.amendment_ref, target.chapter, target.section)
        elif ch.change_type == "append":
            close(own, d)
            versions.append(replace(target, text=f"{target.text} {ch.new_text}".strip(),
                                    valid_from=d, valid_to=None, source_ref=ch.amendment_ref))
        elif ch.change_type == "amend_words":
            hits = [i for i in targets if ch.old_words in versions[i].text]
            if not hits:
                errors.append(f"{where}: words {ch.old_words!r} not found")
                continue
            for i in hits:
                old = versions[i]
                versions[i] = replace(old, valid_to=d)
                versions.append(replace(old, text=old.text.replace(ch.old_words, ch.new_words),
                                        valid_from=d, valid_to=None, source_ref=ch.amendment_ref))
        else:
            errors.append(f"{where}: unknown change type")
    return versions, errors
