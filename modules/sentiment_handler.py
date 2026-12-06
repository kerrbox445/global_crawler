"""
Message sentiment with a few-shot LLM prompt.

Works with any OpenAI-compatible API: set LLM_BASE_URL for Azure, OpenRouter,
Ollama, etc. The model can only answer with one of three labels; anything
else falls back to Neutral, so bad outputs never reach the database.
"""

from openai import OpenAI, OpenAIError

from modules.constants import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, logger

SENTIMENTS = ("Positive", "Negative", "Neutral")
FALLBACK_SENTIMENT = "Neutral"

# few-shot examples, extend them to fit your community's tone
FEW_SHOT_MESSAGES = [
    {
        "role": "system",
        "content": (
            "You classify the sentiment of messages from an online community chat. "
            "Answer with exactly one word: Positive, Negative or Neutral."
        ),
    },
    {"role": "user", "content": "Message: the new update is amazing, great job team!"},
    {"role": "assistant", "content": "Positive"},
    {"role": "user", "content": "Message: how do I change my username?"},
    {"role": "assistant", "content": "Neutral"},
    {"role": "user", "content": "Message: support still hasn't answered my ticket after 3 days"},
    {"role": "assistant", "content": "Negative"},
]


def normalize_sentiment(raw: str) -> str:
    """'positive.' or ' Positive\\n' -> 'Positive', anything unknown -> Neutral."""
    cleaned = raw.strip().strip(".!").capitalize()
    return cleaned if cleaned in SENTIMENTS else FALLBACK_SENTIMENT


def build_default_client() -> OpenAI | None:
    if LLM_BASE_URL:
        # local servers like Ollama don't need a real key
        return OpenAI(api_key=LLM_API_KEY or "not-needed", base_url=LLM_BASE_URL)
    if LLM_API_KEY:
        return OpenAI(api_key=LLM_API_KEY)
    logger.warning("No LLM_API_KEY or LLM_BASE_URL set, sentiment analysis disabled")
    return None


class SentimentAnalyzer:
    def __init__(self, client: OpenAI | None = None, model: str = LLM_MODEL):
        self.client = client or build_default_client()
        self.model = model

    @property
    def enabled(self) -> bool:
        return self.client is not None

    def get_sentiment(self, text: str) -> str | None:
        """Returns a label, or None when no LLM is configured (keywords still get tracked)."""
        if not self.enabled:
            return None

        messages = [*FEW_SHOT_MESSAGES, {"role": "user", "content": f"Message: {text}"}]
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=5,
                temperature=0,
            )
        except OpenAIError as e:
            logger.error(f"Sentiment request failed: {e}")
            return FALLBACK_SENTIMENT

        return normalize_sentiment(response.choices[0].message.content or "")
