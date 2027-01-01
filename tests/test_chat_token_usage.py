import asyncio
import time
from pathlib import Path

import pytest
from textual.widgets import Static
from thoughtflow import MEMORY

from src.cli.chat.app import (
    ChatApp,
    MessageRow,
    format_token_usage,
    turn_usage_counts,
)
from src.core.llm import ollama_tokens_per_second
from tests.fixtures.chat import (
    DEBUG_ASSISTANT_CONTENT,
    DEBUG_TOOL_CONTENT,
    DEBUG_USER_CONTENT,
    USAGE_CAPTION,
    USAGE_CAPTION_WITH_RATE,
    USAGE_CAPTION_WITH_RATE_AND_TIME,
    USAGE_CAPTION_WITH_SLOW_RATE,
    USAGE_COMPLETION_COUNT,
    USAGE_EVAL_DURATION_NS,
    USAGE_MID_COMPLETION_COUNT,
    USAGE_MID_PROMPT_COUNT,
    USAGE_PROMPT_COUNT,
    USAGE_REPLY_TOOL_CAPTION,
    USAGE_SLOW_TURN_SECONDS,
    USAGE_STYLE,
    USAGE_THREE_CALL_WORK_COUNT,
    USAGE_TOKENS_PER_SECOND,
    USAGE_TOOL_COMPLETION_COUNT,
    USAGE_TOOL_EVAL_DURATION_NS,
    USAGE_TOOL_PROMPT_COUNT,
    USAGE_TOTAL_SECONDS,
    USAGE_TURN_EVAL_COUNT,
    USAGE_TURN_EVAL_DURATION_NS,
    USAGE_TURN_TOKENS_PER_SECOND,
    USAGE_WORK_COUNT,
)
from tests.fixtures.selene import ASSISTANT_REPLY, USER_PROMPT


class FakeUsageLLM:
    def __init__(self) -> None:
        self._usage = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        }
        self.eval_count = 0
        self.eval_duration_ns = 0
        self.last_eval_count = 0
        self.last_eval_duration_ns = 0

    @property
    def usage(self) -> dict[str, int]:
        return dict(self._usage)

    def add_usage(
        self,
        prompt_tokens: int,
        completion_tokens: int,
        eval_duration_ns: int = USAGE_EVAL_DURATION_NS,
    ) -> None:
        self._usage["prompt_tokens"] += prompt_tokens
        self._usage["completion_tokens"] += completion_tokens
        self._usage["total_tokens"] += prompt_tokens + completion_tokens
        self.eval_count += completion_tokens
        self.eval_duration_ns += eval_duration_ns
        self.last_eval_count = completion_tokens
        self.last_eval_duration_ns = eval_duration_ns


def test_format_token_usage_shows_prompt_and_completion_counts() -> None:
    assert format_token_usage(USAGE_PROMPT_COUNT, USAGE_COMPLETION_COUNT) == USAGE_CAPTION


def test_format_token_usage_includes_tokens_per_second() -> None:
    assert (
        format_token_usage(
            USAGE_PROMPT_COUNT,
            USAGE_COMPLETION_COUNT,
            USAGE_TOKENS_PER_SECOND,
        )
        == USAGE_CAPTION_WITH_RATE
    )


def test_format_token_usage_includes_total_time_after_tokens_per_second() -> None:
    assert (
        format_token_usage(
            USAGE_PROMPT_COUNT,
            USAGE_COMPLETION_COUNT,
            USAGE_TOKENS_PER_SECOND,
            USAGE_TOTAL_SECONDS,
        )
        == USAGE_CAPTION_WITH_RATE_AND_TIME
    )


def test_format_token_usage_includes_mid_tokens_between_in_and_out() -> None:
    assert (
        format_token_usage(
            USAGE_TOOL_PROMPT_COUNT,
            USAGE_COMPLETION_COUNT,
            work_tokens=USAGE_WORK_COUNT,
        )
        == USAGE_REPLY_TOOL_CAPTION
    )


def test_turn_usage_counts_puts_later_call_tokens_in_mid_except_final_out() -> None:
    assert turn_usage_counts([(USAGE_PROMPT_COUNT, USAGE_COMPLETION_COUNT)]) == (
        USAGE_PROMPT_COUNT,
        USAGE_COMPLETION_COUNT,
        0,
    )
    assert turn_usage_counts(
        [
            (USAGE_TOOL_PROMPT_COUNT, USAGE_TOOL_COMPLETION_COUNT),
            (USAGE_PROMPT_COUNT, USAGE_COMPLETION_COUNT),
        ]
    ) == (USAGE_TOOL_PROMPT_COUNT, USAGE_COMPLETION_COUNT, USAGE_WORK_COUNT)
    assert turn_usage_counts(
        [
            (USAGE_TOOL_PROMPT_COUNT, USAGE_TOOL_COMPLETION_COUNT),
            (USAGE_MID_PROMPT_COUNT, USAGE_MID_COMPLETION_COUNT),
            (USAGE_PROMPT_COUNT, USAGE_COMPLETION_COUNT),
        ]
    ) == (USAGE_TOOL_PROMPT_COUNT, USAGE_COMPLETION_COUNT, USAGE_THREE_CALL_WORK_COUNT)


def test_tokens_per_second_uses_ollama_eval_duration() -> None:
    rate = ollama_tokens_per_second(USAGE_COMPLETION_COUNT, USAGE_EVAL_DURATION_NS)
    assert rate == USAGE_TOKENS_PER_SECOND


def test_tokens_per_second_combines_tool_and_answer_eval_metrics() -> None:
    rate = ollama_tokens_per_second(USAGE_TURN_EVAL_COUNT, USAGE_TURN_EVAL_DURATION_NS)
    assert rate == USAGE_TURN_TOKENS_PER_SECOND


def test_tokens_per_second_is_zero_without_eval_duration() -> None:
    assert ollama_tokens_per_second(USAGE_COMPLETION_COUNT, 0) == 0.0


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
                llm.add_usage(
                    USAGE_PROMPT_COUNT,
                    USAGE_COMPLETION_COUNT,
                    USAGE_EVAL_DURATION_NS,
                )
                time.sleep(USAGE_SLOW_TURN_SECONDS)
                app.chat.memory.add_msg("user", user_input)
                app.chat.memory.emit(
                    "usage",
                    {
                        "prompt_tokens": USAGE_PROMPT_COUNT,
                        "completion_tokens": USAGE_COMPLETION_COUNT,
                    },
                )
                app.chat.memory.add_msg("assistant", ASSISTANT_REPLY)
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

    caption = asyncio.run(_run())
    assert caption.startswith(USAGE_CAPTION_WITH_RATE)
    assert caption.endswith("s")


def test_tool_turn_tokens_per_second_combines_ollama_eval_metrics(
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
                llm.add_usage(
                    USAGE_TOOL_PROMPT_COUNT,
                    USAGE_TOOL_COMPLETION_COUNT,
                    USAGE_TOOL_EVAL_DURATION_NS,
                )
                llm.add_usage(
                    USAGE_PROMPT_COUNT,
                    USAGE_COMPLETION_COUNT,
                    USAGE_EVAL_DURATION_NS,
                )
                app.chat.memory.add_msg("user", user_input)
                app.chat.memory.emit(
                    "usage",
                    {
                        "prompt_tokens": USAGE_TOOL_PROMPT_COUNT,
                        "completion_tokens": USAGE_TOOL_COMPLETION_COUNT,
                    },
                )
                app.chat.memory.add_msg(
                    "assistant",
                    "",
                    tool_calls=[{"id": "call_1", "name": "web_search"}],
                )
                app.chat.memory.emit(
                    "usage",
                    {
                        "prompt_tokens": USAGE_PROMPT_COUNT,
                        "completion_tokens": USAGE_COMPLETION_COUNT,
                    },
                )
                app.chat.memory.add_msg("assistant", ASSISTANT_REPLY)
                return ASSISTANT_REPLY

            app.chat.turn = fake_turn
            app.submit_user_text(USER_PROMPT)
            for _ in range(40):
                await pilot.pause()
                labels = [
                    str(caption.content)
                    for row in app.query(".assistant").results(MessageRow)
                    for caption in row.query(f".{USAGE_STYLE}").results(Static)
                    if str(caption.content)
                ]
                if labels:
                    return labels[-1]
            return ""

    caption = asyncio.run(_run())
    assert caption.startswith(
        f"{USAGE_REPLY_TOOL_CAPTION} · {USAGE_TURN_TOKENS_PER_SECOND:.1f} tok/s"
    )
    assert caption.endswith("s")


def test_second_turn_tokens_per_second_excludes_prior_turn_eval(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    llm = FakeUsageLLM()

    async def _run() -> str:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.chat.agent.llm = llm

            turn_count = {"n": 0}

            def fake_turn(user_input: str) -> str:
                turn_count["n"] += 1
                duration = (
                    USAGE_EVAL_DURATION_NS if turn_count["n"] == 1 else USAGE_TOOL_EVAL_DURATION_NS
                )
                llm.add_usage(
                    USAGE_PROMPT_COUNT,
                    USAGE_COMPLETION_COUNT,
                    duration,
                )
                app.chat.memory.add_msg("user", user_input)
                app.chat.memory.emit(
                    "usage",
                    {
                        "prompt_tokens": USAGE_PROMPT_COUNT,
                        "completion_tokens": USAGE_COMPLETION_COUNT,
                    },
                )
                app.chat.memory.add_msg("assistant", ASSISTANT_REPLY)
                return ASSISTANT_REPLY

            app.chat.turn = fake_turn
            app.submit_user_text(USER_PROMPT)
            for _ in range(40):
                await pilot.pause()
            app.submit_user_text(USER_PROMPT)
            for _ in range(40):
                await pilot.pause()
                labels = [
                    str(caption.content)
                    for row in app.query(".assistant").results(MessageRow)
                    for caption in row.query(f".{USAGE_STYLE}").results(Static)
                    if str(caption.content)
                ]
                if len(labels) >= 2:
                    return labels[-1]
            return ""

    caption = asyncio.run(_run())
    assert caption.startswith(USAGE_CAPTION_WITH_SLOW_RATE)
    assert caption.endswith("s")


def test_successful_turn_keeps_the_live_transcript_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    llm = FakeUsageLLM()

    async def _run() -> tuple[list[int], list[int], int]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.chat.agent.llm = llm

            def fake_turn(user_input: str) -> str:
                llm.add_usage(
                    USAGE_PROMPT_COUNT,
                    USAGE_COMPLETION_COUNT,
                    USAGE_EVAL_DURATION_NS,
                )
                time.sleep(USAGE_SLOW_TURN_SECONDS)
                app.chat.memory.add_msg("user", user_input)
                app.chat.memory.emit(
                    "usage",
                    {
                        "prompt_tokens": USAGE_PROMPT_COUNT,
                        "completion_tokens": USAGE_COMPLETION_COUNT,
                    },
                )
                app.chat.memory.add_msg("assistant", ASSISTANT_REPLY)
                return ASSISTANT_REPLY

            app.chat.turn = fake_turn
            app.submit_user_text(USER_PROMPT)
            await pilot.pause()
            live_ids = [id(row) for row in app.query(MessageRow)]
            finished_ids: list[int] = []
            row_count = 0
            for _ in range(40):
                await pilot.pause()
                rows = list(app.query(MessageRow))
                labels = [
                    str(caption.content)
                    for row in rows
                    if row.role == "assistant"
                    for caption in row.query(f".{USAGE_STYLE}").results(Static)
                    if str(caption.content)
                ]
                if labels:
                    finished_ids = [id(row) for row in rows]
                    row_count = len(rows)
                    break
            return live_ids, finished_ids, row_count

    live_ids, finished_ids, row_count = asyncio.run(_run())
    assert live_ids
    assert finished_ids == live_ids
    assert row_count == 2


def test_successful_turn_writes_usage_on_the_live_assistant_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    llm = FakeUsageLLM()

    async def _run() -> tuple[str, str, bool]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.chat.agent.llm = llm

            def fake_turn(user_input: str) -> str:
                llm.add_usage(
                    USAGE_PROMPT_COUNT,
                    USAGE_COMPLETION_COUNT,
                    USAGE_EVAL_DURATION_NS,
                )
                time.sleep(USAGE_SLOW_TURN_SECONDS)
                app.chat.memory.add_msg("user", user_input)
                app.chat.memory.emit(
                    "usage",
                    {
                        "prompt_tokens": USAGE_PROMPT_COUNT,
                        "completion_tokens": USAGE_COMPLETION_COUNT,
                    },
                )
                app.chat.memory.add_msg("assistant", ASSISTANT_REPLY)
                return ASSISTANT_REPLY

            app.chat.turn = fake_turn
            app.submit_user_text(USER_PROMPT)
            await pilot.pause()
            live_row = [row for row in app.query(MessageRow) if row.role == "assistant"][-1]
            caption = ""
            reply = ""
            for _ in range(40):
                await pilot.pause()
                rows = [row for row in app.query(MessageRow) if row.role == "assistant"]
                if rows:
                    reply = rows[-1].bubble.text
                    labels = [
                        str(widget.content)
                        for widget in rows[-1].query(f".{USAGE_STYLE}").results(Static)
                        if str(widget.content)
                    ]
                    if labels:
                        caption = labels[0]
                        break
            finished_row = [row for row in app.query(MessageRow) if row.role == "assistant"][-1]
            return reply, caption, finished_row is live_row

    reply, caption, same_row = asyncio.run(_run())
    assert reply == ASSISTANT_REPLY
    assert caption.startswith(USAGE_CAPTION_WITH_RATE)
    assert caption.endswith("s")
    assert same_row is True


def test_rebuild_transcript_puts_in_mid_and_out_on_the_reply(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> list[tuple[str, str]]:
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
            memory.add_msg(
                "tool",
                DEBUG_TOOL_CONTENT,
                tool_call_id="call_1",
                name="web_search",
            )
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
            captions: list[tuple[str, str]] = []
            for row in app.query(MessageRow):
                labels = [
                    str(widget.content)
                    for widget in row.query(f".{USAGE_STYLE}").results(Static)
                    if str(widget.content)
                ]
                if labels:
                    captions.append((row.role, labels[0]))
            return captions

    assert asyncio.run(_run()) == [
        ("assistant", USAGE_REPLY_TOOL_CAPTION),
    ]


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
    assert caption_count == 0
    assert visible_count == 0
