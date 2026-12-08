"""One entry point for all four methods: ask(question, date, method) -> Result with a trace.

    1  single vector search          2  hybrid search + reranker
    3  agent, repeated search        4  agent + following document links
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from datetime import date

from src import config
from src.answer import Answer, answer
from src.retrieve.methods import dense, hybrid
from src.retrieve.store import Hit, Store

METHODS = {1: "vector", 2: "hybrid+rerank", 3: "agent", 4: "agent+links"}


@dataclass
class Result:
    """Answer plus everything needed to score and display it."""

    question: str
    as_of: str | None
    method: int
    answer: str
    citations: list[str]
    refused: bool
    refusal_reason: str
    retrieved: list[str]            # every id retrieved, in order
    versions: dict[str, str]        # clause_id -> version_id used (RBI)
    hops: list[dict] = field(default_factory=list)
    tokens: int = 0
    seconds: float = 0.0
    context: list[str] = field(default_factory=list)  # ids actually given to the answer step
    stop_reason: str = ""
    disclaimer: str = config.DISCLAIMER

    def to_dict(self) -> dict:
        return asdict(self)


def _result(question: str, as_of: date | None, method: int, ans: Answer, hits: list[Hit],
            hops: list[dict], start: float, tokens: int, context: list[str] | None = None,
            stop_reason: str = "") -> Result:
    ids = list(dict.fromkeys(h.id for h in hits))
    # search time + original model time: the same whether or not the model reply came from the cache
    seconds = round(sum(h.get("seconds", 0.0) for h in hops) + ans.seconds, 2)
    return Result(question, as_of.isoformat() if as_of else None, method, ans.text, ans.citations,
                  ans.refused, ans.reason, ids, {h.id: h.version_id for h in hits if h.version_id}, hops,
                  tokens, seconds, context if context is not None else ids, stop_reason)


def ask(question: str, as_of: date | None, method: int = 2, store: Store | None = None,
        corpus: str = "rbi") -> Result:
    """Answer a question with one of the four methods (traced in Langfuse if configured)."""
    from src import trace
    with trace.span(f"ask m{method}", {"question": question, "as_of": str(as_of), "method": method}) as sp:
        result = _ask(question, as_of, method, store, corpus)
        if trace.enabled():
            try:
                sp.update(output={"answer": result.answer, "citations": result.citations,
                                  "refused": result.refused},
                          metadata={"hops": result.hops, "tokens": result.tokens, "seconds": result.seconds})
            except Exception:
                pass
        return result


def _ask(question: str, as_of: date | None, method: int, store: Store | None, corpus: str) -> Result:
    own = store is None
    store = store or Store(corpus)
    start = time.perf_counter()
    try:
        if method in (1, 2):
            t0 = time.perf_counter()
            hits = (dense if method == 1 else hybrid)(store, question, as_of)
            hop = {"hop": 1, "sub_question": question, "retrieved": [h.id for h in hits],
                   "links_followed": [], "seconds": round(time.perf_counter() - t0, 2)}
            ans = answer(question, as_of, hits)
            hop["tokens"] = ans.tokens
            return _result(question, as_of, method, ans, hits, [hop], start, ans.tokens)
        if method in (3, 4):
            from src.agent.graph import run_agent
            state = run_agent(question, as_of, store, follow_links=(method == 4))
            return _result(question, as_of, method, state["answer"], state["hits"], state["hops"],
                           start, state["tokens"], state["context"], state["stop_reason"])
        raise ValueError(f"unknown method {method}")
    finally:
        if own:
            store.close()
