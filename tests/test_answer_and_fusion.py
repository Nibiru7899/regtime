"""Citation check, rank fusion, keyword query and metrics (made-up text, no DB, no model)."""

from datetime import date

from src.answer import build_prompt, check
from src.evaluate import metrics
from src.retrieve.methods import rrf
from src.retrieve.store import Hit, keyword_query

RETRIEVED = ["X/1:4", "X/1:7(2)"]


def test_answer_citing_a_retrieved_clause_is_kept():
    raw = {"answer": "Widgets are capped at 5 per day [X/1:4].", "citations": ["X/1:4"], "refused": False}
    text, cites, refused, _ = check(raw, RETRIEVED)
    assert not refused and cites == ["X/1:4"] and text.startswith("Widgets")


def test_citation_found_only_in_text_counts():
    raw = {"answer": "See [X/1:7(2)].", "citations": [], "refused": False}
    assert check(raw, RETRIEVED)[1] == ["X/1:7(2)"]


def test_invented_citation_turns_answer_into_refusal():
    raw = {"answer": "Capped at 9 [X/1:99].", "citations": ["X/1:99"], "refused": False}
    _, cites, refused, reason = check(raw, RETRIEVED)
    assert refused and cites == [] and "no citation" in reason


def test_mixed_citations_keep_only_retrieved_ones():
    raw = {"answer": "x [X/1:4] [X/1:99]", "citations": ["X/1:4", "X/1:99"], "refused": False}
    assert check(raw, RETRIEVED)[1] == ["X/1:4"]


def test_model_refusal_is_a_refusal():
    assert check({"answer": "Not in sources.", "citations": [], "refused": True}, RETRIEVED)[2]


def test_prompt_states_the_date_and_lists_sources():
    hits = [Hit("X/1:4", "Widgets are capped at 5 per day.", title="4")]
    msgs = build_prompt("What is the widget cap?", date(2026, 1, 2), hits)
    assert "[X/1:4]" in msgs[1]["content"] and "2026-01-02" in msgs[1]["content"]
    assert "RBI" in msgs[0]["content"]
    assert "RBI" not in build_prompt("q", None, hits)[0]["content"]


def test_rrf_rewards_items_ranked_well_in_both_lists():
    a = [Hit("p", ""), Hit("q", ""), Hit("r", "")]
    b = [Hit("q", ""), Hit("s", ""), Hit("p", "")]
    fused = [h.id for h in rrf([a, b], k=60)]
    assert fused[:2] == ["q", "p"] and set(fused) == {"p", "q", "r", "s"}


def test_keyword_query_drops_stop_words_and_duplicates():
    assert keyword_query("What is the cap on widget loans and widget fees?") == "cap | widget | loans | fees"
    assert keyword_query("is the") == "nothing"


def test_metrics():
    assert metrics.contains_match("The cap is five widgets per day.", ["five widgets"])
    assert metrics.exact_match("The Blue House", ["blue house"])
    assert metrics.f1("blue house", ["the blue house"]) == 1.0
    assert metrics.all_retrieved(["a", "b"], ["b", "c", "a"])
    assert not metrics.all_retrieved(["a", "d"], ["a"])
    assert metrics.refusal_outcome(True, True) == "correct_refusal"
    assert metrics.refusal_outcome(True, False) == "missed_refusal"
    assert metrics.refusal_outcome(False, True) == "wrong_refusal"
    assert metrics.gold_word_recall("It was CFJC-TV.", ["CFJC-TV in Kamloops"]) == 0.5
    assert metrics.gold_word_recall("Nobody.", ["Blue House"]) == 0.0


def test_musique_split_is_fixed_and_balanced():
    from src.evaluate.musique import split_of
    ids = [f"2hop__{i}_{i + 7}" for i in range(400)]
    tune = [i for i in ids if split_of(i) == "tune"]
    assert 150 < len(tune) < 250 and [split_of(i) for i in ids] == [split_of(i) for i in ids]
