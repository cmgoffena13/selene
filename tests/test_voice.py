from typing import ClassVar

import pytest
from thoughtflow import MEMORY

from src.core.agents.voice.agent import REVEAL_INTERVAL, Voice
from tests.fixtures.voice import ASSISTANT_REPLY, STREAM_CHUNKS, USER_PROMPT


class _FakeWaiting:
    events: ClassVar[list[str]] = []

    def __init__(self, **_kwargs: object) -> None:
        return

    def start(self) -> None:
        self.events.append("start")

    def stop(self) -> None:
        self.events.append("stop")


class _FakeLLM:
    def __init__(self) -> None:
        self.stream = False

    def call(self, _messages: list[dict[str, str]], stream: bool = False) -> object:
        self.stream = stream
        return iter(STREAM_CHUNKS)


def test_voice_call_prints_chunks_and_stores_the_reply(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake = _FakeLLM()
    slept: list[float] = []
    _FakeWaiting.events = []
    monkeypatch.setattr("src.core.agents.voice.agent.get_llm", lambda: fake)
    monkeypatch.setattr("src.core.agents.voice.agent.Waiting", _FakeWaiting)
    monkeypatch.setattr("src.core.agents.voice.agent.time.sleep", slept.append)
    voice = Voice()
    memory = MEMORY()
    memory.add_msg("user", USER_PROMPT)
    result = voice(memory)
    assert result is memory
    assert fake.stream is True
    assert memory.last_asst_msg(content_only=True) == ASSISTANT_REPLY
    assert capsys.readouterr().out == f"{ASSISTANT_REPLY}\n"
    assert slept == [REVEAL_INTERVAL] * len(ASSISTANT_REPLY)
    assert _FakeWaiting.events == ["start", "stop", "stop", "stop"]


def test_voice_reveal_receives_each_character(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake = _FakeLLM()
    seen: list[str] = []
    slept: list[float] = []
    _FakeWaiting.events = []
    monkeypatch.setattr("src.core.agents.voice.agent.get_llm", lambda: fake)
    monkeypatch.setattr("src.core.agents.voice.agent.Waiting", _FakeWaiting)
    monkeypatch.setattr("src.core.agents.voice.agent.time.sleep", slept.append)
    voice = Voice(reveal=seen.append)
    memory = MEMORY()
    memory.add_msg("user", USER_PROMPT)
    result = voice(memory)
    assert result is memory
    assert "".join(seen) == ASSISTANT_REPLY
    assert seen == list(ASSISTANT_REPLY)
    assert capsys.readouterr().out == ""
    assert slept == [REVEAL_INTERVAL] * len(ASSISTANT_REPLY)


def test_voice_call_raises_when_the_user_message_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.agents.voice.agent.get_llm", lambda: _FakeLLM())
    voice = Voice()
    with pytest.raises(ValueError, match=r"No prompt found to respond to\."):
        voice(MEMORY())
