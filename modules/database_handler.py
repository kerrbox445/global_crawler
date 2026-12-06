"""
SQLite storage.

    events            -> everything that happens in a group (joins, leaves, bans, messages, edits)
    message_analysis  -> AI results per message (sentiment, keywords), linked by event_id
"""

import json
import sqlite3
from contextlib import closing

from modules import constants


def get_connection() -> sqlite3.Connection:
    # read the path at call time so tests can use a temp file
    conn = sqlite3.connect(constants.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with closing(get_connection()) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS events (
                event_id   INTEGER PRIMARY KEY AUTOINCREMENT,
                group_id   INTEGER NOT NULL,
                group_name TEXT,
                user_id    INTEGER,
                event_type TEXT NOT NULL,
                details    TEXT,                          -- JSON
                created_at TEXT NOT NULL                  -- ISO UTC
            );

            CREATE TABLE IF NOT EXISTS message_analysis (
                event_id  INTEGER PRIMARY KEY REFERENCES events(event_id),
                sentiment TEXT,
                keywords  TEXT                           -- JSON list
            );

            CREATE INDEX IF NOT EXISTS idx_events_created ON events(created_at);
            CREATE INDEX IF NOT EXISTS idx_events_group ON events(group_id, event_type);
        """)
        conn.commit()


# --- WRITE ---

def record_event(group_id: int, group_name: str, user_id: int | None, event_type: str,
                 details: dict, created_at: str) -> int:
    with closing(get_connection()) as conn:
        cursor = conn.execute("""
            INSERT INTO events (group_id, group_name, user_id, event_type, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (group_id, group_name, user_id, event_type, json.dumps(details, ensure_ascii=False), created_at))
        conn.commit()
        return cursor.lastrowid


def save_analysis(event_id: int, sentiment: str | None, keywords: list[str]) -> None:
    with closing(get_connection()) as conn:
        conn.execute("""
            INSERT OR REPLACE INTO message_analysis (event_id, sentiment, keywords)
            VALUES (?, ?, ?)
        """, (event_id, sentiment, json.dumps(keywords)))
        conn.commit()


# --- READ ---

def get_events_between(start: str, end: str) -> list[dict]:
    """Events with their analysis (if any) in [start, end), ISO UTC strings."""
    with closing(get_connection()) as conn:
        rows = conn.execute("""
            SELECT e.*, a.sentiment, a.keywords
            FROM events e
            LEFT JOIN message_analysis a ON a.event_id = e.event_id
            WHERE e.created_at >= ? AND e.created_at < ?
            ORDER BY e.event_id
        """, (start, end)).fetchall()

    events = []
    for row in rows:
        event = dict(row)
        event["details"] = json.loads(event["details"] or "{}")
        event["keywords"] = json.loads(event["keywords"]) if event["keywords"] else []
        events.append(event)
    return events
