import pytest
from conftest import FakeClient

from modules.sentiment_handler import SentimentAnalyzer, normalize_sentiment


@pytest.mark.parametrize("raw, expected", [
    ("Positive", "Positive"),
    (" negative.\n", "Negative"),
    ("NEUTRAL", "Neutral"),
    ("I think it's positive", "Neutral"),  # chatty answers are rejected
    ("", "Neutral"),
])
def test_normalize_sentiment(raw, expected):
    assert normalize_sentiment(raw) == expected


def test_analyzer_sends_few_shot_prompt():
    client = FakeClient("Negative")
    analyzer = SentimentAnalyzer(client=client, model="test-model")

    assert analyzer.get_sentiment("still waiting on support") == "Negative"

    call = client.chat.completions.calls[0]
    assert call["model"] == "test-model"
    assert call["temperature"] == 0
    assert call["messages"][0]["role"] == "system"
    assert call["messages"][-1]["content"] == "Message: still waiting on support"


def test_disabled_without_llm_config(monkeypatch):
    from modules import sentiment_handler

    monkeypatch.setattr(sentiment_handler, "LLM_API_KEY", "")
    monkeypatch.setattr(sentiment_handler, "LLM_BASE_URL", None)

    analyzer = SentimentAnalyzer()
    assert analyzer.enabled is False
    assert analyzer.get_sentiment("anything") is None
