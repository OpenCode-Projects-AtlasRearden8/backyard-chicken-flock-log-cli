import json

import pytest

from flocklog import summarizer
from flocklog.store import empty_log
from flocklog.summarizer import SummarizerError, _endpoint, build_prompt, summarize


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def read(self):
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _sample_data():
    data = empty_log()
    data["hens"].append({"name": "Nugget", "hatch_date": "2025-04-01", "status": "active"})
    data["feed_purchases"].append({"date": "2026-06-01", "kg": 10, "cost": 20})
    for offset in range(3):
        data["entries"].append(
            {
                "date": f"2026-06-0{offset + 1}",
                "eggs": 2,
                "feed_kg": 1.0,
                "molt": offset == 2,
                "predator": False,
                "notes": "",
                "treatments": [],
            }
        )
    return data


def test_endpoint_appends_chat_completions_once():
    assert _endpoint("http://localhost:11434/v1") == (
        "http://localhost:11434/v1/chat/completions"
    )
    assert _endpoint("http://localhost:11434/v1/") == (
        "http://localhost:11434/v1/chat/completions"
    )
    assert _endpoint("https://example.test/v1/chat/completions") == (
        "https://example.test/v1/chat/completions"
    )


def test_build_prompt_contains_key_numbers_and_disclaimer_context():
    from flocklog.analysis import compute_stats

    prompt = build_prompt(compute_stats(_sample_data()))
    assert "Active hens: 1" in prompt
    assert "6 total" in prompt
    assert "$2.00" in prompt
    assert "Nugget" in prompt
    assert "Trend signal:" in prompt


def test_summarize_posts_to_local_endpoint(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["body"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return _FakeResponse(
            {"choices": [{"message": {"content": "Eggs fell slightly; check molt."}}]}
        )

    monkeypatch.setattr(summarizer.urllib.request, "urlopen", fake_urlopen)
    result = summarize(_sample_data(), url="http://localhost:11434/v1", timeout=5)
    assert result == "Eggs fell slightly; check molt."
    assert captured["url"] == "http://localhost:11434/v1/chat/completions"
    assert captured["body"]["model"] == "llama3.2"
    assert captured["body"]["stream"] is False
    assert captured["timeout"] == 5
    assert "backyard chicken keeper" in captured["body"]["messages"][0]["content"]


def test_summarize_reports_unreachable_endpoint(monkeypatch):
    def fake_urlopen(request, timeout):
        raise summarizer.urllib.error.URLError("connection refused")

    monkeypatch.setattr(summarizer.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(SummarizerError, match="Could not reach"):
        summarize(_sample_data(), url="http://127.0.0.1:1/v1")


def test_summarize_rejects_unexpected_response(monkeypatch):
    def fake_urlopen(request, timeout):
        return _FakeResponse({"unexpected": True})

    monkeypatch.setattr(summarizer.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(SummarizerError, match="expected OpenAI chat format"):
        summarize(_sample_data())
