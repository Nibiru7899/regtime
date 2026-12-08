"""Pick failures from a scored run for review by hand, spread over hop groups, with a fixed seed.

Run: python -m src.evaluate.failures runs/<stamp>_musique_m3.jsonl --n 20 --out eval/reviews/<name>.md

A failure is a question whose answer was wrong or whose required passages were
not all retrieved (refusals of answerable questions count as wrong). The output
shows, per case: question, gold answer, the system's answer, each hop's
sub-question and what it found, which required passages were missed, and an
empty "cause" line to fill in by hand.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

from src import config


def pick(rows: list[dict], n: int, seed: int = config.SEED) -> list[dict]:
    """Up to n failures, spread across hop groups in proportion to their failure counts."""
    fails = [r for r in rows if r["metrics"]["answer_correct"] is False or r["metrics"]["all_required"] is False]
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in fails:
        groups[r["metrics"]["hops"]].append(r)
    rng = random.Random(seed)
    quota = {g: max(1, round(n * len(v) / len(fails))) for g, v in groups.items()} if fails else {}
    while sum(quota.values()) > n:
        quota[max(quota, key=quota.get)] -= 1
    out = []
    for g in sorted(groups):
        out += rng.sample(groups[g], min(quota[g], len(groups[g])))
    return out


def _musique_info() -> tuple[dict, dict]:
    from src.evaluate.musique import load_sample
    import psycopg
    qs = {q.id: q for q in load_sample()}
    with psycopg.connect(config.DATABASE_URL) as conn:
        titles = dict(conn.execute("SELECT passage_id, title FROM passages").fetchall())
    return qs, titles


def render(cases: list[dict], source: str) -> str:
    """Markdown for the review."""
    qs, titles = _musique_info()
    t = lambda pid: f"{titles.get(pid, '?')} ({pid})"
    out = [f"# Failure review: {source}", "",
           "Cases picked by src.evaluate.failures (seed 42, spread over hop groups). "
           "Questions and passages: MuSiQue, CC BY 4.0.", ""]
    for i, r in enumerate(cases, 1):
        m, res = r["metrics"], r["result"]
        q = qs[m["id"]]
        missed = [p for p in q.supporting if p not in res["retrieved"]]
        dropped = [p for p in q.supporting if p in res["retrieved"] and p not in res["context"]]
        out += [f"## {i}. {m['id']} ({m['hops']} hops)", "",
                f"- Question: {q.question}",
                f"- Gold: {q.answers[0]}",
                f"- Answer: {res['answer'] or '(refused: ' + res['refusal_reason'] + ')'}",
                f"- Correct: {m['answer_correct']}; all supporting retrieved: {m['all_required']}; "
                f"stop: {res['stop_reason']}; {len(res['hops'])} hop(s), {res['tokens']} tokens",
                f"- Supporting: {', '.join(t(p) for p in q.supporting)}",
                f"- Missed: {', '.join(t(p) for p in missed) or 'none'}"
                + (f"; retrieved but not given to the answer step: {', '.join(t(p) for p in dropped)}"
                   if dropped else ""),
                "- Hops:"]
        for h in res["hops"]:
            found = [t(p) for p in h.get("new", []) if p in q.supporting]
            out.append(f"  {h['hop']}. \"{h['sub_question']}\" -> supporting found: {', '.join(found) or 'none'}; "
                       f"plan: {json.dumps(h.get('plan', {}), ensure_ascii=False)}")
        out += ["- Cause: ", ""]
    return "\n".join(out)


def main() -> int:
    """CLI entry point."""
    p = argparse.ArgumentParser(description="Pick failures for review by hand")
    p.add_argument("log", type=Path)
    p.add_argument("--n", type=int, default=20)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    rows = [json.loads(l) for l in a.log.read_text(encoding="utf-8").splitlines() if l.strip()]
    if "musique" not in a.log.name:
        raise SystemExit("only MuSiQue logs for now (RBI review needs the question file)")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(render(pick(rows, a.n), a.log.name) + "\n", encoding="utf-8")
    print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
