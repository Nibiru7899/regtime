"""Old/new view: word diff and picking the version in force (made-up text)."""

from datetime import date

from src.diff import clause_view, word_diff

V = [
    {"version_id": "X/1:4@2025-01-01", "valid_from": date(2025, 1, 1), "valid_to": date(2026, 4, 1),
     "text": "Widgets are capped at 5 per day."},
    {"version_id": "X/1:4@2026-04-01", "valid_from": date(2026, 4, 1), "valid_to": None,
     "text": "Widgets are capped at 7 per day."},
]


def test_word_diff_marks_only_the_changed_word():
    segs = word_diff(V[0]["text"], V[1]["text"])
    assert ("del", "5") in segs and ("ins", "7") in segs
    assert "".join(t for op, t in segs if op != "del") == V[1]["text"]
    assert "".join(t for op, t in segs if op != "ins") == V[0]["text"]


def test_clause_view_uses_version_in_force_at_boundaries():
    assert clause_view(V, date(2026, 3, 31))["in_force"]["version_id"].endswith("2025-01-01")
    on_day = clause_view(V, date(2026, 4, 1))
    assert on_day["in_force"]["version_id"].endswith("2026-04-01")
    assert on_day["previous"]["version_id"].endswith("2025-01-01") and on_day["diff"]
    assert clause_view(V, date(2024, 12, 31))["in_force"] is None
    assert clause_view(V)["in_force"]["version_id"].endswith("2026-04-01")


def test_deleted_clause_has_no_version_in_force():
    deleted = [dict(V[0])]
    assert clause_view(deleted, date(2026, 4, 1))["in_force"] is None
