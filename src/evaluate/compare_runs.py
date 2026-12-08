"""Compare two MuSiQue run logs on the same question ids: metrics by hop, stop reasons.

Run: python -m src.evaluate.compare_runs <before.jsonl> <after.jsonl>
"""
import collections
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
from src.evaluate import metrics
from src.evaluate.musique import load_sample, split_of

before_path, after_path = sys.argv[1], sys.argv[2]
qs = {q.id: q for q in load_sample()}
after = [json.loads(l) for l in open(after_path, encoding="utf-8")]
ids = {r["metrics"]["id"] for r in after}
before = [r for r in map(json.loads, open(before_path, encoding="utf-8")) if r["metrics"]["id"] in ids]


def show(name, rows):
    print(f"== {name} (n={len(rows)})")
    by = collections.defaultdict(list)
    for r in rows:
        by[r["metrics"]["hops"]].append(r)
    for h, g in sorted(by.items()) + [("all", rows)]:
        def pct(f):
            return f"{100 * sum(map(f, g)) / len(g):3.0f}%"
        half = lambda r: (not r["result"]["refused"]) and metrics.gold_word_recall(
            r["result"]["answer"], list(qs[r["metrics"]["id"]].answers)) >= 0.5
        print(f"  {h:3s} n={len(g):3d} all-sup={pct(lambda r: r['metrics']['all_required'])} "
              f"in-ctx={pct(lambda r: r['metrics']['in_context'])} correct={pct(lambda r: r['metrics']['answer_correct'])} "
              f"half-gold={pct(half)} F1={sum(r['metrics']['f1'] for r in g) / len(g):.2f} "
              f"refused={sum(r['result']['refused'] for r in g)}")
    print("  stop:", dict(collections.Counter(r["result"]["stop_reason"] for r in rows)))
    print(f"  mean hops={sum(len(r['result']['hops']) for r in rows) / len(rows):.2f} "
          f"s={sum(r['result']['seconds'] for r in rows) / len(rows):.1f} "
          f"tokens={sum(r['result']['tokens'] for r in rows) / len(rows):.0f}")


show("before (method 3, original)", before)
show("after (method 3, fixes)", after)
reviewed = re.findall(r"^## \d+\. (\S+)", open(r"D:\project\regtime\eval\reviews\musique_m3_failures.md",
                                                encoding="utf-8").read(), re.M)
print("reviewed cases by split:", collections.Counter(split_of(i) for i in reviewed))
