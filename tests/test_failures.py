"""Failure picker: only failures, spread over hop groups, same picks for the same seed (made-up rows)."""

from src.evaluate.failures import pick


def _row(i, hops, correct, retrieved):
    return {"metrics": {"id": f"q{i}", "hops": hops, "answer_correct": correct, "all_required": retrieved}}


ROWS = ([_row(i, "2", False, True) for i in range(30)] + [_row(100 + i, "3", True, False) for i in range(10)]
        + [_row(200 + i, "2", True, True) for i in range(50)])


def test_picks_only_failures_in_proportion():
    got = pick(ROWS, 8)
    assert len(got) == 8
    assert all(r["metrics"]["answer_correct"] is False or r["metrics"]["all_required"] is False for r in got)
    assert sum(r["metrics"]["hops"] == "2" for r in got) == 6 and sum(r["metrics"]["hops"] == "3" for r in got) == 2


def test_same_seed_same_cases():
    assert [r["metrics"]["id"] for r in pick(ROWS, 8)] == [r["metrics"]["id"] for r in pick(ROWS, 8)]
