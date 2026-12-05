# RegTime

Answers questions about RBI rules for Small Finance Banks as they stood on a chosen date, follows links between documents, and cites every clause it uses.

> **Not legal or compliance advice.** RegTime is a student research project. Its answers can be wrong or out of date. Always read the original RBI document.

RBI documents are not included in this repository. Download them by hand from rbi.org.in and record them in `data/manifest.csv` (see `templates/`). Content is reproduced with acknowledgement to the Reserve Bank of India, cited by reference number and paragraph.

## Setup (Windows)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # then set a password
docker compose up -d
```

## Phase 1: documents, versions, links

```powershell
python -m src.ingest.manifest check      # validate data/manifest.csv
python -m src.ingest.run                 # extract, split, parse, version, load
python -m src.evaluate.check_changes     # score against data/gold/changes_hand.csv
pytest -q
```

Status and plan: see `context.md`.
