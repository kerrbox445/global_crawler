"""
Keyword / topic mention detection.

Topics and their synonyms live in config/keywords.json, so the same crawler
can track crypto tickers, product features or anything else.
"""

import json
import re

from modules import constants

WORD_PATTERN = re.compile(r"[\w$]+(?:/[\w$]+)*", re.UNICODE)


class KeywordMatcher:
    def __init__(self, topics: dict[str, list[str]]):
        # flatten to {synonym: topic} for O(1) lookups per word
        self.synonym_to_topic: dict[str, str] = {}
        for topic, synonyms in topics.items():
            if topic.startswith("_"):
                continue  # skip _comment keys
            self.synonym_to_topic[topic.lower()] = topic
            for synonym in synonyms:
                self.synonym_to_topic[synonym.lower()] = topic

    @classmethod
    def from_config(cls, path=None) -> "KeywordMatcher":
        path = path or constants.KEYWORDS_CONFIG_PATH
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f))

    def tokenize(self, text: str) -> list[str]:
        words = []
        for raw in WORD_PATTERN.findall(text.lower()):
            # "btc/usdt" -> "btc", "usdt" and "$btc" -> "btc"
            for part in raw.split("/"):
                words.append(part.lstrip("$"))
        return [w for w in words if w]

    def find_mentions(self, text: str) -> list[str]:
        """Unique topics mentioned in the text, in order of first appearance."""
        mentions: list[str] = []
        for word in self.tokenize(text):
            topic = self.synonym_to_topic.get(word)
            if topic and topic not in mentions:
                mentions.append(topic)
        return mentions
