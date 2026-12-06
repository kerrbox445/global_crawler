"""End to end without Telegram: record events, analyze, report, export."""

import asyncio
import json

from conftest import FakeClient

from modules import database_handler
from modules.analysis_queue import AnalysisJob, AnalysisQueue
from modules.export_handler import write_jsonl
from modules.keyword_handler import KeywordMatcher
from modules.report_handler import format_report, summarize_events
from modules.sentiment_handler import SentimentAnalyzer

T = "2026-12-01T10:00:00+00:00"
RANGE = ("2026-12-01T00:00:00+00:00", "2026-12-02T00:00:00+00:00")


def make_queue(answer="Negative", maxsize=10):
    return AnalysisQueue(
        matcher=KeywordMatcher({"bugs": ["bug", "crash"]}),
        analyzer=SentimentAnalyzer(client=FakeClient(answer)),
        maxsize=maxsize,
    )


def test_queue_analyzes_and_saves(temp_db):
    event_id = database_handler.record_event(-100, "Test Group", 1, "message", {"length": 20}, T)

    async def run():
        queue = make_queue()
        queue.start(workers=1)
        queue.submit(AnalysisJob(event_id, "app crash again, annoying"))
        await queue.queue.join()
        await queue.stop()

    asyncio.run(run())

    event = database_handler.get_events_between(*RANGE)[0]
    assert event["sentiment"] == "Negative"
    assert event["keywords"] == ["bugs"]


def test_full_queue_drops_instead_of_blocking(temp_db):
    async def run():
        queue = make_queue(maxsize=1)  # no workers started, so nothing drains
        assert queue.submit(AnalysisJob(1, "first message")) is True
        assert queue.submit(AnalysisJob(2, "second message")) is False
        return queue.dropped

    assert asyncio.run(run()) == 1


def test_report_aggregates_per_group(temp_db):
    for user_id in (1, 2, 3):
        database_handler.record_event(-100, "Test Group", user_id, "user_joined", {}, T)
    database_handler.record_event(-100, "Test Group", 4, "user_left", {}, T)
    message_id = database_handler.record_event(-100, "Test Group", 1, "message", {}, T)
    database_handler.save_analysis(message_id, "Positive", ["bugs"])

    report = format_report(summarize_events(database_handler.get_events_between(*RANGE)), "2026-12-01")

    assert "Test Group" in report
    assert "Joined 3 · Left 1 · Banned 0 (net +2)" in report
    assert "Messages: <b>1</b> from 1 users" in report
    assert "Positive 100%" in report
    assert "bugs (1)" in report


def test_report_flags_negative_days(temp_db):
    for i in range(20):
        event_id = database_handler.record_event(-100, "Angry Group", i, "message", {}, T)
        database_handler.save_analysis(event_id, "Negative" if i < 10 else "Neutral", [])

    report = format_report(summarize_events(database_handler.get_events_between(*RANGE)), "2026-12-01")
    assert "High negative sentiment" in report


def test_group_names_are_escaped():
    events = [{"group_id": 1, "group_name": "<script>", "user_id": 1, "event_type": "message"}]
    assert "&lt;script&gt;" in format_report(summarize_events(events), "2026-12-01")


def test_export_writes_hive_partition(temp_db, tmp_path):
    database_handler.record_event(-100, "Test Group", 1, "user_joined", {}, T)
    events = database_handler.get_events_between(*RANGE)

    path = write_jsonl(events, "2026-12-01", export_dir=tmp_path)

    assert path.parent.name == "dt=2026-12-01"
    lines = path.read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[0])["event_type"] == "user_joined"
