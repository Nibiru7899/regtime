"""MuSiQue (CC BY 4.0) multi-hop benchmark: sample questions and pool their passages.

Run: python -m src.evaluate.musique load

Samples config.MUSIQUE_SAMPLE answerable dev questions with config.SEED, pools
all their paragraphs into one collection (duplicates merged), loads them into
the passages table and embeds them. The sample is written to
data/external/musique/sample.jsonl so every run uses the same questions.
"""

from __future__ import annotations

import hashlib
import json
import logging
import random
import re
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path

import psycopg

from src import config

log = logging.getLogger("regtime.musique")
CORPUS = f"musique_dev_{config.MUSIQUE_SAMPLE}"
SAMPLE_FILE = config.MUSIQUE_DIR / "sample.jsonl"
DEV_NAME = "musique_ans_v1.0_dev.jsonl"


@dataclass(frozen=True)
class MQuestion:
    """One sampled MuSiQue question."""

    id: str
    question: str
    answers: tuple[str, ...]       # answer + aliases
    supporting: tuple[str, ...]    # passage ids needed
    hops: int


def passage_id(title: str, text: str) -> str:
    """Stable id from content, so a paragraph shared by two questions is stored once."""
    return "mq_" + hashlib.sha1(f"{title}\n{text}".encode()).hexdigest()[:12]


def _dev_lines(folder: Path) -> list[str]:
    for p in folder.rglob(DEV_NAME):
        return p.read_text(encoding="utf-8").splitlines()
    zips = list(folder.glob("*.zip"))
    if zips:
        with zipfile.ZipFile(zips[0]) as z:
            name = next(n for n in z.namelist() if n.endswith(DEV_NAME))
            return z.read(name).decode("utf-8").splitlines()
    raise FileNotFoundError(f"{DEV_NAME} not found under {folder}")


def build_sample(folder: Path = config.MUSIQUE_DIR) -> tuple[list[MQuestion], dict[str, tuple[str, str]]]:
    """Sample answerable questions; return them and the pooled passages {id: (title, text)}."""
    records = [json.loads(l) for l in _dev_lines(folder) if l.strip()]
    records = [r for r in records if r.get("answerable", True)]
    rng = random.Random(config.SEED)
    sample = rng.sample(records, min(config.MUSIQUE_SAMPLE, len(records)))
    passages: dict[str, tuple[str, str]] = {}
    questions = []
    for r in sample:
        support = []
        for p in r["paragraphs"]:
            pid = passage_id(p["title"], p["paragraph_text"])
            passages[pid] = (p["title"], p["paragraph_text"])
            if p.get("is_supporting"):
                support.append(pid)
        hops = int(re.match(r"(\d)hop", r["id"])[1]) if re.match(r"(\d)hop", r["id"]) else len(support)
        questions.append(MQuestion(r["id"], r["question"], tuple([r["answer"], *r.get("answer_aliases", [])]),
                                   tuple(support), hops))
    return questions, passages


def split_of(question_id: str) -> str:
    """'tune' or 'test', fixed by a hash of the id (about half each)."""
    return "tune" if int(hashlib.sha1(question_id.encode()).hexdigest(), 16) % 2 == 0 else "test"


def load_sample(split: str = "all") -> list[MQuestion]:
    """The saved sample (run `load` first). split: 'all', 'tune' (develop on it) or 'test' (report on it)."""
    if split not in ("all", "tune", "test"):
        raise ValueError("split must be all, tune or test")
    if not SAMPLE_FILE.exists():
        raise FileNotFoundError(f"{SAMPLE_FILE} missing; run python -m src.evaluate.musique load")
    out = []
    for line in SAMPLE_FILE.read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        if split in ("all", split_of(d["id"])):
            out.append(MQuestion(d["id"], d["question"], tuple(d["answers"]), tuple(d["supporting"]), d["hops"]))
    return out


def load(url: str = config.DATABASE_URL) -> int:
    """Write the sample file, load pooled passages into the DB and embed them."""
    questions, passages = build_sample()
    SAMPLE_FILE.write_text("\n".join(json.dumps(q.__dict__ | {"answers": list(q.answers),
                                                               "supporting": list(q.supporting)})
                                     for q in questions) + "\n", encoding="utf-8")
    schema = (config.ROOT / "sql" / "schema.sql").read_text(encoding="utf-8")
    with psycopg.connect(url) as conn, conn.cursor() as cur:
        cur.execute(schema)
        cur.execute("DELETE FROM passages WHERE corpus = %s", (CORPUS,))
        cur.executemany("INSERT INTO passages (passage_id, corpus, title, text) VALUES (%s, %s, %s, %s)"
                        " ON CONFLICT (passage_id) DO NOTHING",
                        [(pid, CORPUS, t, x) for pid, (t, x) in passages.items()])
        conn.commit()
    from src.retrieve.index import index_passages
    cached, new = index_passages(url)
    log.info("%d questions, %d passages (%d embeddings cached, %d new)", len(questions), len(passages), cached, new)
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    sys.exit(load() if sys.argv[1:] == ["load"] else (print("usage: python -m src.evaluate.musique load") or 2))
