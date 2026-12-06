"""
Paths, environment variables and the shared logger.
"""

import logging
import os
from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

# ------ Paths ------
ROOT_PATH = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_PATH / "data"
EXPORT_DIR = DATA_DIR / "exports"
CONFIG_DIR = ROOT_PATH / "config"

DATA_DIR.mkdir(exist_ok=True)
EXPORT_DIR.mkdir(exist_ok=True)

DB_PATH = DATA_DIR / "crawler.db"
KEYWORDS_CONFIG_PATH = CONFIG_DIR / "keywords.json"

# ------ Environment Variables ------
load_dotenv(ROOT_PATH / ".env")

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
ADMIN_CHAT_ID = int(os.getenv("ADMIN_CHAT_ID", "0"))  # where daily reports go
ADMIN_USER_IDS = {int(x) for x in os.getenv("ADMIN_USER_IDS", "").split(",") if x.strip()}

# LLM, any OpenAI-compatible API (OpenAI, Azure, OpenRouter, Ollama...)
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL") or None
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")

# privacy: by default only metadata + analysis results are stored, not the message itself
STORE_MESSAGE_TEXT = os.getenv("STORE_MESSAGE_TEXT", "false").lower() == "true"

# optional S3 upload of the daily export
S3_BUCKET = os.getenv("S3_BUCKET", "")
S3_PREFIX = os.getenv("S3_PREFIX", "telegram-crawler")

TIMEZONE = ZoneInfo(os.getenv("TIMEZONE", "UTC"))
_report_hour, _report_minute = os.getenv("REPORT_TIME", "09:00").split(":")
REPORT_TIME = time(hour=int(_report_hour), minute=int(_report_minute), tzinfo=TIMEZONE)

# ------ Defaults ------
ANALYSIS_QUEUE_SIZE = 500
ANALYSIS_WORKERS = 2
MIN_MESSAGE_LENGTH_FOR_AI = 5  # skip "ok", "gm", emojis...

# ------ Logger ------
logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s:%(asctime)s:%(name)s:%(message)s",
    handlers=[
        logging.FileHandler(DATA_DIR / "log.txt", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logger = logging.getLogger("crawler")
