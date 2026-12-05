"""Phase 1 pipeline: manifest -> text -> clauses -> changes -> versions -> links -> PostgreSQL.

Run: python -m src.ingest.run            (add --no-db to skip loading)

Reports written to data/interim/:
    <ref>.txt                  extracted text per document
    changes_extracted.csv      raw parser output (scored by src.evaluate.check_changes)
    unparsed.txt               amendment sentences no pattern understood
    version_errors.txt         changes that could not be applied
    unresolved_refs.csv        references not matched to a known clause or document
"""

from __future__ import annotations

import argparse
import csv
import logging
import sys
from dataclasses import asdict, replace

from src import config
from src.ingest import manifest
from src.ingest.amendments import Change, expand_changes, parse_amendment
from src.ingest.clauses import Clause, apply_corrections, load_corrections, split_clauses
from src.ingest.extract import extract, safe_name
from src.ingest.links import change_links, definition_links, reference_links
from src.ingest.versions import DatedChange, build_versions

log = logging.getLogger("regtime.ingest")
CHANGE_FIELDS = ["amendment_ref", "target_ref", "change_type", "para_no", "anchor_para",
                 "old_words", "new_words", "new_text", "source"]


def correct_changes(changes: list[Change], corrections: list[dict[str, str]]) -> list[Change]:
    """Hand fixes for parsed changes: field 'change_para_no' or 'change_type'."""
    out = []
    for ch in changes:
        for fix in corrections:
            if fix["ref_no"] == ch.amendment_ref and fix["para_no"] == ch.para_no:
                if fix["field"] == "change_para_no" and fix["wrong"] == ch.para_no:
                    ch = replace(ch, para_no=fix["right"])
                elif fix["field"] == "change_type" and fix["wrong"] == ch.change_type:
                    ch = replace(ch, change_type=fix["right"])
        out.append(ch)
    return out


def run(load_db: bool = True) -> int:
    """Run the whole phase 1 pipeline; return a process exit code."""
    docs, problems = manifest.validate(config.MANIFEST, config.RAW_DIR)
    if problems:
        for p in problems:
            log.error("manifest: %s", p)
        return 1
    if not docs:
        log.error("manifest has no documents yet; see templates/README.md")
        return 1

    config.INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    corrections = load_corrections(config.CORRECTIONS)
    by_ref = {d.ref_no: d for d in docs}

    texts: dict[str, str] = {}
    for d in docs:
        texts[d.ref_no] = extract(d.file)
        (config.INTERIM_DIR / f"{safe_name(d.ref_no)}.txt").write_text(texts[d.ref_no], encoding="utf-8")

    base: dict[str, list[Clause]] = {}
    for d in docs:
        if d.type != "amendment":
            base[d.ref_no] = apply_corrections(split_clauses(d.ref_no, texts[d.ref_no]), corrections)
            log.info("%s: %d clauses", d.ref_no, len(base[d.ref_no]))

    raw_changes: list[Change] = []
    unparsed_lines: list[str] = []
    for d in docs:
        if d.type == "amendment":
            changes, unparsed = parse_amendment(d.ref_no, d.amends, texts[d.ref_no])
            raw_changes += changes
            unparsed_lines += [f"{d.ref_no}\t{u}" for u in unparsed]
            log.info("%s: %d changes, %d unparsed sentences", d.ref_no, len(changes), len(unparsed))

    raw_changes = expand_changes(raw_changes, base)
    with config.EXTRACTED_CHANGES.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CHANGE_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows({k: v for k, v in asdict(c).items() if k != "new_clauses"} for c in raw_changes)
    (config.INTERIM_DIR / "unparsed.txt").write_text("\n".join(unparsed_lines) + "\n", encoding="utf-8")

    changes = correct_changes(raw_changes, corrections)
    versions, errors = [], []
    for ref, clauses in base.items():
        dated = [DatedChange(c, by_ref[c.amendment_ref].effective_date)
                 for c in changes if c.target_ref == ref]
        v, e = build_versions(clauses, by_ref[ref].effective_date, dated)
        versions += v
        errors += e
    (config.INTERIM_DIR / "version_errors.txt").write_text("\n".join(errors) + "\n", encoding="utf-8")

    # Links are extracted from every version's text, then de-duplicated.
    all_clauses = [Clause(v.ref_no, v.para_no, v.text, i, v.chapter, v.section) for i, v in enumerate(versions)]
    known = {c.clause_id for c in all_clauses}
    titles = {d.title: d.ref_no for d in docs}
    ref_links, unresolved = reference_links(all_clauses, known, titles)
    links = sorted(set(change_links(changes) + ref_links + definition_links(all_clauses)),
                   key=lambda l: (l.type, l.from_clause, l.to_clause_or_doc))
    with (config.INTERIM_DIR / "unresolved_refs.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["from_clause", "mention", "reason"])
        w.writerows(sorted({(u.from_clause, u.mention, u.reason) for u in unresolved}))

    log.info("%d documents, %d clause versions, %d links, %d version errors, %d unresolved refs",
             len(docs), len(versions), len(links), len(errors), len(unresolved))
    if load_db:
        from src.ingest.load import load_all
        load_all(docs, versions, links)
        log.info("loaded into %s", config.DATABASE_URL.rsplit("@", 1)[-1])
    return 0


def main() -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-db", action="store_true", help="skip loading into PostgreSQL")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    return run(load_db=not args.no_db)


if __name__ == "__main__":
    sys.exit(main())
