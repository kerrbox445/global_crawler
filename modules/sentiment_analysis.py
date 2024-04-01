# pip install
from dotenv import load_dotenv

load_dotenv()

from openai import AzureOpenAI

# These base messages serve as few shot examples. Can be extended.
base_messages = [
    {
        "role": "system",
        "content": """You are a helpful assistant that will analyze the sentiment of a user's message. 
There are three possible outcomes: Positive, Negative, Neutral"""
    },
    {"role": "user", "content": "User: cryptocurrency is going to the moon!"},
    {"role": "assistant", "content": "Positive"},
    {"role": "user", "content": "User: how to start trading on the platform?"},
    {"role": "assistant", "content": "Neutral"},
    {"role": "user", "content": "User: markets are not doing well recently"},
    {"role": "assistant", "content": "Negative"},
]

SENTIMENTS = ['Negative', 'Positive', 'Neutral']


def get_sentiment(text):
    # These 4 variables need to be set as environment variables
    # OPENAI_API_TYPE=azure
    # OPENAI_API_VERSION=2023-05-15
    # AZURE_OPENAI_ENDPOINT=<ENDPOINT URL>
    # AZURE_OPENAI_API_KEY=<API KEY>

    client = AzureOpenAI()

    messages = base_messages.copy()
    messages.append(
        {"role": "user", "content": f"User: {text}"},
    )

    response = client.chat.completions.create(
        model="gpt-35-turbo",
        messages=messages,
        max_tokens=8,
        temperature=0.
    )

    sentiment = response.choices[0].message.content
    if sentiment not in SENTIMENTS:
        return 'Neutral'
    return sentiment


if __name__ == '__main__':
    text = 'BTC to the moon!'
    print(get_sentiment(text))
