# RBI test questions

Put the questions in `eval/questions/rbi.jsonl`, one JSON object per line. Write them by hand from the RBI documents (you, plus at least 15 from a classmate). They must not come from the system's own answers.

The file stays out of git if it quotes RBI text. Because `eval/questions/rbi.jsonl` is ignored, keep a private backup.

## Fields

| field | meaning |
|---|---|
| `id` | unique, e.g. `q001` |
| `question` | English question |
| `as_of_date` | `YYYY-MM-DD`, the date the question is about |
| `expected_answer` | short answer; it is scored by checking whether this text appears in the system's answer, ignoring case and punctuation. Leave it empty for unanswerable questions |
| `required_clause_ids` | every clause needed, as `"<ref_no>:<para_no>"`, e.g. `"RBI/DOR/2025-26/185:5(11)"`. Use `[]` for unanswerable questions |
| `hops` | 1, 2, or 3 and more = number of documents or links needed; 0 = unanswerable |
| `split` | `tune` or `heldout` (half of each group is held out) |

Example (made-up content):

    {"id": "q001", "question": "What is the widget cap on 2 Jan 2026?", "as_of_date": "2026-01-02", "expected_answer": "5 per day", "required_clause_ids": ["RBI/X/1:4"], "hops": 1, "split": "tune"}

## Target mix (about 100)

| group | number of questions |
|---|---|
| one hop | 30 |
| two hops | 30 |
| three or more hops | 25 |
| unanswerable | 15 |

Half of each group is `heldout`.

## Commands

    python -m src.evaluate.questions check                  # counts per split and group, finds errors
    python -m src.evaluate.score --dataset rbi --methods 1 2 # tuning half only
    python -m src.evaluate.final                            # held-out half, ONCE, in phase 4

Held-out questions can only be loaded by `src/evaluate/final.py`, and a test enforces this.
