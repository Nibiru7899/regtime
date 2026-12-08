"""The agent loop: hop limit, early stop, link following (fake model, fake store; made-up text)."""

import json
import re
from datetime import date

import pytest

pytest.importorskip("langgraph")

from src import config, llm  # noqa: E402
from src.agent import graph  # noqa: E402
from src.agent.graph import PLAN_SYSTEM, run_agent, select_evidence  # noqa: E402
from src.retrieve.store import Hit  # noqa: E402

D = date(2026, 1, 2)


class FakeStore:
    """Clauses X/1:1..; X/1:4 refers to X/1:9 (in force) and X/1:8 (not in force on D)."""

    def __init__(self):
        self.get_calls = []

    def linked(self, ids, as_of):
        rows = [("X/1:4", "X/1:9", "refers_to"), ("X/1:4", "X/1:8", "refers_to"), ("X/2", "X/1:4", "amends")]
        return [r for r in rows if r[0] in ids or r[1] in ids]

    def get(self, ids, as_of, via="get"):
        self.get_calls.append(list(ids))
        in_force = {"X/1:9": "Gadget means a small widget."}
        return [Hit(i, in_force[i], title=i.split(":")[1], version_id=f"{i}@2025-01-01", via=via)
                for i in ids if i in in_force]


def fake_chat(plan_reply):
    """llm.chat stand-in: plan_reply(n) for decide calls, a cited answer for the answer call."""
    calls = {"plan": 0}

    def chat(messages, json_mode=True, max_tokens=None, use_cache=True):
        if messages[0]["content"] == PLAN_SYSTEM:
            calls["plan"] += 1
            return llm.Reply(json.dumps(plan_reply(calls["plan"])), 50, 10, 0.01)
        first_id = re.search(r"\[([^\]]+)\]", messages[1]["content"])[1]
        return llm.Reply(json.dumps({"answer": f"Five [{first_id}].", "citations": [first_id],
                                     "refused": False}), 200, 20, 0.01)
    return chat, calls


def counting_search():
    n = {"calls": 0}

    def search(store, q, as_of):
        n["calls"] += 1
        return [Hit(f"X/1:{n['calls']}", f"Rule text {n['calls']} about widgets.", title=str(n["calls"]))]
    return search, n


def test_agent_stops_at_5_hops(monkeypatch):
    chat, calls = fake_chat(lambda k: {"enough": False, "next_query": f"widget detail {k}"})
    monkeypatch.setattr(llm, "chat", chat)
    search, n = counting_search()
    out = run_agent("What is the widget cap?", D, FakeStore(), search=search)
    assert config.MAX_HOPS == 5
    assert len(out["hops"]) == 5 and n["calls"] == 5
    assert out["stop_reason"] == "hop limit"
    assert calls["plan"] == 4                      # no planning call after the last hop
    assert not out["answer"].refused and out["answer"].citations[0] in out["context"]
    assert [h["hop"] for h in out["hops"]] == [1, 2, 3, 4, 5]
    assert all({"sub_question", "retrieved", "links_followed", "seconds", "tokens"} <= set(h) for h in out["hops"])


def test_agent_stops_when_evidence_is_enough(monkeypatch):
    chat, _ = fake_chat(lambda k: {"enough": k >= 2, "next_query": "" if k >= 2 else "gadget meaning"})
    monkeypatch.setattr(llm, "chat", chat)
    search, n = counting_search()
    out = run_agent("q", D, FakeStore(), search=search)
    assert n["calls"] == 2 and out["stop_reason"] == "enough"
    assert out["hops"][1]["sub_question"] == "gadget meaning"


def test_repeated_query_stops(monkeypatch):
    chat, _ = fake_chat(lambda k: {"enough": False, "next_query": "What is the widget cap?"})
    monkeypatch.setattr(llm, "chat", chat)
    search, n = counting_search()
    out = run_agent("What is the widget cap?", D, FakeStore(), search=search)
    assert n["calls"] == 1 and out["stop_reason"] == "repeated query"


def test_token_budget_stops(monkeypatch):
    monkeypatch.setattr(config, "TOKEN_BUDGET", 100)
    chat, _ = fake_chat(lambda k: {"enough": False, "next_query": f"more {k}"})
    monkeypatch.setattr(llm, "chat", chat)
    search, n = counting_search()
    out = run_agent("q", D, FakeStore(), search=search)
    assert out["stop_reason"] == "token budget" and n["calls"] == 3   # 60 tokens after hop 1, 120 after hop 2


def test_method_4_follows_links_in_force_only(monkeypatch):
    chat, _ = fake_chat(lambda k: {"enough": True, "next_query": ""})
    monkeypatch.setattr(llm, "chat", chat)
    store = FakeStore()
    out = run_agent("q", D, store, follow_links=True,
                    search=lambda s, q, d: [Hit("X/1:4", "Widgets as in paragraph 9.", title="4")])
    ids = [h.id for h in out["hits"]]
    assert ids == ["X/1:4", "X/1:9"]                      # 8 not in force, X/2 is a document
    assert store.get_calls == [["X/1:9", "X/1:8"]]
    followed = out["hops"][0]["links_followed"]
    assert [(f["target"], f["in_force"]) for f in followed] == [("X/1:9", True), ("X/1:8", False)]
    assert "X/1:9" in out["context"]


def test_method_3_does_not_follow_links(monkeypatch):
    chat, _ = fake_chat(lambda k: {"enough": True, "next_query": ""})
    monkeypatch.setattr(llm, "chat", chat)
    store = FakeStore()
    out = run_agent("q", D, store, search=lambda s, q, d: [Hit("X/1:4", "t", title="4")])
    assert [h.id for h in out["hits"]] == ["X/1:4"] and store.get_calls == []


def test_repeat_is_re_asked_once_then_accepted(monkeypatch):
    replies = iter([{"enough": False, "next_query": "What is the widget cap?"},   # repeat -> re-ask
                    {"enough": False, "next_query": "gadget definition"},          # accepted
                    {"enough": True, "next_query": ""}])
    chat, calls = fake_chat(lambda k: next(replies))
    monkeypatch.setattr(llm, "chat", chat)
    search, n = counting_search()
    out = run_agent("What is the widget cap?", D, FakeStore(), search=search)
    assert calls["plan"] == 3 and n["calls"] == 2 and out["stop_reason"] == "enough"
    assert len(out["hops"][0]["plan_attempts"]) == 2


def test_missing_nothing_means_enough(monkeypatch):
    chat, _ = fake_chat(lambda k: {"missing": "nothing", "enough": False, "next_query": "widget cap again"})
    monkeypatch.setattr(llm, "chat", chat)
    search, n = counting_search()
    out = run_agent("What is the widget cap?", D, FakeStore(), search=search)
    assert out["stop_reason"] == "enough" and n["calls"] == 1


def test_invented_name_is_rejected(monkeypatch):
    chat, calls = fake_chat(lambda k: {"enough": False, "next_query": "Sprocketville widget law"})
    monkeypatch.setattr(llm, "chat", chat)
    search, n = counting_search()
    out = run_agent("What is the widget cap?", D, FakeStore(), search=search)
    assert out["stop_reason"] == "unsupported entity" and n["calls"] == 1 and calls["plan"] == 2


def test_unsupported_names():
    known = "rule text about widgets issued by gadget bank in paris"
    assert graph.unsupported_names("Who chairs Gadget Bank in Paris", known) == []
    assert graph.unsupported_names("capital of Peru", known) == ["Peru"]


def test_rephrased_query_counts_as_repeat():
    assert graph.is_repeat("What is the widget cap?", "Which is the widget cap")
    assert not graph.is_repeat("gadget definition", "What is the widget cap?")
    assert graph.is_repeat("", "anything")


def test_select_evidence_round_robin():
    lanes = [[Hit("a", ""), Hit("b", ""), Hit("c", "")], [Hit("d", ""), Hit("a", "")], [Hit("e", "")]]
    assert [h.id for h in select_evidence(lanes, 4)] == ["a", "d", "e", "b"]
    assert graph.LINK_PRIORITY["refers_to"] < graph.LINK_PRIORITY["amends"]
