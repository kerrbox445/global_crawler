# pip install
import json

import nltk
import requests


def get_tokens():
    r = requests.get("https://api.binance.com/api/v3/exchangeInfo")
    result = r.json()

    tokens = set()
    for symbol_data in result['symbols']:
        tokens.add(symbol_data['baseAsset'].upper())
        tokens.add(symbol_data['quoteAsset'].upper())

    print(f"Total tokens: {len(tokens)}")

    return tokens


def load_synonyms(file_path):
    with open(file_path, 'r') as f:
        synonyms = json.load(f)

    return synonyms


# Get market ranking
def get_market_cap_ranking():
    params = {
        'vs_currency': 'usd',
        'order': 'market_cap_desc',
        'per_page': 250,  # Max 250 per page
        'page': 1,  # If need more than top 250 tokens, can increase page to find more
    }
    r = requests.get('https://api.coingecko.com/api/v3/coins/markets', params=params)
    result = r.json()
    return [(i['market_cap_rank'], i['symbol'].upper()) for i in result]


def get_synonyms_to_token_map(synonyms, tokens):
    synonyms_to_tokens_map = {t.lower(): t for t in tokens}
    for token, synonym_list in synonyms.items():
        for synonym in synonym_list:
            synonyms_to_tokens_map[synonym.lower()] = token
    return synonyms_to_tokens_map


class TokenAnalysis:
    def __init__(self, synonyms_file_path):
        self.synonyms = load_synonyms(synonyms_file_path)
        self.tokens = get_tokens()
        self.synonyms_to_token_map = get_synonyms_to_token_map(self.synonyms, self.tokens)

    def get_token_mentions(self, text):
        text = text.lower()
        tokenized_text = nltk.word_tokenize(text)

        # Other special rules for tokenization
        extended_tokens = []
        for t in tokenized_text:
            # 1. Split by /
            if '/' in t:
                extended_tokens.extend(t.split('/'))
            # 2. Remove $ prefixes
            if t.startswith('$'):
                extended_tokens.append(t[1:])
        tokenized_text.extend(extended_tokens)

        mentions = set()
        for t in tokenized_text:
            if t in self.synonyms_to_token_map:
                mentions.add(self.synonyms_to_token_map[t])

        return list(mentions)


if __name__ == '__main__':
    token_analysis = TokenAnalysis('./token_synonyms.json')
    mentions = token_analysis.get_token_mentions(
        'BTC is doing well recently. Rates for ETH/USDT here is better. Checkout $BNB!')
    print(mentions)

    market_cap_ranking = get_market_cap_ranking()
    print(market_cap_ranking[:10])
