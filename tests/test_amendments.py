"""Amendment wording -> change type and paragraph. Made-up text, not RBI text."""

import pytest

from src.ingest.amendments import parse_amendment, resolve_ref

A, T = "AMD/1", "DIR/1"


def _one(text):
    changes, unparsed = parse_amendment(A, T, text)
    assert unparsed == []
    assert len(changes) == 1
    return changes[0]


@pytest.mark.parametrize("ref,expected", [
    ("paragraph 5(11)", "5(11)"),
    ("paragraph 5 (11) (a)", "5(11)(a)"),
    ("sub-paragraph (a) of paragraph 5(11)", "5(11)(a)"),
    ("clause (i) of sub-paragraph (a) of paragraph 5(11)", "5(11)(a)(i)"),
    ("paragraph 219J", "219J"),
])
def test_resolve_ref(ref, expected):
    assert resolve_ref(ref) == expected


def test_replace_with_following():
    ch = _one("Paragraph 5(11) shall be substituted with the following: "
              "\"(11) A lender shall lend at most 20 widgets.\"")
    assert (ch.change_type, ch.para_no) == ("replace", "5(11)")
    assert ch.new_text == "A lender shall lend at most 20 widgets."


def test_replace_for_form():
    ch = _one("For the existing paragraph 7, the following shall be substituted: '7. New widget rule.'")
    assert (ch.change_type, ch.para_no, ch.new_text) == ("replace", "7", "New widget rule.")


def test_amend_words():
    ch = _one("In paragraph 3(1), for the words \"10 widgets\", the words \"12 widgets\" shall be substituted.")
    assert (ch.change_type, ch.para_no) == ("amend_words", "3(1)")
    assert (ch.old_words, ch.new_words) == ("10 widgets", "12 widgets")


@pytest.mark.parametrize("verb", ["deleted", "omitted"])
def test_delete(verb):
    ch = _one(f"Clause (b) of paragraph 3(1) shall be {verb}.")
    assert (ch.change_type, ch.para_no) == ("delete", "3(1)(b)")


def test_insert_label_in_new_text():
    ch = _one("After paragraph 5(11), the following sub-paragraph shall be inserted: "
              "\"(11A) Gadget loans are allowed.\"")
    assert (ch.change_type, ch.anchor_para, ch.para_no) == ("insert", "5(11)", "5(11A)")
    assert ch.new_text == "Gadget loans are allowed."


def test_insert_label_in_instruction():
    ch = _one("After paragraph 219, the following new paragraph 219A shall be inserted: 'Widget audits.'")
    assert (ch.anchor_para, ch.para_no, ch.new_text) == ("219", "219A", "Widget audits.")


def test_several_numbered_instructions():
    text = """
    1. Paragraph 2 shall be substituted with the following:
       "2. Widgets are devices."
    2. In paragraph 3(1), for the words "a person", the words "any person" shall be substituted.
    3. Paragraph 4 shall be deleted.
    """
    changes, unparsed = parse_amendment(A, T, text)
    assert unparsed == []
    assert [(c.change_type, c.para_no) for c in changes] == [
        ("replace", "2"), ("amend_words", "3(1)"), ("delete", "4")]
    assert changes[0].new_text == "Widgets are devices."
    assert all(c.amendment_ref == A and c.target_ref == T for c in changes)


def test_unknown_wording_is_reported_not_guessed():
    changes, unparsed = parse_amendment(A, T, "The table in Annex 2 shall be replaced and row 3 shall be deleted entirely.")
    assert changes == []
    assert unparsed and "deleted" in unparsed[0]
