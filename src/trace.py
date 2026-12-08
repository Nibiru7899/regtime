"""Optional Langfuse tracing (SDK v5 API). On only when LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are set.

Hop logs are always kept in the result and in runs/*.jsonl; Langfuse is an
extra view. Any tracing error is swallowed so it can never change an answer.
"""

from __future__ import annotations

import contextlib
import logging
import os
from typing import Any, Iterator

log = logging.getLogger("regtime.trace")


class _NoSpan:
    def update(self, **_: Any) -> None:
        """Do nothing."""


def enabled() -> bool:
    """Are Langfuse keys configured?"""
    return bool(os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY"))


@contextlib.contextmanager
def span(name: str, input: Any = None) -> Iterator[Any]:
    """A Langfuse span if configured, otherwise a no-op object with .update()."""
    if not enabled():
        yield _NoSpan()
        return
    try:
        from langfuse import get_client
        cm = get_client().start_as_current_observation(as_type="span", name=name, input=input)
        s = cm.__enter__()
    except Exception as e:  # tracing must never break answering
        log.warning("Langfuse disabled: %s", e)
        yield _NoSpan()
        return
    try:
        yield s
    finally:
        with contextlib.suppress(Exception):
            cm.__exit__(None, None, None)
