"""No held-out question is used by tuning code (runtime guard + source scan)."""

import json
import re
from pathlib import Path

import pytest

from src.evaluate.questions import HeldOutError, load_questions

ROOT = Path(__file__).resolve().parents[1]


def _write(tmp_path: Path) -> Path:
    rows = [
        {"id": "t1", "question": "What is the widget cap?", "as_of_date": "2026-01-02",
         "expected_answer": "5", "required_clause_ids": ["X/1:4"], "hops": 1, "split": "tune"},
        {"id": "h1", "question": "What is the gadget cap?", "as_of_date": "2026-01-02",
         "expected_answer": "7", "required_clause_ids": ["X/1:8"], "hops": 1, "split": "heldout"},
        {"id": "u1", "question": "What is the sprocket cap?", "as_of_date": "2026-01-02",
         "expected_answer": "", "required_clause_ids": [], "hops": 0, "split": "tune"},
    ]
    p = tmp_path / "q.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    return p


def test_tune_split_never_contains_heldout(tmp_path):
    qs = load_questions("tune", _write(tmp_path))
    assert [q.id for q in qs] == ["t1", "u1"] and qs[1].unanswerable


def test_heldout_needs_explicit_permission(tmp_path):
    p = _write(tmp_path)
    with pytest.raises(HeldOutError):
        load_questions("heldout", p)
    assert [q.id for q in load_questions("heldout", p, allow_heldout=True)] == ["h1"]


def test_only_final_py_may_load_heldout():
    """Scan the source: allow_heldout=True and split 'heldout' appear only in final.py."""
    offenders = []
    for path in (ROOT / "src").rglob("*.py"):
        rel = path.relative_to(ROOT).as_posix()
        if rel in ("src/evaluate/final.py", "src/evaluate/questions.py"):
            continue
        text = path.read_text(encoding="utf-8")
        if re.search(r"allow_heldout\s*=\s*True", text) or re.search(r"load_questions\(\s*[\"']heldout", text):
            offenders.append(rel)
    assert offenders == []
