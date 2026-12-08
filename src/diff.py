"""Word-level difference between two versions of a clause (for the old/new view)."""

from __future__ import annotations

import difflib
import re


def word_diff(old: str, new: str) -> list[tuple[str, str]]:
    """Segments (op, text) with op in 'same', 'del', 'ins'; joining same+ins gives `new`."""
    a, b = re.findall(r"\S+|\s+", old), re.findall(r"\S+|\s+", new)
    out: list[tuple[str, str]] = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op == "equal":
            out.append(("same", "".join(a[i1:i2])))
            continue
        if i2 > i1:
            out.append(("del", "".join(a[i1:i2])))
        if j2 > j1:
            out.append(("ins", "".join(b[j1:j2])))
    return out


def clause_view(versions: list[dict], as_of=None) -> dict:
    """The version in force on as_of (or the latest), the one before it, and the diff between them."""
    if not versions:
        return {"in_force": None, "previous": None, "diff": []}
    idx = len(versions) - 1
    if as_of is not None:
        idx = next((i for i, v in enumerate(versions)
                    if v["valid_from"] <= as_of and (v["valid_to"] is None or as_of < v["valid_to"])), -1)
        if idx == -1:
            return {"in_force": None, "previous": None, "diff": []}
    cur = versions[idx]
    prev = versions[idx - 1] if idx > 0 else None
    return {"in_force": cur, "previous": prev,
            "diff": word_diff(prev["text"], cur["text"]) if prev else []}
