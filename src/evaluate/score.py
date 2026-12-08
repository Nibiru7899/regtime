"""Score methods on the RBI tuning half or the MuSiQue sample; print the table by hop count.

Run:
    python -m src.evaluate.score --dataset rbi --methods 1 2 3 4
    python -m src.evaluate.score --dataset musique --methods 1 2 3 --limit 50

Every answer is logged to runs/<time>_<dataset>_m<method>.jsonl (question id,
retrieved ids, citations, hop trace, time, tokens); the table is also written
to runs/<time>_<dataset>_summary.md. Held-out RBI questions are never loaded
here (see final.py).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

from src import config
from src.evaluate import metrics
from src.qa import METHODS, ask
from src.retrieve.store import Store


def score_rbi_question(q, result, store: Store) -> dict:
    """Metrics for one RBI question."""
    expected_refusal = q.unanswerable
    in_force = store.in_force_versions(list(result.versions), q.as_of) if result.versions else {}
    return {
        "id": q.id, "hops": "unanswerable" if expected_refusal else ("3+" if q.hops >= 3 else str(q.hops)),
        "all_required": None if expected_refusal else metrics.all_retrieved(list(q.required_clause_ids),
                                                                            result.retrieved),
        "in_context": None if expected_refusal else metrics.all_retrieved(list(q.required_clause_ids),
                                                                          result.context),
        "answer_correct": None if expected_refusal else (not result.refused and metrics.contains_match(
            result.answer, [q.expected_answer])),
        "correct_version": all(in_force.get(c) == v for c, v in result.versions.items()),
        "refusal": metrics.refusal_outcome(expected_refusal, result.refused),
        "seconds": result.seconds, "tokens": result.tokens,
    }


def score_musique_question(q, result) -> dict:
    """Metrics for one MuSiQue question."""
    return {
        "id": q.id, "hops": f"{q.hops}" if q.hops < 4 else "4+",
        "all_required": metrics.all_retrieved(list(q.supporting), result.retrieved),
        "in_context": metrics.all_retrieved(list(q.supporting), result.context),
        "answer_correct": not result.refused and metrics.contains_match(result.answer, list(q.answers)),
        "f1": metrics.f1(result.answer, list(q.answers)) if not result.refused else 0.0,
        "half_gold": not result.refused and metrics.gold_word_recall(result.answer, list(q.answers)) >= 0.5,
        "correct_version": None,
        "refusal": metrics.refusal_outcome(False, result.refused),
        "seconds": result.seconds, "tokens": result.tokens,
    }


def _pct(values: list) -> str:
    vals = [v for v in values if v is not None]
    return f"{100 * sum(vals) / len(vals):.0f}% ({sum(vals)}/{len(vals)})" if vals else "-"


def _mean(values: list) -> str:
    vals = [v for v in values if v is not None]
    return f"{sum(vals) / len(vals):.2f}" if vals else "-"


def table(rows_by_method: dict[int, list[dict]]) -> str:
    """Markdown table: one row per method x hop group, plus failures."""
    lines = ["| method | hops | n | all required retrieved | all required in answer context | answer correct | half of gold words | "
             "F1 | right version | correct refusals | wrong refusals | missed refusals | s / question | "
             "tokens / question |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    fails = []
    for m, rows in rows_by_method.items():
        groups = defaultdict(list)
        for r in rows:
            groups[r["hops"]].append(r)
        for hop in sorted(groups) + ["all"]:
            g = rows if hop == "all" else groups[hop]
            ref = [r["refusal"] for r in g]
            lines.append(
                f"| {m} {METHODS[m]} | {hop} | {len(g)} | {_pct([r['all_required'] for r in g])} | "
                f"{_pct([r['in_context'] for r in g])} | {_pct([r['answer_correct'] for r in g])} | "
                f"{_pct([r.get('half_gold') for r in g])} | "
                f"{_mean([r.get('f1') for r in g])} | {_pct([r['correct_version'] for r in g])} | "
                f"{ref.count('correct_refusal')} | {ref.count('wrong_refusal')} | {ref.count('missed_refusal')} | "
                f"{sum(r['seconds'] for r in g) / max(len(g), 1):.1f} | "
                f"{sum(r['tokens'] for r in g) / max(len(g), 1):.0f} |")
        missed = [r["id"] for r in rows if r["all_required"] is False]
        wrong = [r["id"] for r in rows if r["answer_correct"] is False]
        fails.append(f"- method {m}: required passages missed for {missed or 'none'}; "
                     f"answer wrong for {wrong or 'none'}")
    return "\n".join(lines + ["", "Failures:"] + fails)


def run(dataset: str, methods: list[int], limit: int | None, questions=None, tag: str = "",
        split: str = "all") -> str:
    """Run and log every question for every method; return the markdown table."""
    if dataset == "rbi":
        from src.evaluate.questions import load_questions
        questions = questions if questions is not None else load_questions("tune")
        corpus = "rbi"
    else:
        from src.evaluate.musique import CORPUS, load_sample
        if 4 in methods:
            raise SystemExit("method 4 follows RBI document links; MuSiQue has none (methods 1-3 only)")
        questions = questions if questions is not None else load_sample(split)
        corpus = CORPUS
    questions = questions[:limit] if limit else questions
    config.RUNS_DIR.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S") + (f"_{tag}" if tag else "")
    store = Store(corpus)
    rows_by_method: dict[int, list[dict]] = {}
    try:
        for m in methods:
            rows = []
            log_path = config.RUNS_DIR / f"{stamp}_{dataset}_m{m}.jsonl"
            with log_path.open("w", encoding="utf-8") as log:
                for i, q in enumerate(questions, start=1):
                    as_of = q.as_of if dataset == "rbi" else None
                    result = ask(q.question, as_of, m, store=store)
                    row = score_rbi_question(q, result, store) if dataset == "rbi" else score_musique_question(q, result)
                    rows.append(row)
                    log.write(json.dumps({"metrics": row, "result": result.to_dict()}) + "\n")
                    print(f"  method {m}: {i}/{len(questions)} {q.id} "
                          f"{'refused' if result.refused else 'answered'} {result.seconds:.1f}s", file=sys.stderr)
            rows_by_method[m] = rows
    finally:
        store.close()
    md = table(rows_by_method)
    (config.RUNS_DIR / f"{stamp}_{dataset}_summary.md").write_text(
        f"# {dataset} {tag or 'tuning'} run {stamp}\n\nModel: {config.LLM_MODEL}; embeddings "
        f"{config.EMBEDDING_MODEL}; reranker {config.RERANKER_MODEL}; top-k {config.TOP_K}\n\n{md}\n",
        encoding="utf-8")
    return md


def main() -> int:
    """CLI entry point."""
    p = argparse.ArgumentParser(description="Score retrieval/answer methods")
    p.add_argument("--dataset", choices=["rbi", "musique"], default="rbi")
    p.add_argument("--methods", type=int, nargs="+", default=[1, 2])
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--split", choices=["all", "tune", "test"], default="all",
                   help="MuSiQue only: tune = develop on it, test = report on it")
    p.add_argument("--tag", default="", help="label added to the run file names")
    args = p.parse_args()
    tag = args.tag or (f"mq-{args.split}" if args.dataset == "musique" and args.split != "all" else "")
    print(run(args.dataset, args.methods, args.limit, tag=tag, split=args.split))
    return 0


if __name__ == "__main__":
    sys.exit(main())
