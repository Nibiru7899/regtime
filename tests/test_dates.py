"""Versioning and the date filter at boundary dates. Made-up text."""

from datetime import date

from src.ingest.amendments import Change
from src.ingest.clauses import split_clauses
from src.ingest.versions import DatedChange, as_of, build_versions, in_force

BASE = """\
1. Scope.
2. Limits.
(1) A lender shall not lend more than 10 widgets.
(a) per year;
(b) per person.
(2) Staff are exempt.
3. Reports are yearly.
"""
START = date(2099, 1, 1)
EFF = date(2099, 4, 1)


def _texts(versions, on):
    return {v.para_no: v.text for v in as_of(versions, on)}


def _build(*changes):
    base = split_clauses("D", BASE)
    return build_versions(base, START, [DatedChange(c, EFF) for c in changes])


def test_boundaries_half_open():
    versions, errors = _build(Change("A", "D", "amend_words", "2(1)", old_words="10", new_words="20"))
    assert errors == []
    day_before, day_of = date(2099, 3, 31), EFF
    assert "10 widgets" in _texts(versions, day_before)["2(1)"]
    assert "20 widgets" in _texts(versions, day_of)["2(1)"]
    # Before the Direction itself took effect, nothing is in force.
    assert _texts(versions, date(2098, 12, 31)) == {}
    assert _texts(versions, START)["1"] == "Scope."


def test_old_version_closed_on_effective_date():
    versions, _ = _build(Change("A", "D", "delete", "3"))
    old = [v for v in versions if v.para_no == "3"][0]
    assert old.valid_to == EFF
    assert in_force(old, date(2099, 3, 31)) and not in_force(old, EFF)


def test_replace_drops_children_and_adds_new_ones():
    versions, errors = _build(Change("A", "D", "replace", "2(1)", new_text="New cap of 5 widgets.\n(a) per month."))
    assert errors == []
    after = _texts(versions, EFF)
    assert after["2(1)"] == "New cap of 5 widgets."
    assert after["2(1)(a)"] == "per month."
    assert "2(1)(b)" not in after
    assert after["2(2)"] == "Staff are exempt."  # sibling untouched
    assert "2(1)(b)" in _texts(versions, date(2099, 3, 31))


def test_insert_and_errors():
    versions, errors = _build(
        Change("A", "D", "insert", "2(1A)", anchor_para="2(1)", new_text="Gadgets count as widgets."),
        Change("A", "D", "delete", "9"),
        Change("A", "D", "amend_words", "3", old_words="monthly", new_words="weekly"),
    )
    assert _texts(versions, EFF)["2(1A)"] == "Gadgets count as widgets."
    assert "2(1A)" not in _texts(versions, date(2099, 3, 31))
    assert len(errors) == 2
    assert "no clause in force" in errors[0] and "not found" in errors[1]


def test_version_ids_are_unique():
    versions, _ = _build(Change("A", "D", "replace", "1", new_text="Wider scope."))
    ids = [v.version_id for v in versions]
    assert len(ids) == len(set(ids))
