"""Methods 3 and 4: an agent that searches repeatedly (max 5 hops), optionally following document links.

Graph (LangGraph):

    START -> search -> decide --enough / hop limit / token budget--> answer -> END
               ^          |
               +--more----+   (next sub-question written by the model)

search  runs hybrid search (method 2) for the current sub-question. With
        follow_links (method 4) it also adds clauses linked to what it found
        (refers_to / defines first), only versions in force on the date.
decide  stops at config.MAX_HOPS or config.TOKEN_BUDGET; otherwise the model
        looks at excerpts of the evidence and says whether it is enough or
        what to search for next. A repeated query also stops the loop.
answer  picks config.ANSWER_SOURCES sources round-robin over the hops and runs
        the same checked answer step as methods 1-2 (citations must be retrieved).

Every hop is logged: sub-question, retrieved ids, links followed, time, tokens.
"""

from __future__ import annotations

import re
import time
from datetime import date
from typing import Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from src import config, llm
from src.answer import Answer, answer
from src.retrieve.store import _STOP, Hit, Store

PLAN_SYSTEM = """You plan searches for a question-answering system that may only use retrieved sources.
Given the question, the searches already made and excerpts of the sources found so far:
1. First write down, in "missing", the one fact that the sources do NOT yet give and that the question needs. Check each step of the question against the sources. If every step is answered by some source, write "nothing".
2. If "missing" is "nothing", set "enough" to true.
3. Otherwise write ONE short search query for that missing fact only. Use what the sources already tell you: name the specific entity, term or paragraph you now need (for example, if the question asks for the capital of the country where X was born and a source says X was born in Peru, search "capital of Peru").
Never restate or rephrase the original question or an earlier query, and never search again for a fact a source already gives. Do not answer the question.
Reply in JSON: {"missing": "<the missing fact, or nothing>", "enough": true|false, "next_query": "<query, or empty if enough>"}"""

LINK_PRIORITY = {"refers_to": 0, "defines": 1, "inserts": 2, "amends": 3, "deletes": 4}

Search = Callable[[Store, str, "date | None"], list[Hit]]


class AgentState(TypedDict, total=False):
    """What the graph carries between steps."""

    question: str
    as_of: date | None
    follow_links: bool
    sub_question: str
    queries: list[str]
    lanes: list[list[Hit]]      # each hop's search results, then that hop's linked clauses
    hits: dict[str, Hit]        # every id retrieved, in first-seen order
    hops: list[dict]
    tokens: int
    stop_reason: str
    answer: Answer
    context: list[str]          # ids given to the answer step


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOP}


def is_repeat(new: str, old: str, threshold: float = config.REPEAT_OVERLAP) -> bool:
    """Same query in other words: content-word overlap (Jaccard) at or above the threshold."""
    a, b = _words(new), _words(old)
    return not a or (len(a & b) / len(a | b) >= threshold if a | b else True)


_QWORDS = {"who", "what", "when", "where", "which", "why", "how", "whose", "is", "are", "was", "the", "a", "an"}


def unsupported_names(query: str, known_text: str) -> list[str]:
    """Capitalised words (names) in the query that appear neither in the question nor in any source."""
    names = re.findall(r"\b[A-Z][\w'-]*", query)
    return [n for n in dict.fromkeys(names)
            if n.lower() not in _QWORDS and n.lower() not in _STOP and len(n) > 2 and n.lower() not in known_text]


def select_evidence(lanes: list[list[Hit]], limit: int) -> list[Hit]:
    """Round-robin over lanes by rank, skipping duplicates, until `limit` sources."""
    out: list[Hit] = []
    seen: set[str] = set()
    depth = 0
    while len(out) < limit and any(depth < len(lane) for lane in lanes):
        for lane in lanes:
            if depth < len(lane) and lane[depth].id not in seen and len(out) < limit:
                out.append(lane[depth])
                seen.add(lane[depth].id)
        depth += 1
    return out


def follow_links(store: Store, ids: list[str], as_of: date | None,
                 have: set[str]) -> tuple[list[Hit], list[dict]]:
    """Clauses linked to `ids` (either direction), in force on the date, not already retrieved."""
    rank = {cid: i for i, cid in enumerate(ids)}
    rows = sorted(store.linked(ids, as_of),
                  key=lambda r: (LINK_PRIORITY.get(r[2], 9), min(rank.get(r[0], 99), rank.get(r[1], 99))))
    wanted: list[str] = []
    log: list[dict] = []
    for frm, to, typ in rows:
        other = to if frm in rank else frm
        if ":" not in other or other in have or other in wanted:   # a whole document, or already have it
            continue
        wanted.append(other)
        log.append({"from": frm, "to": to, "type": typ, "target": other})
        if len(wanted) >= config.LINKS_PER_HOP:
            break
    got = {h.id: h for h in store.get(wanted, as_of, via="link")}
    for entry in log:
        entry["in_force"] = entry["target"] in got
    return [got[w] for w in wanted if w in got], log


def plan_messages(state: AgentState) -> list[dict[str, str]]:
    """Prompt for the decide step: question, searches so far, short excerpts of the evidence."""
    shown = select_evidence(state["lanes"], config.PLAN_SOURCES)
    excerpts = "\n".join(f"[{h.id}] {h.title}: {' '.join(h.text.split())[:config.PLAN_EXCERPT_CHARS]}"
                         for h in shown)
    when = f"\nDate the question is about: {state['as_of'].isoformat()}" if state["as_of"] else ""
    return [{"role": "system", "content": PLAN_SYSTEM},
            {"role": "user", "content": f"Question: {state['question']}{when}\n"
                                        f"Searches made: {state['queries']}\n\nSources found so far:\n{excerpts}"}]


def build_graph(store: Store, search: Search):
    """Compile the agent graph around one store and one search function."""

    def search_node(state: AgentState) -> dict:
        t0 = time.perf_counter()
        found = search(store, state["sub_question"], state["as_of"])
        hits = dict(state["hits"])
        new = [h.id for h in found if h.id not in hits]
        for h in found:
            hits.setdefault(h.id, h)
        lanes = [*state["lanes"], found]
        followed: list[dict] = []
        if state["follow_links"]:
            linked, followed = follow_links(store, [h.id for h in found], state["as_of"], set(hits))
            for h in linked:
                hits.setdefault(h.id, h)
            if linked:
                lanes.append(linked)
        hop = {"hop": len(state["hops"]) + 1, "sub_question": state["sub_question"],
               "retrieved": [h.id for h in found], "new": new, "links_followed": followed,
               "seconds": round(time.perf_counter() - t0, 2), "tokens": 0}
        return {"hits": hits, "lanes": lanes, "hops": [*state["hops"], hop]}

    def decide_node(state: AgentState) -> dict:
        if len(state["hops"]) >= config.MAX_HOPS:
            return {"stop_reason": "hop limit"}
        if state["tokens"] >= config.TOKEN_BUDGET:
            return {"stop_reason": "token budget"}
        messages = plan_messages(state)
        known = " ".join([state["question"], *(h.text + " " + h.title for h in state["hits"].values())]).lower()
        tokens, seconds, plans, problem = 0, 0.0, [], ""
        for _ in range(config.PLAN_REASKS + 1):
            try:
                reply = llm.chat(messages, max_tokens=config.PLAN_MAX_TOKENS)
            except llm.LLMOutputError:
                return {"stop_reason": "planner output aborted"}
            tokens, seconds = tokens + reply.tokens, seconds + reply.seconds
            plan = reply.json()
            plans.append(plan)
            nxt = " ".join(str(plan.get("next_query", "")).split())
            if str(plan.get("missing", "")).strip().lower().rstrip(".") in ("nothing", "none"):
                plan["enough"] = True
            if plan.get("enough") or not nxt:
                problem = ""
                break
            if any(is_repeat(nxt, q) for q in state["queries"]):
                problem = "repeated query"
                feedback = (f'"{nxt}" repeats an earlier search. Read the sources again and search for the '
                            "specific entity, term or paragraph that is still missing.")
            elif unsupported := unsupported_names(nxt, known):
                problem = "unsupported entity"
                feedback = (f"{', '.join(unsupported)} does not appear in the question or the sources. Only search "
                            "for names or terms the sources or the question actually contain.")
            else:
                problem = ""
                break
            messages = [*messages, {"role": "assistant", "content": reply.content},
                        {"role": "user", "content": feedback + " Reply in the same JSON format."}]
        hops = list(state["hops"])
        hops[-1] = {**hops[-1], "plan": plans[-1], "plan_attempts": plans,
                    "tokens": hops[-1]["tokens"] + tokens, "seconds": round(hops[-1]["seconds"] + seconds, 2)}
        update = {"hops": hops, "tokens": state["tokens"] + tokens}
        if plans[-1].get("enough"):
            return {**update, "stop_reason": "enough"}
        if not nxt:
            return {**update, "stop_reason": "no next query"}
        if problem:
            return {**update, "stop_reason": problem}
        return {**update, "sub_question": nxt, "queries": [*state["queries"], nxt], "stop_reason": ""}

    def answer_node(state: AgentState) -> dict:
        evidence = select_evidence(state["lanes"], config.ANSWER_SOURCES)
        ans = answer(state["question"], state["as_of"], evidence)
        return {"answer": ans, "tokens": state["tokens"] + ans.tokens, "context": [h.id for h in evidence]}

    g = StateGraph(AgentState)
    g.add_node("search", search_node)
    g.add_node("decide", decide_node)
    g.add_node("answer", answer_node)
    g.add_edge(START, "search")
    g.add_edge("search", "decide")
    g.add_conditional_edges("decide", lambda s: "answer" if s.get("stop_reason") else "search",
                            {"answer": "answer", "search": "search"})
    g.add_edge("answer", END)
    return g.compile()


def run_agent(question: str, as_of: date | None, store: Store, follow_links: bool = False,
              search: Search | None = None) -> dict:
    """Run the agent; return answer, every hit retrieved, the hop log, tokens, context and stop reason."""
    if search is None:
        from src.retrieve.methods import hybrid
        search = hybrid
    start: AgentState = {"question": question, "as_of": as_of, "follow_links": follow_links,
                         "sub_question": question, "queries": [question], "lanes": [], "hits": {},
                         "hops": [], "tokens": 0, "stop_reason": ""}
    final = build_graph(store, search).invoke(start, {"recursion_limit": 3 * config.MAX_HOPS + 5})
    return {"answer": final["answer"], "hits": list(final["hits"].values()), "hops": final["hops"],
            "tokens": final["tokens"], "context": final["context"], "stop_reason": final["stop_reason"]}
