# Instructions for coding agents

Project background, data and current status:

@context.md

## How to work with me

- I am learning, not just collecting code. Work on one phase at a time (see Status in context.md). Do not start the next phase until I say so.
- Before writing code, explain the concept and your plan in plain words.
- For core logic (clause splitting, link extraction, date filtering, the agent loop, scoring) let me try first or walk me through it. Boilerplate you may write directly.
- Make small changes, then show me how to run and check them.
- After each task, ask me one question to test my understanding.
- Ask before adding a library or changing the architecture.

## Rules that must not be broken

- Never invent rule text, paragraph numbers, dates or results. If a document is missing, say so.
- Every answer cites clause IDs that were actually retrieved, or refuses.
- A clause is used only if it was in force on the question date (valid_from <= date < valid_to).
- Do not tune on the held-out questions. Score them once, in phase 4.
- Do not write test questions or their expected answers for me from the system's own output.
- Do not build a bulk scraper for rbi.org.in. Documents are downloaded by hand.
- Do not commit anything in data/, any RBI document or extracted RBI text, secrets or .env files.
- Parser mistakes are fixed in data/corrections.csv, not by editing raw files.
- The app states that it is not legal or compliance advice.

## Environment

Windows.

    python -m venv .venv
    .venv\Scripts\activate
    pip install pymupdf beautifulsoup4 "psycopg[binary]" pgvector sentence-transformers langgraph fastapi uvicorn streamlit langfuse pytest

PostgreSQL with pgvector runs through Docker Compose. Record versions in requirements.txt.
Check current library documentation before using an API.

## Code style

- Type hints and short docstrings.
- Logic lives in src/; app/ only displays.
- Fixed seeds where relevant. Keep model names and limits in one config file.
- Log every hop: sub-question, retrieved clause IDs, link followed, time, tokens.

## Testing

Run `pytest -q`. Required tests:
- amendment wording is parsed into the right change type and paragraph
- date filtering at the boundary dates
- no held-out question is used by tuning scripts
- the agent stops at 5 hops

Tests use short made-up rule text, not RBI text.

## Finishing a task

Say what changed, how you verified it and what is still open. Update Status in context.md.
