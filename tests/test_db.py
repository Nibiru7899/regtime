"""Load made-up data into a separate test database and run the as-of query.

Skipped when PostgreSQL is not reachable. Uses database 'regtime_test', never
the main one, so real data is not touched.
"""

from datetime import date
from pathlib import Path

import pytest

from src import config
from src.ingest.amendments import Change
from src.ingest.clauses import split_clauses
from src.ingest.manifest import Document
from src.ingest.versions import DatedChange, build_versions

psycopg = pytest.importorskip("psycopg")

AS_OF_SQL = """
SELECT text FROM clauses
WHERE clause_id = %s AND valid_from <= %s AND (valid_to IS NULL OR %s < valid_to)
"""


@pytest.fixture(scope="module")
def test_url():
    base, _, _ = config.DATABASE_URL.rpartition("/")
    try:
        with psycopg.connect(config.DATABASE_URL, autocommit=True, connect_timeout=3) as conn:
            exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = 'regtime_test'").fetchone()
            if not exists:
                conn.execute("CREATE DATABASE regtime_test")
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL not reachable; run docker compose up -d")
    return f"{base}/regtime_test"


def test_load_and_query_as_of(test_url):
    from src.ingest.load import load_all

    docs = [
        Document("DIR/1", "Widget Directions", "direction", "WB", date(2099, 1, 1), date(2099, 1, 1),
                 False, "", Path("x"), ""),
        Document("AMD/1", "Widget Amendment", "amendment", "WB", date(2099, 2, 13), date(2099, 4, 1),
                 True, "DIR/1", Path("y"), ""),
    ]
    base = split_clauses("DIR/1", "1. Scope.\n2. Lend at most 10 widgets.\n")
    versions, errors = build_versions(base, date(2099, 1, 1), [DatedChange(
        Change("AMD/1", "DIR/1", "amend_words", "2", old_words="10", new_words="20"), date(2099, 4, 1))])
    assert errors == []
    load_all(docs, versions, [], url=test_url)

    with psycopg.connect(test_url) as conn:
        before = conn.execute(AS_OF_SQL, ("DIR/1:2", date(2099, 3, 31), date(2099, 3, 31))).fetchall()
        on = conn.execute(AS_OF_SQL, ("DIR/1:2", date(2099, 4, 1), date(2099, 4, 1))).fetchall()
        has_vector = conn.execute("SELECT 1 FROM pg_extension WHERE extname = 'vector'").fetchone()
    assert before == [("Lend at most 10 widgets.",)]
    assert on == [("Lend at most 20 widgets.",)]
    assert has_vector
