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

# Models (phase 2 decides the language model; keep these fixed once chosen).
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIM = 384
RERANKER_MODEL = "BAAI/bge-reranker-base"
LLM_MODEL: str | None = None  # decided in phase 2

# Limits
MAX_HOPS = 5
SEED = 42

# Phase 1 pass marks
PASS_CHANGES = 45
FALLBACK_BELOW = 35
