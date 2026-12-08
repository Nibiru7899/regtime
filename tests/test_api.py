"""API input checks that need no database or model."""

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from src.api.main import app  # noqa: E402

client = TestClient(app)


def test_rbi_question_needs_a_date():
    r = client.post("/ask", json={"question": "What is the widget cap?", "method": 2})
    assert r.status_code == 422 and "as_of" in r.text


def test_method_4_is_rbi_only():
    r = client.post("/ask", json={"question": "Who built the widget?", "method": 4, "dataset": "musique"})
    assert r.status_code == 422


def test_method_must_be_1_to_4():
    r = client.post("/ask", json={"question": "What is the widget cap?", "method": 7, "as_of": "2026-01-02"})
    assert r.status_code == 422


def test_docs_carry_the_disclaimer():
    assert "not legal or compliance advice" in client.get("/openapi.json").json()["info"]["description"]
