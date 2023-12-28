import sqlite3
import json
import os
from modules.constants import root_path
from modules.utils import logger
from datetime import datetime
import boto3


def events_table_to_json():
    conn = sqlite3.connect(os.path.join(root_path, 'data', 'database.db'))
    cursor = conn.cursor()
    today = datetime.now().strftime('%Y-%m-%d')
    # Querying the database for all entries in the 'community_additions' table
    cursor.execute(f"SELECT * FROM events_table WHERE DATE(timestamp) = DATE('{today}')")
    rows = cursor.fetchall()

    # Extracting column names to be used as keys in the JSON objects
    columns = [column[0] for column in cursor.description]

    # Converting each row to a JSON object
    json_data = [dict(zip(columns, row)) for row in rows]

    try:
        with open(os.path.join(root_path, 'data', 's3_sync', f'events_table_{today}.json'), 'w') as json_file:
            for item in json_data:
                json.dump(item, json_file)
                json_file.write('\n')
    except FileNotFoundError:
        logger.critical(f"{f'events_table_{today}.json'} file not found")

    conn.close()


async def s3_sync(context=None):
    today = datetime.now().strftime('%Y-%m-%d')
    events_table_to_json()

    TABLE_NAME = "tg_events_table"
    bucket_name = 'bigdata-datalake-dw'
    s3_key = f"hive/bnb_dw/s3_sync/{TABLE_NAME}/dt={today}/events_table.json"
    s3 = boto3.client('s3')

    # Upload the temporary file to S3
    s3.upload_file(os.path.join(root_path, 'data', 's3_sync', f'events_table_{today}.json'), bucket_name, s3_key, ExtraArgs={'ACL': 'bucket-owner-full-control'})

