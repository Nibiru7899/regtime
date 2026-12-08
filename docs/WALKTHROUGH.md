# RegTime walkthrough: how the core logic works

This is a reading guide for the code Claude wrote at your request. For each module it gives the idea in plain words, the file to read, and one question to check that you understood it. Read the modules in this order, because each one builds on the last.

## 1. Clauses: turning a document into citable pieces
File: `src/ingest/clauses.py`

- **The idea:** RBI text is numbered like `5`, `5(11)`, `219J`, `(a)`, `(i)`. The splitter reads the text line by line and starts a new clause when a line opens with a paragraph number that fits the expected sequence.
- **Rejecting false numbers:** a jump of more than `MAX_JUMP` is rejected. That stops a year like "1967" from being taken as paragraph 1967.
- **Annexes:** these are split at their section headings instead, e.g. `Annex-IV/B.6`.
- **Clause ids:** every clause gets a stable id, `<ref_no>:<para_no>`. The id does not change when the text changes, so links and citations keep working.
- **Parser mistakes:** these are fixed through `data/corrections.csv`, never by editing raw files.

Check: why must the id stay the same when an amendment rewrites the paragraph's text?

## 2. Amendments: reading "shall be substituted / deleted / inserted"
File: `src/ingest/amendments.py`

- **The idea:** an amendment is an instruction list. Regular expressions match the RBI wording and produce `Change(type, para_no, new_text)`. The types are `replace`, `amend_words`, `delete`, `insert` and `append`.
- **Context sentences:** a sentence like "In paragraph 5, ..." sets the paragraph that the following relative instructions apply to.
- **Unparsed sentences:** a sentence that looks like an instruction but matches no rule is reported as unparsed, never guessed.

Check: what should happen to a sentence that says "shall be omitted" if no rule handles "omitted"?

## 3. Versions: dates as half-open intervals
File: `src/ingest/versions.py`

- **The idea:** changes are applied in order of their effective dates. Each change closes the old version (`valid_to = effective date`) and opens a new one (`valid_from = effective date`).
- **The rule:** a version is in force on day d when `valid_from <= d < valid_to`. The end date is excluded, so on the day of a change exactly one version is in force. There is no gap and no overlap.
- **Deletion:** a deleted clause gets a `valid_to` and no new version.

Check: on the effective date itself, which version does the filter return, the old one or the new one? Why?

## 4. Links
File: `src/ingest/links.py`

- **Within a document:** "paragraph 9 above" becomes a `refers_to` link. A defined term becomes a `defines` link.
- **Amendments:** they produce `amends` / `deletes` / `inserts` links.
- **Unresolved references:** a reference to a document or paragraph that does not exist goes on the unresolved list, e.g. 219J or the 59 Directions not yet downloaded.

Check: why is an unresolved reference listed rather than linked to the "closest" paragraph?

## 5. Search: methods 1 and 2
Files: `src/retrieve/store.py`, `src/retrieve/methods.py`

- **The date filter lives in the SQL.** Every query carries `valid_from <= date AND (valid_to IS NULL OR date < valid_to)`, so a clause that is not in force can never be returned.
- **Method 1** embeds the question (bge-small) and takes the nearest clauses by cosine similarity.
- **Method 2** takes 50 candidates from vector search and 50 from PostgreSQL full text, then fuses them with RRF. RRF scores each item as the sum of `1 / (60 + rank)`, so items ranked well in both lists rise to the top. A cross-encoder then rereads the top 30 next to the question and keeps the best 8.

Check: why fuse by rank (RRF) instead of adding the two raw scores?

## 6. Answers and citations
File: `src/answer.py`

- **The idea:** the model may only use the numbered sources, and must cite their ids.
- **The check:** `check()` keeps only the citations that were actually retrieved. If none remain, the answer becomes a refusal.
- **Limits of the check:** it proves the citation exists. It does not prove the cited text supports the claim; the failure review found cases where it did not. That is why 50 answers are read by hand.

Check: give an example answer that passes `check()` but should still be marked wrong.

## 7. The agent: methods 3 and 4
File: `src/agent/graph.py` (LangGraph)

- **The loop:** `search → decide → (search again | answer)`.
- **search:** runs method 2 for the current sub-question. In method 4 it also follows stored links from what it found, taking only targets in force on the date.
- **decide:**
  - Stop at 5 hops or at the token budget.
  - Otherwise ask the model what fact is still missing, and what to search for next.
  - A repeated query, or one naming something that appears in no source, is re-asked once, then stops the loop.
- **answer:** picks 10 sources round-robin over the hops, so a hop-2 bridge passage is not crowded out by hop 1. It then uses the same checked answer step as methods 1 and 2.
- **Logging:** every hop is logged with its sub-question, retrieved ids, links followed, time and tokens.

Check: why does round-robin selection matter more for multi-hop questions than for one-hop questions?

## 8. Scoring without fooling yourself
Files: `src/evaluate/score.py`, `questions.py`, `final.py`, `failures.py`

- **Splits:**
  - RBI questions are `tune` or `heldout`. Only `final.py` may load held-out questions, and a test scans the code to enforce this.
  - MuSiQue is split by a hash of the question id: develop on `tune`, report on `test`.
- **Metrics:**
  - all required clauses retrieved
  - all required clauses in the answer context
  - answer correct
  - F1
  - half of the gold answer's words
  - right version for the date
  - refusals
  - time and tokens
- **Reporting:** results are reported by hop count. Every answer is logged to `runs/`.

Check: you tune the agent's prompt on the test half and it improves by 5 points. What exactly can you no longer claim?
