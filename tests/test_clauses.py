"""Clause splitter tests on made-up rule text (not RBI text)."""

from src.ingest.clauses import apply_corrections, roman_to_int, split_clauses, stack_for

DOC = """\
Widget Lending Rules, 2099
These rules apply to widget banks.
1. Short title.
2. Definitions.
(1) In these rules,
(i) "widget" means a small device;
(ii) "lender" means a widget bank;
(iii) "loan" means credit given
for widgets.
(2) Other words have their usual meaning.
3. Limits.
(1) A lender shall not lend more than 10 widgets to a person.
(a) This limit applies per year;
(b) it does not apply to staff.
3A. Inserted rule about gadgets.
4. A lender shall report under paragraph
3. of these rules every year.
"""


def _by_para(clauses):
    return {c.para_no: c.text for c in clauses}


def test_levels_and_ids():
    clauses = split_clauses("TEST/1", DOC)
    paras = _by_para(clauses)
    assert list(paras) == [
        "preamble", "1", "2", "2(1)", "2(1)(i)", "2(1)(ii)", "2(1)(iii)", "2(2)",
        "3", "3(1)", "3(1)(a)", "3(1)(b)", "3A", "4",
    ]
    assert clauses[1].clause_id == "TEST/1:1"


def test_wrapped_lines_are_joined():
    paras = _by_para(split_clauses("TEST/1", DOC))
    assert paras["2(1)(iii)"] == '"loan" means credit given for widgets.'


def test_out_of_order_marker_is_text():
    # "3." inside paragraph 4 goes backwards, so it is not a new clause.
    paras = _by_para(split_clauses("TEST/1", DOC))
    assert paras["4"] == "A lender shall report under paragraph 3. of these rules every year."


def test_inline_child_on_same_line():
    paras = _by_para(split_clauses("T", "1. (1) First rule.\n(2) Second rule."))
    assert paras == {"1": "", "1(1)": "First rule.", "1(2)": "Second rule."}


def test_letter_i_after_h_is_a_letter():
    text = "1. List.\n" + "\n".join(f"({c}) item {c};" for c in "abcdefghij")
    paras = _by_para(split_clauses("T", text))
    assert "1(i)" in paras and paras["1(i)"] == "item i;"
    assert "1(h)(i)" not in paras


def test_roman_numerals():
    assert [roman_to_int(s) for s in ["i", "iv", "ix", "xiv", "xxv", "xl"]] == [1, 4, 9, 14, 25, 40]


def test_fragment_under_existing_paragraph():
    clauses = split_clauses("T", "New limit text.\n(a) first;\n(b) second.", start_stack=stack_for("3(1)"))
    assert _by_para(clauses) == {"3(1)": "New limit text.", "3(1)(a)": "first;", "3(1)(b)": "second."}


def test_number_alone_on_its_line():
    paras = _by_para(split_clauses("T", "3. Earlier.\n4.\n(1) First.\n(2) Second."))
    assert paras == {"3": "Earlier.", "4": "", "4(1)": "First.", "4(2)": "Second."}


def test_year_at_line_start_is_not_a_paragraph():
    text = "215. Last rule.\nChapter XIII - Widget Export\nBackground: widget export began in\n1967. It helps exporters.\n216. Next rule."
    paras = _by_para(split_clauses("T", text))
    assert list(paras) == ["215", "Chapter XIII", "216"]
    assert paras["Chapter XIII"] == "Chapter XIII - Widget Export Background: widget export began in 1967. It helps exporters."


def test_section_headings_left_out_and_toc_ignored():
    text = ("Chapter I - Scope ........ 5\n1. Short title.\nA. Widget Loans\nA.1\nPeriod of Advance\n"
            "2. Advances last 90 days.\nQ.3.2 Issue of Widget Commitments\n3. Commitments are allowed.\n"
            "I.\nGadget Rules\n4. Gadgets are allowed.")
    paras = _by_para(split_clauses("T", text))
    assert paras["preamble"] == "Chapter I - Scope ........ 5"
    assert paras["1"] == "Short title."
    assert paras["2"] == "Advances last 90 days."  # "Period of Advance" is the A.1 title, dropped
    assert paras["3"] == "Commitments are allowed."
    clauses = {c.para_no: c for c in split_clauses("T", text)}
    assert (clauses["2"].section, clauses["3"].section, clauses["4"].section) == ("A", "Q", "I")
    assert paras["4"] == "Gadgets are allowed."


def test_annexes_split_at_their_section_headings():
    text = ("9. Last rule.\nAnnex - I\n1. Annex item one.\n2. Annex item two.\nAnnex – II\nWidget Guarantees\n"
            "A. General\n1. Keep it short.\nB.1 Norms\n1. Numbering restarts.\nB.1 Norms again\n2. Duplicate label.")
    paras = _by_para(split_clauses("T", text))
    assert paras == {"9": "Last rule.", "Annex-I": "1. Annex item one. 2. Annex item two.",
                     "Annex-II": "Widget Guarantees", "Annex-II/A": "A. General 1. Keep it short.",
                     "Annex-II/B.1": "B.1 Norms 1. Numbering restarts.",
                     "Annex-II/B.1-2": "B.1 Norms again 2. Duplicate label."}


def test_corrections():
    clauses = split_clauses("T", "1. Widgte rule.\n2. Other.")
    fixes = [
        {"ref_no": "T", "para_no": "1", "field": "text", "wrong": "Widgte", "right": "Widget", "reason": "typo"},
        {"ref_no": "T", "para_no": "2", "field": "para_no", "wrong": "2", "right": "2A", "reason": "misread"},
    ]
    paras = _by_para(apply_corrections(clauses, fixes))
    assert paras == {"1": "Widget rule.", "2A": "Other."}
