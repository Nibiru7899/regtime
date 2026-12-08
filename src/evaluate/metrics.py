"""Scoring helpers: answer matching and per-question metrics."""

from __future__ import annotations

import re
import string
from collections import Counter


def normalize(text: str) -> str:
    """Lower-case, drop punctuation, articles and extra spaces (SQuAD-style)."""
    text = text.lower()
    text = "".join(ch for ch in text if ch not in set(string.punctuation) | {"‘", "’", "“", "”"})
    text = re.sub(r"\b(a|an|the)\b", " ", text)
    return " ".join(text.split())


def exact_match(prediction: str, golds: list[str]) -> bool:
    """Normalised prediction equals any gold answer."""
    p = normalize(prediction)
    return any(p == normalize(g) for g in golds if g)


def contains_match(prediction: str, golds: list[str]) -> bool:
    """A normalised gold answer appears inside the normalised prediction (our answers are sentences)."""
    p = normalize(prediction)
    return any(normalize(g) and normalize(g) in p for g in golds)


def f1(prediction: str, golds: list[str]) -> float:
    """Best token-overlap F1 against the gold answers."""
    best = 0.0
    p_tokens = normalize(prediction).split()
    for g in golds:
        g_tokens = normalize(g).split()
        common = Counter(p_tokens) & Counter(g_tokens)
        same = sum(common.values())
        if same:
            prec, rec = same / len(p_tokens), same / len(g_tokens)
            best = max(best, 2 * prec * rec / (prec + rec))
    return best


def gold_word_recall(prediction: str, golds: list[str]) -> float:
    """Best share of a gold answer's content words found in the prediction (catches 'CFJC-TV' for
    'CFJC-TV in Kamloops' half-way; reported next to the strict contains-match, not instead of it)."""
    p = set(normalize(prediction).split())
    best = 0.0
    for g in golds:
        words = [w for w in normalize(g).split() if w not in _FILLER] or normalize(g).split()
        if words:
            best = max(best, sum(w in p for w in words) / len(words))
    return best


_FILLER = {"in", "of", "on", "at", "to", "and", "or", "for", "by", "from"}


def all_retrieved(required: list[str], retrieved: list[str]) -> bool:
    """Every required id was retrieved at some point."""
    return set(required) <= set(retrieved)


def refusal_outcome(expected_refusal: bool, refused: bool) -> str:
    """correct_refusal / wrong_refusal / missed_refusal / answered."""
    if expected_refusal:
        return "correct_refusal" if refused else "missed_refusal"
    return "wrong_refusal" if refused else "answered"
