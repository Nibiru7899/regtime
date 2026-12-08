"""Score the RBI held-out half ONCE (phase 4). Refuses to run a second time.

Run: python -m src.evaluate.final --methods 1 2 3 4

This is the only module allowed to load held-out questions. It writes
runs/HELDOUT_SCORED before scoring, so the held-out half cannot be used to
tune and re-score.
"""

from __future__ import annotations

import argparse
import sys
import time

from src import config


def main() -> int:
    """CLI entry point."""
    p = argparse.ArgumentParser(description="Score the held-out RBI questions once")
    p.add_argument("--methods", type=int, nargs="+", default=[1, 2, 3, 4])
    args = p.parse_args()
    if config.HELDOUT_DONE.exists():
        print(f"Held-out set already scored ({config.HELDOUT_DONE.read_text().strip()}); not running again.")
        return 1
    from src.evaluate.questions import load_questions
    from src.evaluate.score import run
    questions = load_questions("heldout", allow_heldout=True)
    config.RUNS_DIR.mkdir(exist_ok=True)
    config.HELDOUT_DONE.write_text(f"scored {time.strftime('%Y-%m-%d %H:%M:%S')}, methods {args.methods}\n")
    print(run("rbi", args.methods, None, questions=questions, tag="HELDOUT"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
