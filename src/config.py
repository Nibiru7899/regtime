"""All settings in one place: paths, database, model names, limits, seeds."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW_DIR = DATA / "raw"
INTERIM_DIR = DATA / "interim"
MANIFEST = DATA / "manifest.csv"
CORRECTIONS = DATA / "corrections.csv"
GOLD_CHANGES = DATA / "gold" / "changes_hand.csv"
EXTRACTED_CHANGES = INTERIM_DIR / "changes_extracted.csv"


def _load_dotenv(path: Path = ROOT / ".env") -> None:
    """Read KEY=VALUE lines from .env into os.environ (existing vars win)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


_load_dotenv()

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://regtime:change-me@localhost:5433/regtime"
)

# Models. Decided in phase 2 (2026-12-05): local model through Ollama. Keep fixed from here on.
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIM = 384
EMBED_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "  # bge query instruction
RERANKER_MODEL = "BAAI/bge-reranker-base"
MODELS_DIR = DATA / "models"   # a model folder here (e.g. downloaded with curl) is used instead of the HF cache
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
LLM_MODEL = os.environ.get("REGTIME_LLM_MODEL", "qwen2.5:7b")   # fixed for scored runs; override only for smoke tests
LLM_TEMPERATURE = 0.0
LLM_NUM_CTX = 8192          # context window passed to Ollama
LLM_MAX_TOKENS = 600        # per reply
LLM_TIMEOUT_S = 300
LLM_RETRIES = 3             # retries on server errors / dropped connections
LLM_CACHE = DATA / "cache" / "llm.sqlite"  # identical requests are answered from here

# Retrieval
TOP_K = 8                   # clauses given to the answer step
CANDIDATES = 50             # per retriever before fusion
RERANK_POOL = 30            # fused candidates the reranker scores
RRF_K = 60                  # reciprocal rank fusion constant
CLAUSE_CHARS = 2500         # clause text shown to the model is cut here

# Agent (phase 3)
MAX_HOPS = 5
TOKEN_BUDGET = 30000        # prompt + completion tokens per question
LINKS_PER_HOP = 6           # linked clauses added per hop (method 4)
ANSWER_SOURCES = 10         # sources the agent gives the answer step (round-robin over hops)
PLAN_SOURCES = 10           # sources shown, as excerpts, when the agent decides what to search next
PLAN_EXCERPT_CHARS = 800    # was 300; the failure review found bridge facts beyond the excerpt
PLAN_REASKS = 1             # re-ask once if the next query repeats or names something not in the sources
PLAN_MAX_TOKENS = 120
REPEAT_OVERLAP = 0.8        # a next query this similar (word Jaccard) to an earlier one counts as a repeat

# Evaluation
SEED = 42
QUESTIONS_RBI = ROOT / "eval" / "questions" / "rbi.jsonl"
MUSIQUE_DIR = DATA / "external" / "musique"
MUSIQUE_SAMPLE = 200        # answerable dev questions sampled with SEED
RUNS_DIR = ROOT / "runs"
HELDOUT_DONE = RUNS_DIR / "HELDOUT_SCORED"

DISCLAIMER = ("RegTime is a student research tool. Its answers are not legal or compliance advice "
              "and may be wrong or out of date; always check the original RBI document.")

# Phase 1 pass marks
PASS_CHANGES = 45
FALLBACK_BELOW = 35
