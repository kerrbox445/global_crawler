import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules import constants, database_handler  # noqa: E402


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(constants, "DB_PATH", tmp_path / "test.db")
    database_handler.init_db()
    return tmp_path / "test.db"


class FakeCompletions:
    """Mimics client.chat.completions.create() and returns a fixed answer."""

    def __init__(self, answer):
        self.answer = answer
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        message = type("Message", (), {"content": self.answer})
        choice = type("Choice", (), {"message": message})
        return type("Response", (), {"choices": [choice]})


class FakeClient:
    def __init__(self, answer="Positive"):
        self.chat = type("Chat", (), {"completions": FakeCompletions(answer)})()
