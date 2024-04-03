from dotenv import load_dotenv

load_dotenv()

from openai import AzureOpenAI
import pandas as pd

# File comes from downloading telegram outputs
df = pd.read_csv('./tg_bot_20240101_20240229.csv')
df['text'] = df['event_details'].apply(lambda t: t[6:])
dt = '2024-02-01'
texts = set(df[df.dt == dt]['text'])

user_messages = ''
for t in texts:
    user_messages += f'- {t}\n'

messages = [
    {
        "role": "system",
        "content": """You are a helpful assistant that will analyze the interesting topics from a list of user messages."""
    },
    {"role": "user",
     "content": f"List of user messages: {user_messages}\nGive a summary of commonly discussed topics in the above list of user messages."},
]

client = AzureOpenAI()
response = client.chat.completions.create(
    model="gpt-35-turbo",
    messages=messages,
    max_tokens=512,
    temperature=0.
)

print(response.choices[0].message.content)
