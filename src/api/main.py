"""HTTP API for RegTime.

Run: uvicorn src.api.main:app --port 8000

    GET  /health                 database and model server status, row counts
    POST /ask                    {question, as_of, method, dataset} -> answer, citations, hop trace
    GET  /clause?id=..&as_of=..  version in force, the version before it, word diff, full history

Every response carries the not-legal-advice disclaimer.
"""

from __future__ import annotations

import urllib.request
from datetime import date
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from src import config
from src.diff import clause_view
from src.qa import METHODS, ask
from src.retrieve.store import Store

app = FastAPI(title="RegTime", description=config.DISCLAIMER, version="0.1.0")


class AskIn(BaseModel):
    """A question for one method."""

    question: str = Field(min_length=3, max_length=1000)
    as_of: date | None = Field(None, description="Date the question is about (required for RBI)")
    method: int = Field(2, ge=1, le=4, description=str(METHODS))
    dataset: Literal["rbi", "musique"] = "rbi"


def _corpus(dataset: str) -> str:
    if dataset == "rbi":
        return "rbi"
    from src.evaluate.musique import CORPUS
    return CORPUS


@app.get("/health")
def health() -> dict:
    """Is the database reachable, and is the model server up?"""
    out: dict = {"disclaimer": config.DISCLAIMER, "llm_model": config.LLM_MODEL}
    try:
        store = Store("rbi")
        try:
            out["counts"] = store.counts()
        finally:
            store.close()
        out["database"] = "ok"
    except Exception as e:  # report, do not crash the health check
        out["database"] = f"error: {type(e).__name__}"
    try:
        urllib.request.urlopen(f"{config.OLLAMA_URL}/api/tags", timeout=3).close()
        out["llm_server"] = "ok"
    except OSError as e:
        out["llm_server"] = f"error: {type(e).__name__}"
    return out


@app.post("/ask")
def ask_endpoint(body: AskIn) -> dict:
    """Answer with citations and the hop trace, or refuse."""
    if body.dataset == "rbi" and body.as_of is None:
        raise HTTPException(422, "RBI questions need as_of (the date the question is about)")
    if body.dataset == "musique" and body.method == 4:
        raise HTTPException(422, "method 4 follows RBI document links; use methods 1-3 for MuSiQue")
    from src.llm import LLMError
    try:
        result = ask(body.question, body.as_of if body.dataset == "rbi" else None, body.method,
                     corpus=_corpus(body.dataset))
    except LLMError as e:
        raise HTTPException(503, f"language model unavailable: {e}") from e
    return result.to_dict()


@app.get("/clause")
def clause(id: str = Query(..., description="clause id, e.g. RBI/X/1:5(11)"),
           as_of: date | None = Query(None)) -> dict:
    """One clause: the version in force on as_of (or latest), the previous version, a word diff, history."""
    store = Store("rbi")
    try:
        versions = store.history(id)
    finally:
        store.close()
    if not versions:
        raise HTTPException(404, f"no clause with id {id}")
    view = clause_view(versions, as_of)
    return {"clause_id": id, "as_of": as_of, **view,
            "history": [{k: v for k, v in ver.items() if k != "text"} for ver in versions],
            "disclaimer": config.DISCLAIMER}
