"""LLM client: retries server errors, keeps the original time for cached replies (no real server)."""

import io
import json
import urllib.error

import pytest

from src import config, llm


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _ok():
    return FakeResp(json.dumps({"message": {"content": '{"a": 1}'}, "prompt_eval_count": 10,
                                "eval_count": 2}).encode())


@pytest.fixture
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "LLM_CACHE", tmp_path / "llm.sqlite")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)


def test_server_error_is_retried(monkeypatch, isolated):
    calls = []

    def urlopen(req, timeout):
        calls.append(1)
        if len(calls) == 1:
            raise urllib.error.HTTPError(req.full_url, 500, "boom", {}, io.BytesIO(b""))
        return _ok()
    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen)
    r = llm.chat([{"role": "user", "content": "hi"}])
    assert len(calls) == 2 and r.json() == {"a": 1} and r.tokens == 12


def test_gives_up_after_retries(monkeypatch, isolated):
    def urlopen(req, timeout):
        raise urllib.error.URLError("refused")
    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen)
    with pytest.raises(llm.LLMError):
        llm.chat([{"role": "user", "content": "hi"}], use_cache=False)


def test_unescaped_quotes_are_salvaged():
    r = llm.Reply('{"answer": "The word "gizmo" was first used in 1901 [mq_1].", "citations": ["mq_1"], '
                  '"refused": false}', 0, 0, 0.0)
    assert r.json() == {"answer": 'The word "gizmo" was first used in 1901 [mq_1].', "citations": ["mq_1"],
                        "refused": False}
    plan = llm.Reply('Sure: {"enough": false, "next_query": "capital of "Peru""}', 0, 0, 0.0)
    assert plan.json() == {"enough": False, "next_query": 'capital of "Peru"'}
    assert llm.Reply("no json here", 0, 0, 0.0).json() == {}


def test_repeat_limit_falls_back_to_plain_mode(monkeypatch, isolated):
    formats = []

    def urlopen(req, timeout):
        body = json.loads(req.data)
        formats.append(body.get("format"))
        if body.get("format") == "json":
            raise urllib.error.HTTPError(req.full_url, 500, "x", {}, io.BytesIO(
                b'{"error":"prediction aborted, token repeat limit reached"}'))
        return _ok()
    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen)
    assert llm.chat([{"role": "user", "content": "q"}]).json() == {"a": 1}
    assert formats == ["json", None]                     # no blind retries of the aborting request


def test_answer_step_turns_aborted_output_into_refusal(monkeypatch):
    from src.answer import answer
    from src.retrieve.store import Hit

    def boom(*a, **k):
        raise llm.LLMOutputError("prediction aborted")
    monkeypatch.setattr(llm, "chat", boom)
    a = answer("q", None, [Hit("mq_1", "t")])
    assert a.refused and "aborted" in a.reason


def test_cached_reply_keeps_original_seconds(monkeypatch, isolated):
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda req, timeout: _ok())
    first = llm.chat([{"role": "user", "content": "same"}])
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda req, timeout: pytest.fail("should be cached"))
    again = llm.chat([{"role": "user", "content": "same"}])
    assert again.cached and again.seconds == first.seconds and again.tokens == first.tokens
