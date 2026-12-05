# RegTime: project context

## Goal

Answer questions about RBI rules for a chosen date, follow links between documents (multi-hop), and cite every clause used.
Claim to test: following document links finds all required passages more often than searching alone. It may turn out false; report that.
One student, about 8 weeks at about 15 hours a week.
Plan doc: https://claude.ai/artifact/MDG5FSJV6rsBMvTvMqwdyc

## Scope

- Rules for Small Finance Banks: Credit Facilities Directions, 2025 and the Directions they refer to. About 20 documents.
- English questions with a date.
- Out: other institution types, the whole archive, legal advice.

## Sources

- Credit Facilities Directions (RBI/DOR/2025-26/185, issued 28 Nov 2025):
  https://rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=13124  (PDF: https://rbidocs.rbi.org.in/rdocs/notification/PDFs/185MD.PDF)
- Amendments named in its footnotes (page ids for https://rbi.org.in/Scripts/NotificationUser.aspx?Id=...):
  13195 first, 4 Dec 2025 | 13351 revised, 30 Mar 2026 | 13481 second, 10 Jun 2026 | 13527 third, 23 Jun 2026 | 13560 fourth, 15 Jul 2026
- The 13 Feb 2026 amendment (id 13300) was SUPERSEDED by the revised one (13351), which applies from 1 Jul 2026
  or earlier on full adoption. Keep 13300 only as a supersession test case; never apply it.
- Dated versions of the Credit Facilities Directions: https://rbi.org.in/Scripts/NotificationPreVersion.aspx?id=13124
  (28 Nov 2025, 1 Apr 2026, 23 Jun 2026, 1 Jul 2026, 15 Jul 2026)
- MuSiQue (CC BY 4.0): https://github.com/stonybrooknlp/musique
- RBI terms: https://rbi.org.in/Scripts/Disclaimer.aspx
  Accurate reproduction with acknowledgement is allowed; caching and inner-page links are restricted without permission.
  Cite by reference number and paragraph in the app. Ask RBI before publishing.

## Data model

- documents: ref_no, title, type, entity_type, issue_date, effective_date, early_adoption (bool)
- clauses: clause_id, ref_no, para_no, text, valid_from, valid_to, embedding
- links: from_clause, to_clause_or_doc, type (amends, deletes, inserts, defines, refers_to)

## Methods compared

1. Single vector search
2. Hybrid search (PostgreSQL full text + pgvector) with reranker
3. Agent that searches repeatedly (max 5 hops)
4. Method 3 plus following document links

MuSiQue tests methods 1-3 only (it has no document links). Pool the passages of the sampled questions into one collection.

## Validation

- RBI test set: about 100 questions (30 one-hop, 30 two-hop, 25 three or more, 15 unanswerable).
- Fields: id, question, as_of_date, expected_answer, required_clause_ids, hops, split (tune or heldout).
- Half of each group is held out. A classmate writes at least 15.
- Metrics: all required clauses retrieved; answer correct; correct version for date; citation support (50 read by hand);
  correct and wrong refusals; time and cost. Report by hop count with counts and failures.
- Version check: compare rebuilt text with RBI's dated versions.

## Layout

    data/raw/  data/manifest.csv  data/corrections.csv
    src/ingest/  src/retrieve/  src/agent/  src/evaluate/  src/api/
    app/  eval/questions/  tests/
    docker-compose.yml  .github/workflows/ci.yml  README.md

## Phases (pass marks are project targets)

1. Documents, versions, links (weeks 1-2). Days 1-3: mark changes in 3 amendments by hand.
   Pass: at least 45 of 50 hand-checked changes extracted correctly. Below 35: mark links by hand on a smaller set.
2. Search baseline and test set (weeks 3-4): methods 1 and 2, citations, refusal, scoring script, MuSiQue.
   Pass: one command prints the score table on the tuning half.
3. Multi-hop agent (weeks 5-6): methods 3 and 4, routing, limits, hop logs, review 20 failures.
   Pass: both run on tuning half and MuSiQue (method 4 on RBI only) with a trace per answer.
4. Product and final scores (weeks 7-8): FastAPI, Streamlit hop path and old/new text, incremental indexing,
   Docker Compose, CI retrieval check, held-out scored once, README, demo, report.
   Pass: fresh clone runs from README; results table comes from logged runs.

## Still to decide

- Language model: hosted API or local via Ollama (decide in phase 2, then keep fixed).
- Embedding and reranker models (start with bge-small and bge-reranker-base).

## Status

Current phase: 1 (in progress, code built, waiting on documents).

Done (2026-12-05):
- Repo setup: git init, venv, pinned requirements.txt (phase 1 libs only), src/config.py, docker-compose.yml (pgvector/pgvector:pg17 on port 5433), .env.example, README with the not-advice notice.
- Templates for data/manifest.csv (adds an `amends` column), data/gold/changes_hand.csv, data/corrections.csv, explained in templates/README.md.
- src/ingest: manifest check, extract (PDF/HTML/txt), clauses (splitter, stable IDs, corrections), amendments (replace / amend_words / delete / insert), links (refers_to, defines, amends/deletes/inserts, unresolved list), versions (half-open dates), load, run (one command).
- src/evaluate/check_changes.py: scores raw parser output against the gold file.
- Tests use made-up text and cover date boundaries, amendment wording and a DB load plus as-of query on database regtime_test.

Data (2026-12-05): 6 PDFs in data/raw, all recorded in data/manifest.csv and checked against the PDFs: the base Directions RBI/DOR/2025-26/185 (original 28 Nov 2025 text) plus 5 amendments (RBI/2025-26/125, /259 Revised, RBI/2026-27/112, /151, /182). The 13 Feb 2026 amendment is not downloaded; /259 supersedes it from 1 Jul 2026, so the 5(11) example in Sources needs rechecking.

First real run (2026-12-05):
- Splitter fixed (number alone on a line, year mistaken for a paragraph, chapter/section headings, annexes, running page headers). The base now gives 867 clauses: paragraphs 1-435 with no gaps, plus chapter intros and Annex I-IV.
- Annex-IV is one clause of about 68k characters, which is too big to cite precisely. It needs an internal split.
Parser extended (2026-12-05):
- Every clause carries chapter and section (new DB columns).
- New wording handled: context sentences and relative refs, lists of inserted definitions (incl. "(xv)(A)", "(va)"), new sections or chapters, a whole chapter replaced, a chapter deleted "except ...", Annex inserted, Explanation added (`append`), "substituted with the following paragraph, namely:".
- Counting rules for the gold file are in templates/README.md. anchor_para is no longer scored.
- Real run: 92 change rows across the 5 amendments, 0 unparsed, 0 version errors, 992 clause versions, 162 links.
- Date checks in Postgres give the right text on the day before and the day of each change: 5(11), 4(1)(vii), 201/201A, 137A, 78, Chapter V.
- 48 tests pass.
- Remaining unresolved references:
  - 59 are to other Directions not in the manifest.
  - 4 are to paragraph numbers that do not exist, including 219J (the known RBI cross-reference mismatch).

Open:
- User: hand-mark at least 50 changes from 3 amendments in data/gold/changes_hand.csv, from the PDFs, following templates/README.md.
- Then run the phase 1 score (pass >= 45/50), and compare rebuilt text with RBI's dated versions.
- Split Annex-IV (68k characters) into citable parts.
- Download the Directions the base refers to (59 unresolved title references).
- Core logic was written by Claude at the user's request; walk-throughs still to do.
