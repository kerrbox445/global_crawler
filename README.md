# 📡 Telegram Community Crawler

**Community analytics for Telegram groups.** The bot sits in your groups, records every join, leave, ban and message, runs AI sentiment and topic detection in the background, and sends moderators a daily community health report.

Based on a production crawler I ran on large Telegram communities, rewritten as a clean, generic open-source version.

![CI](https://github.com/kerrbox445/telegram-community-crawler/actions/workflows/ci.yml/badge.svg)

---

## What it does

| | |
|---|---|
| **Member tracking** | Joins, leaves and bans, worked out from Telegram's raw status changes |
| **Message tracking** | Metadata for every message: who, where, when, length, replies |
| **AI sentiment** | Few-shot LLM classification (Positive / Neutral / Negative), works with any OpenAI-compatible API |
| **Topic detection** | Config-driven keyword matching (bugs, support, scams, tickers...) |
| **Daily report** | Per-group activity, net growth, sentiment split, top topics, and an alert on negative days |
| **Data export** | Daily JSON Lines in Hive-style partitions (`dt=YYYY-MM-DD`), optional upload to S3 |

## Example report

```
📊 Community Report 2026-12-05

Product Community EN
• Messages: 1284 from 312 users
• Joined 87 · Left 21 · Banned 4 (net +62)
• Sentiment: Positive 31% · Neutral 52% · Negative 17%
• Top topics: support (64), bugs (41), events (18)

Product Community FR
• Messages: 402 from 96 users
• Joined 12 · Left 9 · Banned 0 (net +3)
• Sentiment: Positive 18% · Neutral 39% · Negative 43%
• Top topics: bugs (57), support (22)
⚠️ High negative sentiment, check the chat
```

## Architecture

```mermaid
flowchart LR
    TG[Telegram groups] -->|updates| H[Event handlers<br/>main.py]
    H -->|every event| DB[(SQLite)]
    H -->|message text| Q[asyncio.Queue]
    Q --> W[Workers]
    W --> K[keyword_handler]
    W --> S[sentiment_handler<br/>LLM]
    W -->|analysis| DB

    J[Daily job] --> R[report_handler]
    DB --> R
    R -->|HTML report| ADM[Admin chat]
    J --> E[export_handler]
    DB --> E
    E --> F[JSONL dt=YYYY-MM-DD]
    E -.->|optional| S3[(S3)]
```

## Design choices

1. **The AI never blocks the bot.** Handlers save the event and drop the text into an `asyncio.Queue`. Worker tasks run the LLM call in a thread. A slow or failing model never delays event recording.
2. **Backpressure instead of memory leaks.** The queue has a size limit. During a raid or spam wave, extra analysis jobs are dropped and counted, while the raw events are still stored. `/report` shows pending and dropped jobs.
3. **Privacy by default.** Message text is analyzed in memory and **not stored** unless `STORE_MESSAGE_TEXT=true`. The database keeps metadata and the analysis results only.
4. **Strict LLM output.** The model can only return one of three labels. Anything else becomes `Neutral`, so a chatty answer never gets into the data. No API key configured? Sentiment is switched off and everything else keeps running.
5. **Config, not code.** Topics live in `config/keywords.json`. The same crawler tracks product feedback, scam reports or crypto tickers.
6. **Data-lake friendly.** Exports use Hive-style partitions that Athena, Spark or DuckDB can query directly.

## Project structure

```
telegram-community-crawler/
├── main.py                    # handlers, commands, daily job
├── config/keywords.json       # topics to track
├── modules/
│   ├── constants.py           # env, paths, logger
│   ├── database_handler.py    # events + message_analysis tables
│   ├── member_events.py       # join / leave / ban detection
│   ├── keyword_handler.py     # topic matching
│   ├── sentiment_handler.py   # few-shot LLM sentiment
│   ├── analysis_queue.py      # background workers
│   ├── report_handler.py      # daily health report
│   ├── export_handler.py      # JSONL + S3
│   └── utils.py
├── deploy/                    # systemd service + CodeDeploy scripts
├── appspec.yml                # AWS CodeDeploy
└── tests/                     # offline tests, fake LLM client
```

## Setup

Needs Python 3.11+.

```bash
git clone https://github.com/kerrbox445/telegram-community-crawler.git
cd telegram-community-crawler
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
cp .env.example .env            # fill in your values
python main.py
```

Then add the bot to your groups **as an admin**. Telegram only sends join and leave updates to admin bots.

**Commands** (users listed in `ADMIN_USER_IDS` only)

| Command | |
|---|---|
| `/report [YYYY-MM-DD]` | Report for a day, default today so far |
| `/export [YYYY-MM-DD]` | Export a day and receive the `.jsonl` file |

**Using a local model:** set `LLM_BASE_URL=http://localhost:11434/v1` and `LLM_MODEL=llama3.1` to run sentiment through Ollama for free.

## Deployment

`deploy/` holds a systemd unit and AWS CodeDeploy hooks. The bot runs as a dedicated non-root user, in a virtualenv, with automatic restart on failure. The `.env` file is provisioned on the server and never committed.

## Tests

```bash
pip install -r requirements-dev.txt
ruff check .
pytest -v
```

The tests cover topic matching, LLM output validation, member event classification, the queue (including backpressure), report aggregation and export. They use a temp database and a fake LLM client, so they run offline.

## Author

**Anas Sebbar**, community and automation builder. [LinkedIn](https://www.linkedin.com/in/anas-sebbar-b793b7158/)
