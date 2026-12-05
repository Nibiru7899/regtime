"""Phase 1 score: compare the parser's raw changes with your hand-marked gold file.

A gold change counts as correct when an extracted change has the same
amendment_ref, change_type and para_no (spaces ignored), and for inserts the
same anchor_para. Scoring uses the raw parser output, before corrections.

Run: python -m src.evaluate.check_changes
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

from src import config

GOLD_MIN = 50


def _key(row: dict[str, str]) -> tuple[str, str, str, str]:
    norm = lambda s: (s or "").replace(" ", "").strip()
    anchor = norm(row.get("anchor_para")) if row["change_type"] == "insert" else ""
    return (row["amendment_ref"].strip(), row["change_type"].strip(), norm(row["para_no"]), anchor)


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def score(gold_path: Path = config.GOLD_CHANGES,
          extracted_path: Path = config.EXTRACTED_CHANGES) -> tuple[int, int, list, list]:
    """Return (correct, gold_total, missed_rows, extra_rows)."""
    gold = _read(gold_path)
    extracted = Counter(_key(r) for r in _read(extracted_path))
    correct, missed = 0, []
    for row in gold:
        k = _key(row)
        if extracted[k] > 0:
            extracted[k] -= 1
            correct += 1
        else:
            missed.append(row)
    extra = [k for k, n in extracted.items() for _ in range(n)]
    return correct, len(gold), missed, extra


def main() -> int:
    """Print the score, every miss and every extra; exit 0 only on a pass."""
    for p in (config.GOLD_CHANGES, config.EXTRACTED_CHANGES):
        if not p.exists():
            print(f"missing {p}")
            return 2
    correct, total, missed, extra = score()
    print(f"Correct: {correct}/{total} hand-checked changes")
    for row in missed:
        print(f"  MISSED  {row['amendment_ref']} {row['change_type']} {row['para_no']} {row.get('notes', '')}")
    for k in extra:
        print(f"  EXTRA   {k[0]} {k[1]} {k[2]}")
    if total < GOLD_MIN:
        print(f"Gold file has {total} rows; phase 1 needs at least {GOLD_MIN}.")
        return 1
    if correct >= config.PASS_CHANGES:
        print("PASS")
        return 0
    if correct < config.FALLBACK_BELOW:
        print(f"Below {config.FALLBACK_BELOW}: fall back to marking links by hand on a smaller set.")
    else:
        print("Not yet a pass: fix patterns or add corrections, then re-run.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
