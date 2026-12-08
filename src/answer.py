"""Generate an answer from retrieved clauses, with citations checked against what was retrieved.

Rule enforced here, not left to the model: an answer is returned only if it
cites at least one id that was actually retrieved; otherwise it is a refusal.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from src import llm
from src.retrieve.store import Hit

SYSTEM = """You answer questions about Reserve Bank of India (RBI) rules using ONLY the numbered sources given.
Rules:
- Use only facts stated in the sources. Do not use outside knowledge. Do not invent paragraph numbers, dates or figures.
- Cite every source you use by copying its id exactly, in square brackets, e.g. [RBI/X/1:5(11)].
- The answer may need a chain of facts from several sources (one source names X, another says something about X). Follow the chain to the end and answer the question actually asked, not an intermediate step.
- Prefer the sources over anything you remember; if they disagree, follow the sources.
- If the sources do not contain the answer, refuse.
- Keep the answer short: one to four sentences, the direct answer first.
Reply in JSON: {"answer": "<text with [id] citations>", "citations": ["<id>", ...], "refused": true|false}"""

SYSTEM_GENERIC = SYSTEM.replace("Reserve Bank of India (RBI) rules", "facts").replace(
    "paragraph numbers, dates or figures", "names, dates or figures").replace("[RBI/X/1:5(11)]", "[mq_0a1b2c3d4e5f]")


@dataclass
class Answer:
    """A checked answer."""

    text: str
    citations: list[str]
    refused: bool
    reason: str = ""
    tokens: int = 0
    seconds: float = 0.0
    raw: dict = field(default_factory=dict)


def build_prompt(question: str, as_of: date | None, hits: list[Hit]) -> list[dict[str, str]]:
    """Chat messages: rules, then the sources, then the question."""
    sources = "\n\n".join(f"[{h.id}] ({h.title})\n{h.prompt_text()}" for h in hits)
    when = f"\nThe question is about the rules in force on {as_of.isoformat()}." if as_of else ""
    system = SYSTEM if as_of else SYSTEM_GENERIC
    return [{"role": "system", "content": system},
            {"role": "user", "content": f"Sources:\n\n{sources}\n\nQuestion: {question}{when}"}]


def check(raw: dict, retrieved_ids: list[str]) -> tuple[str, list[str], bool, str]:
    """Keep only citations that were retrieved; turn uncited answers into refusals."""
    text = str(raw.get("answer", "")).strip()
    claimed = [str(c).strip("[] ") for c in raw.get("citations", []) if str(c).strip()]
    claimed += re.findall(r"\[([^\[\]]+)\]", text)
    valid = [c for c in dict.fromkeys(claimed) if c in retrieved_ids]
    if bool(raw.get("refused")) or not text:
        return text, [], True, "model refused"
    if not valid:
        return text, [], True, "no citation of a retrieved source"
    return text, valid, False, ""


def answer(question: str, as_of: date | None, hits: list[Hit]) -> Answer:
    """Ask the model, then check its citations."""
    if not hits:
        return Answer("", [], True, "nothing retrieved")
    try:
        reply = llm.chat(build_prompt(question, as_of, hits))
    except llm.LLMOutputError as e:
        return Answer("", [], True, f"model output aborted ({e})")
    raw = reply.json()
    text, cites, refused, reason = check(raw, [h.id for h in hits])
    if not raw:
        refused, reason = True, "reply was not valid JSON"
    return Answer(text if not refused else "", cites, refused, reason, reply.tokens, reply.seconds, raw)
