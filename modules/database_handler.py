import sqlite3
import os
from modules.constants import root_path
from datetime import datetime
import json
from modules.utils import logger
import asyncio


# Create a mutex (lock) to synchronize access to the database
db_mutex = asyncio.Lock()

def create_tables():
    db_name = os.path.join(root_path, 'data', 'database.db')
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    # Create events_table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS events_table (
            event_id INTEGER PRIMARY KEY,
            group_id INTEGER,
            user_id INTEGER,
            event_type TEXT,
            event_details TEXT,
            event_handle TEXT,
            timestamp TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()


async def record_event(group_id, user_id, event_type, event_details, event_handle):
    db_name = os.path.join(root_path, 'data', 'database.db')

    async with db_mutex:
        conn = sqlite3.connect(db_name)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO events_table (group_id, user_id, event_type, event_details, event_handle, timestamp)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ''', (group_id, user_id, event_type, event_details, event_handle))
        conn.commit()
        conn.close()


def get_events():
    db_name = os.path.join(root_path, 'data', 'database.db')
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM events_table')
    events = cursor.fetchall()
    conn.close()
    return events


def convert_db_to_json():
    today = datetime.now().strftime('%Y-%m-%d')
    data = get_events()
    try:
        with open(os.path.join(root_path, 'data', 's3_sync', f'crawler_data_{today}.json'), 'w') as json_file:
            for item in data:
                json.dump(item, json_file)
                json_file.write('\n')
            return json_file
    except FileNotFoundError:
        logger.critical(f"{today}.json file not found")


def get_last_event_handle(user_id, event_handle):
    db_name = os.path.join(root_path, 'data', 'database.db')
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT event_handle
        FROM events_table
        WHERE user_id = ?
        ORDER BY event_id DESC
        LIMIT 1
    ''', (user_id,))
    result = cursor.fetchone()
    conn.close()
    if result:
        last_event_handle = result[0]
        return last_event_handle != event_handle


# Usage example:
if __name__ == "__main__":


    create_tables()
    # Record an event
    record_event(group_id=1, user_id=101, event_type="Join", event_details="User joined the group", event_handle='aze')

    # Retrieve all events
    events = get_events()
    for event in events:
        print(event)
    print(get_last_event_handle(101, 'username'))