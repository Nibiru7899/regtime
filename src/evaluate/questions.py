"""Load and check the RBI test questions (eval/questions/rbi.jsonl, written by hand).

Held-out questions can only be loaded with allow_heldout=True, which only
src/evaluate/final.py passes (a test checks this). Tuning code asks for
split="tune".

Run: python -m src.evaluate.questions check
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from src import config

FIELDS = ("id", "question", "as_of_date", "expected_answer", "required_clause_ids", "hops", "split")
SPLITS = ("tune", "heldout")


class HeldOutError(PermissionError):
    """Held-out questions requested outside the one final scoring run."""


@dataclass(frozen=True)
class Question:
    """One RBI test question."""

    id: str
    question: str
    as_of: date
    expected_answer: str
    required_clause_ids: tuple[str, ...]
    hops: int          # 0 = unanswerable (the system should refuse)
    split: str

    @property
    def unanswerable(self) -> bool:
        return self.hops == 0 or not self.required_clause_ids


def _parse(line_no: int, raw: dict) -> Question:
    missing = [f for f in FIELDS if f not in raw]
    if missing:
        raise ValueError(f"line {line_no}: missing {missing}")
    if raw["split"] not in SPLITS:
        raise ValueError(f"line {line_no}: split must be one of {SPLITS}")
    return Question(str(raw["id"]), raw["question"].strip(), date.fromisoformat(raw["as_of_date"]),
                    str(raw["expected_answer"]).strip(), tuple(raw["required_clause_ids"]),
                    int(raw["hops"]), raw["split"])


def load_questions(split: str, path: Path = config.QUESTIONS_RBI, allow_heldout: bool = False) -> list[Question]:
    """Questions of one split. split='heldout' needs allow_heldout=True (final scoring only)."""
    if split not in SPLITS:
        raise ValueError(f"split must be one of {SPLITS}")
    if split == "heldout" and not allow_heldout:
        raise HeldOutError("held-out questions are scored once, by src.evaluate.final only")
    if not path.exists():
        raise FileNotFoundError(f"{path} not found; see eval/questions/README.md")
    out = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.strip():
            q = _parse(n, json.loads(line))
            if q.split == split:
                out.append(q)
    return out


def check(path: Path = config.QUESTIONS_RBI) -> int:
    """Validate the file and print counts per split and hop group (no question text shown)."""
    if not path.exists():
        print(f"{path} not found; see eval/questions/README.md")
        return 1
    counts: Counter = Counter()
    ids: set[str] = set()
    problems = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            q = _parse(n, json.loads(line))
        except (ValueError, json.JSONDecodeError) as e:
            problems.append(str(e))
            continue
        if q.id in ids:
            problems.append(f"line {n}: duplicate id {q.id}")
        ids.add(q.id)
        group = "unanswerable" if q.unanswerable else ("3+" if q.hops >= 3 else str(q.hops))
        counts[(q.split, group)] += 1
    for p in problems:
        print("PROBLEM", p)
    for (split, group), n in sorted(counts.items()):
        print(f"{split:8s} hops={group:13s} {n}")
    print(f"total {sum(counts.values())}, problems {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(check() if sys.argv[1:] == ["check"] else (print("usage: python -m src.evaluate.questions check") or 2))
