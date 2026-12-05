"""Read and validate data/manifest.csv, the hand-kept list of downloaded documents.

Run: python -m src.ingest.manifest check
"""

from __future__ import annotations

import csv
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from src import config

COLUMNS = [
    "ref_no", "title", "type", "entity_type", "issue_date", "effective_date",
    "early_adoption", "amends", "file", "source_url", "downloaded_on", "notes",
]
DOC_TYPES = {"direction", "amendment", "circular"}


@dataclass(frozen=True)
class Document:
    """One row of the manifest."""

    ref_no: str
    title: str
    type: str
    entity_type: str
    issue_date: date
    effective_date: date
    early_adoption: bool
    amends: str  # ref_no of the Direction an amendment changes (blank otherwise)
    file: Path
    source_url: str


def _parse_bool(value: str) -> bool:
    v = value.strip().lower()
    if v in {"true", "yes", "1"}:
        return True
    if v in {"false", "no", "0", ""}:
        return False
    raise ValueError(f"not a yes/no value: {value!r}")


def validate(path: Path = config.MANIFEST, raw_dir: Path = config.RAW_DIR) -> tuple[list[Document], list[str]]:
    """Return the parsed documents and a list of problems (empty list = all good)."""
    problems: list[str] = []
    docs: list[Document] = []
    if not path.exists():
        return docs, [f"{path} not found; copy templates/manifest.csv there"]

    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            return docs, [f"missing columns: {missing}"]
        seen: set[str] = set()
        for line_no, row in enumerate(reader, start=2):
            where = f"line {line_no} ({row['ref_no'] or 'no ref_no'})"
            try:
                if not row["ref_no"].strip():
                    raise ValueError("ref_no is empty")
                if row["ref_no"] in seen:
                    raise ValueError("duplicate ref_no")
                if row["type"] not in DOC_TYPES:
                    raise ValueError(f"type must be one of {sorted(DOC_TYPES)}")
                issue = date.fromisoformat(row["issue_date"])
                effective = date.fromisoformat(row["effective_date"])
                if effective < issue:
                    raise ValueError("effective_date is before issue_date")
                file = raw_dir / row["file"]
                if not file.exists():
                    raise ValueError(f"file not found: {file}")
                docs.append(Document(
                    ref_no=row["ref_no"].strip(), title=row["title"].strip(), type=row["type"],
                    entity_type=row["entity_type"].strip(), issue_date=issue,
                    effective_date=effective, early_adoption=_parse_bool(row["early_adoption"]),
                    amends=row["amends"].strip(),
                    file=file, source_url=row["source_url"].strip(),
                ))
                seen.add(row["ref_no"])
            except ValueError as e:
                problems.append(f"{where}: {e}")
    for d in docs:
        if d.type == "amendment" and d.amends not in seen:
            problems.append(f"{d.ref_no}: amends {d.amends!r}, which is not in the manifest")
    return docs, problems


def main(argv: list[str]) -> int:
    """CLI entry point."""
    if argv[:1] != ["check"]:
        print("usage: python -m src.ingest.manifest check")
        return 2
    docs, problems = validate()
    for p in problems:
        print("PROBLEM", p)
    print(f"{len(docs)} documents OK, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
