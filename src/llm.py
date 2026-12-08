"""Minimal client for a local model served by Ollama (POST /api/chat), with a reply cache.

Uses only the standard library. Identical requests (model, messages, options)
are answered from an SQLite cache so re-runs are fast and repeatable.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from src import config


@dataclass
class Reply:
    """One model reply."""

    content: str
    prompt_tokens: int
    completion_tokens: int
    seconds: float
    cached: bool = False

    @property
    def tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def json(self) -> dict[str, Any]:
        """Parse the reply as JSON. If it is not valid (e.g. unescaped quotes inside a string),
        salvage the known fields; {} if nothing can be recovered."""
        text = self.content.strip()
        block = re.search(r"\{.*\}", text, re.S)
        for candidate in (text, block.group(0) if block else None):
            if candidate:
                try:
                    value = json.loads(candidate)
                    return value if isinstance(value, dict) else {}
                except json.JSONDecodeError:
                    pass
        return salvage(block.group(0) if block else text)


def salvage(text: str) -> dict[str, Any]:
    """Recover answer / citations / refused / enough / next_query from almost-JSON text."""
    out: dict[str, Any] = {}
    for key in ("answer", "next_query", "missing"):
        # a string value runs until the quote that is followed by the next key or the closing brace
        m = re.search(rf'"{key}"\s*:\s*"(.*?)"\s*(?:,\s*"[a-z_]+"\s*:|\}})', text, re.S)
        if m:
            out[key] = m.group(1).replace('\\"', '"')
    m = re.search(r'"citations"\s*:\s*\[(.*?)\]', text, re.S)
    if m:
        out["citations"] = re.findall(r'"([^"]+)"', m.group(1))
    for key in ("refused", "enough"):
        m = re.search(rf'"{key}"\s*:\s*(true|false)', text)
        if m:
            out[key] = m.group(1) == "true"
    return out


class LLMError(RuntimeError):
    """The model server could not be reached or returned an error."""


class LLMOutputError(LLMError):
    """The server aborted generation because of the model's output (e.g. token repeat limit)."""


def _cache() -> sqlite3.Connection:
    config.LLM_CACHE.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.LLM_CACHE)
    conn.execute("CREATE TABLE IF NOT EXISTS replies (key TEXT PRIMARY KEY, reply TEXT)")
    return conn


def chat(messages: list[dict[str, str]], json_mode: bool = True, max_tokens: int = config.LLM_MAX_TOKENS,
         use_cache: bool = True) -> Reply:
    """Send a chat request to Ollama and return the reply."""
    body: dict[str, Any] = {
        "model": config.LLM_MODEL,
        "messages": messages,
        "stream": False,
        "options": {"temperature": config.LLM_TEMPERATURE, "seed": config.SEED,
                    "num_ctx": config.LLM_NUM_CTX, "num_predict": max_tokens},
    }
    if json_mode:
        body["format"] = "json"
    key = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    if use_cache:
        with _cache() as conn:
            row = conn.execute("SELECT reply FROM replies WHERE key = ?", (key,)).fetchone()
        if row:
            r = json.loads(row[0])
            # report the original generation time, so cached reruns keep honest timings
            return Reply(r["content"], r["prompt_tokens"], r["completion_tokens"], r.get("seconds", 0.0),
                         cached=True)

    try:
        data = _post(body)
    except LLMOutputError:
        if not json_mode:
            raise
        # JSON mode can loop when the model puts unescaped quotes in a string; retry in plain
        # mode once and let Reply.json() salvage the fields.
        data = _post({k: v for k, v in body.items() if k != "format"})
    reply = Reply(data["message"]["content"], data.get("prompt_eval_count", 0), data.get("eval_count", 0),
                  data["_seconds"])
    if use_cache:
        with _cache() as conn:
            conn.execute("INSERT OR REPLACE INTO replies VALUES (?, ?)", (key, json.dumps(
                {"content": reply.content, "prompt_tokens": reply.prompt_tokens,
                 "completion_tokens": reply.completion_tokens, "seconds": reply.seconds})))
    return reply


def _post(body: dict[str, Any]) -> dict[str, Any]:
    """POST to Ollama; retry server errors and dropped connections a few times before giving up."""
    request = urllib.request.Request(f"{config.OLLAMA_URL}/api/chat", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    last: Exception | None = None
    for attempt in range(config.LLM_RETRIES + 1):
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=config.LLM_TIMEOUT_S) as resp:
                data = json.loads(resp.read())
            data["_seconds"] = time.perf_counter() - start
            return data
        except urllib.error.HTTPError as e:
            detail = e.read()[:300].decode("utf-8", "replace")
            if e.code < 500:
                raise LLMError(f"Ollama rejected the request: HTTP {e.code} {detail}") from e
            if "repeat limit" in detail or "prediction aborted" in detail:
                raise LLMOutputError(detail) from e      # same input gives the same abort; do not retry
            last = e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
        time.sleep(2 * (attempt + 1))
    raise LLMError(f"Ollama not reachable at {config.OLLAMA_URL} ({last}); is `ollama serve` running?") from last
