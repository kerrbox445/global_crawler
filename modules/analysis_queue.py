"""
Background AI analysis.

Message handlers only drop a job in an asyncio.Queue and return right away.
A few worker tasks pull jobs, run keyword matching + LLM sentiment in a thread,
and save the result. A slow or failing LLM never slows down event recording.

If the queue is full (traffic spike), new jobs are dropped and logged instead
of piling up memory. The raw event is always stored, only the analysis is skipped.
"""

import asyncio
from dataclasses import dataclass

from modules import database_handler
from modules.constants import ANALYSIS_QUEUE_SIZE, ANALYSIS_WORKERS, logger
from modules.keyword_handler import KeywordMatcher
from modules.sentiment_handler import SentimentAnalyzer


@dataclass
class AnalysisJob:
    event_id: int
    text: str


class AnalysisQueue:
    def __init__(self, matcher: KeywordMatcher, analyzer: SentimentAnalyzer,
                 maxsize: int = ANALYSIS_QUEUE_SIZE):
        self.matcher = matcher
        self.analyzer = analyzer
        self.queue: asyncio.Queue[AnalysisJob] = asyncio.Queue(maxsize=maxsize)
        self.workers: list[asyncio.Task] = []
        self.dropped = 0

    def submit(self, job: AnalysisJob) -> bool:
        try:
            self.queue.put_nowait(job)
            return True
        except asyncio.QueueFull:
            self.dropped += 1
            logger.warning(f"Analysis queue full, dropped event {job.event_id} (total dropped: {self.dropped})")
            return False

    def analyze(self, job: AnalysisJob) -> None:
        keywords = self.matcher.find_mentions(job.text)
        sentiment = self.analyzer.get_sentiment(job.text)
        database_handler.save_analysis(job.event_id, sentiment, keywords)

    async def _worker(self, worker_id: int) -> None:
        while True:
            job = await self.queue.get()
            try:
                # the LLM call is blocking, keep it off the event loop
                await asyncio.to_thread(self.analyze, job)
            except Exception as e:  # one bad message must not kill the worker
                logger.error(f"Worker {worker_id} failed on event {job.event_id}: {e}")
            finally:
                self.queue.task_done()

    def start(self, workers: int = ANALYSIS_WORKERS) -> None:
        self.workers = [asyncio.create_task(self._worker(i)) for i in range(workers)]
        logger.info(f"Analysis queue started with {workers} workers")

    async def stop(self) -> None:
        for task in self.workers:
            task.cancel()
        await asyncio.gather(*self.workers, return_exceptions=True)
