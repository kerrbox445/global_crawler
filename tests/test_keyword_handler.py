from modules.keyword_handler import KeywordMatcher

matcher = KeywordMatcher({
    "_comment": "ignored",
    "bugs": ["bug", "crash"],
    "BTC": ["bitcoin"],
    "USDT": ["tether"],
})


def test_finds_synonyms_case_insensitive():
    assert matcher.find_mentions("The app keeps CRASHING... no wait, it's a Crash") == ["bugs"]


def test_topic_name_itself_matches():
    assert matcher.find_mentions("any bugs today?") == ["bugs"]


def test_dollar_prefix_and_pairs():
    assert matcher.find_mentions("$btc pumping, btc/usdt chart looks wild") == ["BTC", "USDT"]


def test_unique_mentions_in_order():
    assert matcher.find_mentions("tether then bitcoin then tether") == ["USDT", "BTC"]


def test_no_partial_word_matches():
    # "debug" contains "bug" but is a different word
    assert matcher.find_mentions("I need to debug this") == []


def test_comment_keys_are_ignored():
    assert matcher.find_mentions("_comment") == []


def test_default_config_loads():
    assert "bugs" in KeywordMatcher.from_config().find_mentions("found a bug")
