"""Amendment wording -> change type and paragraph. Made-up text, not RBI text."""

import pytest

from src.ingest.amendments import clean_payload, expand_changes, parse_amendment, resolve_ref
from src.ingest.clauses import split_clauses

A, T = "AMD/1", "DIR/1"
END = "\n9. The above amendments shall come into force from April 1, 2099.\n(Signature)\n"


def _parse(text):
    changes, unparsed = parse_amendment(A, T, text + END)
    assert unparsed == [], unparsed
    return changes


def _rows(changes):
    return [(c.change_type, c.para_no) for c in changes]


def _texts(change):
    return {c.para_no: c.text for c in change.new_clauses}


@pytest.mark.parametrize("ref,expected", [
    ("paragraph 5(11)", "5(11)"),
    ("paragraph 5 (11) (a)", "5(11)(a)"),
    ("sub-paragraph (a) of paragraph 5(11)", "5(11)(a)"),
    ("clause (i) of sub-paragraph (a) of paragraph 5(11)", "5(11)(a)(i)"),
    ("paragraph 219J", "219J"),
    ("sub-para 4(1)(xv)", "4(1)(xv)"),
])
def test_resolve_ref(ref, expected):
    assert resolve_ref(ref) == expected


def test_replace_with_following():
    [ch] = _parse('Paragraph 5(11) shall be substituted with the following:\n"(11) A lender shall lend at most 20 widgets."')
    assert (ch.change_type, ch.para_no) == ("replace", "5(11)")
    assert _texts(ch) == {"5(11)": "A lender shall lend at most 20 widgets."}


def test_replace_paragraph_namely_with_children():
    [ch] = _parse("In 'Chapter IX - Widgets' of the Directions, paragraph 37A shall be substituted with the\n"
                  "following paragraph, namely:\n“37A. Lending to widget trusts\n(1)\nBanks may lend to trusts.\n"
                  "(2) General conditions:\n(i) a policy;\n(ii) a limit.”")
    assert (ch.change_type, ch.para_no) == ("replace", "37A")
    assert _texts(ch) == {"37A": "Lending to widget trusts", "37A(1)": "Banks may lend to trusts.",
                          "37A(2)": "General conditions:", "37A(2)(i)": "a policy;", "37A(2)(ii)": "a limit."}


def test_replace_for_form():
    [ch] = _parse("For the existing paragraph 7, the following shall be substituted: '7. New widget rule.'")
    assert (ch.change_type, ch.para_no) == ("replace", "7")
    assert _texts(ch) == {"7": "New widget rule."}


def test_amend_words():
    [ch] = _parse('In paragraph 3(1), for the words "10 widgets", the words "12 widgets" shall be substituted.')
    assert (ch.change_type, ch.para_no, ch.old_words, ch.new_words) == ("amend_words", "3(1)", "10 widgets", "12 widgets")


@pytest.mark.parametrize("verb", ["deleted", "omitted"])
def test_delete(verb):
    assert _rows(_parse(f"Clause (b) of paragraph 3(1) shall be {verb}.")) == [("delete", "3(1)(b)")]


def test_context_makes_relative_refs_absolute():
    text = """3. The Amendment Directions modify the Directions as under:
3(1) In paragraph 4(1) of 'Chapter I - Preliminary' of the Directions, the
following modifications shall be effected:
3(1) (i) Sub-paragraph (vii) shall be substituted with the following:
(vii) "Widget" means a small device used for lending.
3(1) (ii) The following sub-paragraphs shall be inserted:
(va) "Gadget" shall mean a large widget.
Provided that toys are not gadgets.
(vb) "Gizmo" shall include:
(a) a widget part;
(b) a gadget part.
(xxiic) "Trinket" shall mean a tiny widget.
(2) In 'Chapter II - Role of The Board' of the Directions, the following
modifications shall be effected:
(i) Sub-paragraph 5(11) shall be substituted with the following:
"Loans against widgets."
(ii) Sub-paragraph 5(12) shall be deleted.
(iii) After sub-paragraph 13, the following sub-paragraph shall be inserted:
"(14) Credit to widget brokers"
"""
    changes = _parse(text)
    assert _rows(changes) == [
        ("replace", "4(1)(vii)"), ("insert", "4(1)(va)"), ("insert", "4(1)(vb)"), ("insert", "4(1)(xxiic)"),
        ("replace", "5(11)"), ("delete", "5(12)"), ("insert", "5(14)")]
    assert _texts(changes[0]) == {"4(1)(vii)": '"Widget" means a small device used for lending.'}
    assert _texts(changes[1]) == {"4(1)(va)": '"Gadget" shall mean a large widget. Provided that toys are not gadgets.'}
    assert set(_texts(changes[2])) == {"4(1)(vb)", "4(1)(vb)(a)", "4(1)(vb)(b)"}
    assert _texts(changes[4]) == {"5(11)": "Loans against widgets."}
    assert _texts(changes[6]) == {"5(14)": "Credit to widget brokers"}
    assert changes[6].anchor_para == "5(13)"


def test_definitions_inserted_after_with_capital_suffix():
    text = """3. Modifications in Chapter I
Following definitions shall be inserted after sub-para 4(1)(xv) in Section C of Chapter
1 of the Directions –
(xv)(A) 'Widget Metal Loans' mean loans of widget metal.
(a) 'Linked loan' means a widget loan linked to a scheme.
(b) 'Imported loan' means a loan of imported widgets.
4. Repeal of something else
"""
    [ch] = _parse(text)
    assert (ch.change_type, ch.para_no, ch.anchor_para) == ("insert", "4(1)(xv)(A)", "4(1)(xv)")
    assert set(_texts(ch)) == {"4(1)(xv)(A)", "4(1)(xv)(A)(a)", "4(1)(xv)(A)(b)"}


def test_new_section_and_new_chapter_give_one_row_per_paragraph():
    text = """(3) In 'Chapter XI - Widget Loans' of the Directions, the following amendments shall be effected:
(ii) A new Section 'Q. Loans Against Gadgets' shall be inserted
after paragraph 201 as given below:
Q. Loans against Gadgets
Q.1 General Conditions
201A. Banks may lend against gadgets.
201B. These loans are not allowed:
(1) loans against own gadgets;
(2) loans against broken gadgets.
(6) A new Chapter 'XIA - Credit to Widget Brokers
(WBs)' shall be inserted as given below:
“Chapter XIA – Credit to Widget Brokers
(WBs)
A. Scope
201R. This Chapter applies to widget brokers.
201S. Credit needs full collateral.”
"""
    changes = _parse(text)
    assert _rows(changes) == [("insert", "201A"), ("insert", "201B"), ("insert", "201R"), ("insert", "201S")]
    assert [c.anchor_para for c in changes[:2]] == ["201", "201A"]
    assert set(_texts(changes[1])) == {"201B", "201B(1)", "201B(2)"}
    assert all(c.chapter == "XI" and c.section == "Q" for c in changes[0].new_clauses)
    assert "Chapter XIA" in _texts(changes[2])  # the chapter heading travels with its first paragraph
    assert all(c.chapter == "XIA" for c in changes[2].new_clauses)


def test_new_chapter_after_chapter():
    text = ("4. These Amendment Directions modify the Directions as under:\n"
            "After Chapter II of the Directions, a new Chapter IIA shall be inserted as below:\n"
            "Chapter IIA: Credit Linked to Widget Cards\n5A. Widget cards may carry credit.\n"
            "5B. Limits apply.\n5C. Other laws still apply.")
    changes = _parse(text)
    assert _rows(changes) == [("insert", "5A"), ("insert", "5B"), ("insert", "5C")]
    assert changes[0].anchor_para == "Chapter II"


def test_whole_chapter_replaced_is_one_row():
    text = ("4. Repeal and substitution of Chapter V\n"
            "Chapter V - Widget Metal Loans (WML) of the Directions shall be deleted, and\n"
            "substituted with a new chapter as under:\nChapter V(A) Widget Metal Loans (WML)\n"
            "A. Introduction\n51A. The WML scheme began in\n1998. It helps jewellers.\nB. Eligible Banks\n"
            "52A. Nominated banks may lend.\n5. Insertion of Annex V - Return on WML:")
    [ch] = _parse(text)
    assert (ch.change_type, ch.para_no) == ("replace", "Chapter V")
    assert set(_texts(ch)) == {"Chapter V", "51A", "52A"}
    assert _texts(ch)["51A"] == "The WML scheme began in 1998. It helps jewellers."


def test_annex_inserted_from_annexure():
    text = "5. Insertion of Annex V:\n‘Annex V’ as placed in Annexure to this Amendment Directions shall be inserted in\nthe Directions."
    changes, unparsed = parse_amendment(A, T, text + END + "Annexure\nReturn on Widget Loans\nQuantity in grams\n")
    assert unparsed == []
    assert _rows(changes) == [("insert", "Annex-V")]
    assert _texts(changes[0]) == {"Annex-V": "Return on Widget Loans Quantity in grams"}


def test_explanation_added_is_append():
    text = ("3. These Amendment Directions modify the Directions as under:\n"
            "(i) In paragraph 78, an Explanation shall be added as under:\nExplanation: Widgets may be split.\n"
            "(ii) In paragraph 80, an Explanation shall be added as under:\nExplanation: See sub-paragraph (3).")
    changes = _parse(text)
    assert _rows(changes) == [("append", "78"), ("append", "80")]
    assert changes[1].new_text == "Explanation: See sub-paragraph (3)."


def test_chapter_delete_except_expands_per_paragraph():
    base = split_clauses(T, "Chapter XI - Widget Loans\nA. General\n196. One.\n197. Two.\n"
                            "M. Kept section\n198. Three.\n199. Four.\nB. Other\n200. Five.\n201. Six.\n"
                            "Chapter XII - Next\n202. Seven.")
    text = ("(3) In 'Chapter XI - Widget Loans' of the Directions, the following amendments shall be effected:\n"
            "(i) All Sections and Paragraphs – except Section M, and\nParagraphs 197 and 200 - shall be deleted.")
    changes = expand_changes(_parse(text), {T: base})
    assert _rows(changes) == [("delete", "196"), ("delete", "201")]


def test_several_numbered_instructions():
    text = """1. Paragraph 2 shall be substituted with the following:
   "2. Widgets are devices."
2. In paragraph 3(1), for the words "a person", the words "any person" shall be substituted.
3. Paragraph 4 shall be deleted.
"""
    changes = _parse(text)
    assert _rows(changes) == [("replace", "2"), ("amend_words", "3(1)"), ("delete", "4")]
    assert _texts(changes[0]) == {"2": "Widgets are devices."}


def test_relative_ref_without_context_is_reported():
    changes, unparsed = parse_amendment(A, T, "Sub-paragraph (vii) shall be deleted." + END)
    assert changes == [] and "cannot resolve" in unparsed[0]


def test_unknown_wording_is_reported_not_guessed():
    changes, unparsed = parse_amendment(A, T, "The table in Annex 2 shall be replaced and row 3 shall be deleted entirely.")
    assert changes == []
    assert unparsed and "deleted" in unparsed[0]


def test_clean_payload_drops_next_marker_and_quotes():
    assert clean_payload(': “New text here.”\n3(1) (ii) ') == "New text here."
    assert clean_payload("Text.\n4. Repeal and substitution of Chapter V\n") == "Text."
