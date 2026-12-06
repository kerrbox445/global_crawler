"""
Daily export as JSON Lines, partitioned by date (dt=YYYY-MM-DD).

The layout is Hive-style, so the files can be queried directly by Athena,
Spark or DuckDB. If S3_BUCKET is set, the file is also uploaded to S3.
"""

import json
from pathlib import Path

from modules import constants
from modules.constants import logger


def write_jsonl(events: list[dict], day: str, export_dir: Path | None = None) -> Path:
    export_dir = export_dir or constants.EXPORT_DIR
    partition = export_dir / f"dt={day}"
    partition.mkdir(parents=True, exist_ok=True)

    path = partition / "events.jsonl"
    with open(path, "w", encoding="utf-8") as f:
        for event in events:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")

    logger.info(f"Exported {len(events)} events to {path}")
    return path


def upload_to_s3(path: Path, day: str) -> str | None:
    if not constants.S3_BUCKET:
        return None

    # boto3 is optional, only needed when S3 export is on
    import boto3

    key = f"{constants.S3_PREFIX}/events/dt={day}/{path.name}"
    boto3.client("s3").upload_file(str(path), constants.S3_BUCKET, key)
    logger.info(f"Uploaded {path.name} to s3://{constants.S3_BUCKET}/{key}")
    return key
