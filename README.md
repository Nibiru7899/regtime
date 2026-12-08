# RegTime

RegTime answers questions about the RBI rules for Small Finance Banks as they stood on a chosen date. It follows links between documents (multi-hop) and cites every clause it uses.

> **Not legal or compliance advice.** RegTime is a student research project. Its answers can be wrong or out of date. Always read the original RBI document.

This repository does not include any RBI documents. Download them by hand from rbi.org.in and record them in `data/manifest.csv` (see `templates/`). RBI content is reproduced with acknowledgement to the Reserve Bank of India and cited by reference number and paragraph.

## What it compares

| method | how it finds clauses |
|---|---|
| 1 | single vector search (bge-small) |
| 2 | hybrid search: PostgreSQL full text and pgvector, fused with RRF, then reranked with bge-reranker-base |
| 3 | an agent that repeats method 2 with new sub-questions, at most 5 hops |
| 4 | method 3, plus following stored document links (refers_to, defines, amends) |

Every method only uses clauses in force on the question date (`valid_from <= date < valid_to`). Each answer must cite at least one clause the method actually retrieved; if it cannot, it refuses. MuSiQue (CC BY 4.0) tests methods 1–3, since it has no document links.

## Setup (Windows)

You need Python 3.12, Docker Desktop and [Ollama](https://ollama.com).

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env          # then set a password
docker compose up -d            # PostgreSQL + pgvector on port 5433
ollama pull qwen2.5:7b          # the language model (runs locally)
```

The model names and every limit (top-k, hops, token budget, seed) are in `src/config.py`.

## 1. Documents, versions, links

```powershell
python -m src.ingest.manifest check      # validate data/manifest.csv
python -m src.ingest.run                 # extract, split, parse amendments, version, load
python -m src.evaluate.check_changes     # score the parser against data/gold/changes_hand.csv
```

Fix parser mistakes in `data/corrections.csv`, never in the raw files.

## 2. Search index and test sets

```powershell
python -m src.retrieve.index             # embed clauses (only new text is embedded)
python -m src.evaluate.musique load      # needs data/external/musique/musique_v1.0.zip
python -m src.evaluate.questions check   # validate eval/questions/rbi.jsonl (see eval/questions/README.md)
```

## 3. Scores

```powershell
python -m src.evaluate.score --dataset rbi --methods 1 2 3 4          # tuning half only
python -m src.evaluate.score --dataset musique --methods 1 2 3 --limit 50
python -m src.evaluate.final --methods 1 2 3 4                        # held-out half: ONCE, at the end
```

Each run logs every answer, including its hop trace, retrieved ids, time and tokens, to `runs/*.jsonl`. It also writes a summary table by hop count to `runs/*_summary.md`.

## 4. API and app

```powershell
uvicorn src.api.main:app --port 8000     # GET /health, POST /ask, GET /clause?id=..&as_of=..
streamlit run app/app.py                 # hop path and old/new text of cited clauses
```

Or run them in containers. Ollama stays on the host:

```powershell
docker compose --profile app up -d --build    # API on :8000, app on :8501
```

## Tests

```powershell
pytest -q                                 # made-up rule text only, no RBI text
python -m src.evaluate.retrieval_check    # recall@3 on a made-up fixture corpus (needs DB + models)
```

CI (`.github/workflows/ci.yml`) runs both.

## Layout

    src/ingest/    extract, split clauses, parse amendments, versions, links, load
    src/retrieve/  embeddings, index, store (date-filtered SQL), methods 1-2
    src/agent/     LangGraph agent, methods 3-4
    src/evaluate/  questions, metrics, score, final, MuSiQue, parser check
    src/api/       FastAPI
    app/           Streamlit (display only)
    sql/schema.sql database schema
    tests/         pytest

Status and plan: see `context.md`.
