import asyncio
from pathlib import Path

import pytest
from textual.widgets import Static
from thoughtflow import MEMORY

from src.cli.chat.app import ChatApp, MessageRow, format_token_usage
from tests.fixtures.chat import (
    DEBUG_ASSISTANT_CONTENT,
    DEBUG_USER_CONTENT,
    USAGE_CAPTION,
    USAGE_COMPLETION_COUNT,
    USAGE_PROMPT_COUNT,
    USAGE_STYLE,
    USAGE_TOOL_COMPLETION_COUNT,
    USAGE_TOOL_PROMPT_COUNT,
    USAGE_TURN_CAPTION,
)
from tests.fixtures.selene import ASSISTANT_REPLY, USER_PROMPT


class FakeUsageLLM:
    def __init__(self) -> None:
        self._usage = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        }

    @property
    def usage(self) -> dict[str, int]:
        return dict(self._usage)

    def add_usage(self, prompt_tokens: int, completion_tokens: int) -> None:
        self._usage["prompt_tokens"] += prompt_tokens
        self._usage["completion_tokens"] += completion_tokens
        self._usage["total_tokens"] += prompt_tokens + completion_tokens


def test_format_token_usage_shows_prompt_and_completion_counts() -> None:
    assert format_token_usage(USAGE_PROMPT_COUNT, USAGE_COMPLETION_COUNT) == USAGE_CAPTION


def test_assistant_reply_shows_token_usage_under_the_bubble(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    llm = FakeUsageLLM()

    async def _run() -> str:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.chat.agent.llm = llm

            def fake_turn(user_input: str) -> str:
                llm.add_usage(USAGE_PROMPT_COUNT, USAGE_COMPLETION_COUNT)
                app.chat.memory.add_msg("user", user_input)
                app.chat.memory.add_msg("assistant", ASSISTANT_REPLY)
                app.chat.memory.emit(
                    "usage",
                    {
                        "prompt_tokens": USAGE_PROMPT_COUNT,
                        "completion_tokens": USAGE_COMPLETION_COUNT,
                    },
                )
                return ASSISTANT_REPLY

            app.chat.turn = fake_turn
            app.submit_user_text(USER_PROMPT)
            for _ in range(40):
                await pilot.pause()
                labels = [
                    str(widget.content)
                    for widget in app.query(f".{USAGE_STYLE}").results(Static)
                    if str(widget.content)
                ]
                if labels:
                    return labels[0]
            return ""

    assert asyncio.run(_run()) == USAGE_CAPTION


def test_rebuild_transcript_shows_summed_tool_turn_usage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> list[str]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            memory = MEMORY()
            memory.add_msg("user", DEBUG_USER_CONTENT)
            memory.emit(
                "usage",
                {
                    "prompt_tokens": USAGE_TOOL_PROMPT_COUNT,
                    "completion_tokens": USAGE_TOOL_COMPLETION_COUNT,
                },
            )
            memory.add_msg("assistant", "", tool_calls=[{"id": "call_1", "name": "web_search"}])
            memory.emit(
                "usage",
                {
                    "prompt_tokens": USAGE_PROMPT_COUNT,
                    "completion_tokens": USAGE_COMPLETION_COUNT,
                },
            )
            memory.add_msg("assistant", DEBUG_ASSISTANT_CONTENT)
            app.chat.memory = memory
            app._rebuild_transcript_from_memory()
            await pilot.pause()
            return [
                str(widget.content)
                for widget in app.query(f".{USAGE_STYLE}").results(Static)
                if str(widget.content)
            ]

    assert asyncio.run(_run()) == [USAGE_TURN_CAPTION]


def test_token_usage_caption_sits_on_the_far_right(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> tuple[int, int, int]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app._append(
                DEBUG_ASSISTANT_CONTENT,
                "assistant",
                prompt_tokens=USAGE_PROMPT_COUNT,
                completion_tokens=USAGE_COMPLETION_COUNT,
            )
            await pilot.pause()
            row = app.query(MessageRow).last()
            caption = next(iter(row.query(f".{USAGE_STYLE}").results(Static)))
            return caption.region.width, caption.region.right, row.region.right

    caption_width, caption_right, row_right = asyncio.run(_run())
    assert caption_width >= 90
    assert caption_right >= row_right - 4


def test_user_bubbles_have_no_token_usage_caption(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> tuple[int, int]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app._append(DEBUG_USER_CONTENT, "user")
            await pilot.pause()
            user_row = app.query(MessageRow).last()
            captions = list(user_row.query(f".{USAGE_STYLE}").results(Static))
            visible = [caption for caption in captions if str(caption.content)]
            return len(captions), len(visible)

    caption_count, visible_count = asyncio.run(_run())
    assert caption_count == 1
    assert visible_count == 0
