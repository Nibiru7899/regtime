"""End-to-end phase 1 pipeline on made-up documents (no database)."""

import csv
from datetime import date

from src import config
from src.evaluate import check_changes
from src.ingest import run as pipeline
from src.ingest.extract import normalise

DIRECTION = """\
Widget Bank Lending Directions, 2099
1. Short title.
2. Limits.
(1) A lender shall not lend more than 10 widgets.
(2) Staff are exempt.
3. Reports are yearly.
"""
AMENDMENT = """\
Widget Bank Lending (Amendment) Directions, 2099
1. In paragraph 2(1), for the words "10 widgets", the words "20 widgets" shall be substituted.
2. Paragraph 3 shall be deleted.
3. After paragraph 2(1), the following sub-paragraph shall be inserted:
"(1A) Gadgets count as widgets."
"""
HEADER = ["ref_no", "title", "type", "entity_type", "issue_date", "effective_date",
          "early_adoption", "amends", "file", "source_url", "downloaded_on", "notes"]


def _setup(tmp_path, monkeypatch):
    raw, interim = tmp_path / "raw", tmp_path / "interim"
    raw.mkdir()
    (raw / "dir.txt").write_text(DIRECTION, encoding="utf-8")
    (raw / "amd.txt").write_text(AMENDMENT, encoding="utf-8")
    with (tmp_path / "manifest.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerow(["DIR/1", "Widget Bank Lending Directions, 2099", "direction", "WB",
                    "2099-01-01", "2099-01-01", "no", "", "dir.txt", "", "", ""])
        w.writerow(["AMD/1", "Widget Bank Lending (Amendment) Directions, 2099", "amendment", "WB",
                    "2099-02-13", "2099-04-01", "yes", "DIR/1", "amd.txt", "", "", ""])
    with (tmp_path / "gold.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["amendment_ref", "target_ref", "change_type", "para_no", "anchor_para", "effective_date", "notes"])
        w.writerow(["AMD/1", "DIR/1", "amend_words", "2(1)", "", "2099-04-01", ""])
        w.writerow(["AMD/1", "DIR/1", "delete", "3", "", "2099-04-01", ""])
        w.writerow(["AMD/1", "DIR/1", "insert", "2(1A)", "2(1)", "2099-04-01", ""])
    for name, value in {
        "RAW_DIR": raw, "INTERIM_DIR": interim, "MANIFEST": tmp_path / "manifest.csv",
        "CORRECTIONS": tmp_path / "none.csv", "GOLD_CHANGES": tmp_path / "gold.csv",
        "EXTRACTED_CHANGES": interim / "changes_extracted.csv",
    }.items():
        monkeypatch.setattr(config, name, value)
    return interim


def test_pipeline_end_to_end(tmp_path, monkeypatch):
    interim = _setup(tmp_path, monkeypatch)
    assert pipeline.run(load_db=False) == 0
    assert (interim / "version_errors.txt").read_text().strip() == ""
    correct, total, missed, extra = check_changes.score(config.GOLD_CHANGES, config.EXTRACTED_CHANGES)
    assert (correct, total, missed, extra) == (3, 3, [], [])


def test_normalise_drops_page_numbers_and_joins_split_words():
    assert normalise("1. Rule about sub-\nparagraphs.\n  12  \nPage 3 of 9\n") == "1. Rule about sub-paragraphs.\n"


def test_normalise_drops_running_headers():
    header = "Reserve Bank of India (Widget Banks – Lending) Amendment Directions, 2099- (Revised)"
    text = f"1. One.\n{header}\n2. Two.\n{header}\n3. Three.\n{header}\n"
    assert normalise(text) == "1. One.\n2. Two.\n3. Three.\n"
