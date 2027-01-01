import asyncio
import datetime
from pathlib import Path

import pytest
from textual.widgets import Static
from thoughtflow import MEMORY

from src.cli.chat.app import ChatApp, MessageRow, format_message_timestamp
from tests.fixtures.chat import (
    DEBUG_ASSISTANT_CONTENT,
    DEBUG_USER_CONTENT,
    TIMESTAMP_LATER_UTC,
    TIMESTAMP_STYLE,
    TIMESTAMP_UTC,
)
from tests.fixtures.selene import ASSISTANT_REPLY, USER_PROMPT


def _utc_stamp(raw: str) -> datetime.datetime:
    return datetime.datetime.fromisoformat(raw).replace(tzinfo=datetime.UTC)


def test_format_message_timestamp_uses_local_clock() -> None:
    stamped = _utc_stamp(TIMESTAMP_UTC)
    local = stamped.astimezone()
    expected = local.strftime("%b %d, %I:%M %p").replace(" 0", " ")
    assert format_message_timestamp(stamped) == expected


def test_user_rows_show_timestamps(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> str:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app._append(DEBUG_USER_CONTENT, "user", timestamp=TIMESTAMP_UTC)
            await pilot.pause()
            row = app.query(MessageRow).last()
            stamp = next(iter(row.query(f".{TIMESTAMP_STYLE}").results(Static)))
            return str(stamp.content)

    assert asyncio.run(_run()) == format_message_timestamp(_utc_stamp(TIMESTAMP_UTC))


def test_assistant_rows_have_no_timestamp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> int:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app._append(DEBUG_ASSISTANT_CONTENT, "assistant", timestamp=TIMESTAMP_LATER_UTC)
            await pilot.pause()
            row = app.query(MessageRow).last()
            return len(
                [
                    widget
                    for widget in row.query(f".{TIMESTAMP_STYLE}").results(Static)
                    if str(widget.content)
                ]
            )

    assert asyncio.run(_run()) == 0


def test_user_timestamp_sits_under_the_bubble_on_the_left(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> tuple[int, int]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app._append(DEBUG_USER_CONTENT, "user", timestamp=TIMESTAMP_UTC)
            await pilot.pause()
            row = app.query(MessageRow).last()
            stamp = next(iter(row.query(f".{TIMESTAMP_STYLE}").results(Static)))
            return stamp.region.x, row.bubble.region.x

    stamp_left, bubble_left = asyncio.run(_run())
    assert stamp_left >= bubble_left
    assert stamp_left <= bubble_left + 4


def test_rebuild_transcript_keeps_original_user_times(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> list[tuple[str, str]]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            memory = MEMORY()
            memory.add_msg("user", DEBUG_USER_CONTENT)
            memory.add_msg("assistant", DEBUG_ASSISTANT_CONTENT)
            events = [event for event in memory.get_events() if event.get("type") == "msg"]
            events[0]["dt_utc"] = TIMESTAMP_UTC
            events[1]["dt_utc"] = TIMESTAMP_LATER_UTC
            app.chat.memory = memory
            app._rebuild_transcript_from_memory()
            await pilot.pause()
            return [
                (row.role, str(widget.content))
                for row in app.query(MessageRow)
                for widget in row.query(f".{TIMESTAMP_STYLE}").results(Static)
                if str(widget.content)
            ]

    assert asyncio.run(_run()) == [
        ("user", format_message_timestamp(_utc_stamp(TIMESTAMP_UTC))),
    ]


def test_live_turn_stamps_only_the_user_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> tuple[list[tuple[str, str]], str]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()

            def fake_turn(user_input: str) -> str:
                app.chat.memory.add_msg("user", user_input)
                app.chat.memory.add_msg("assistant", ASSISTANT_REPLY)
                return ASSISTANT_REPLY

            app.chat.turn = fake_turn
            app.submit_user_text(USER_PROMPT)
            labels: list[tuple[str, str]] = []
            for _ in range(40):
                await pilot.pause()
                labels = [
                    (row.role, str(widget.content))
                    for row in app.query(MessageRow)
                    for widget in row.query(f".{TIMESTAMP_STYLE}").results(Static)
                    if str(widget.content)
                ]
                replies = [
                    row.bubble.text for row in app.query(MessageRow) if row.role == "assistant"
                ]
                if labels and ASSISTANT_REPLY in replies:
                    break
            now_label = format_message_timestamp(datetime.datetime.now(datetime.UTC))
            return labels, now_label

    labels, now_label = asyncio.run(_run())
    assert labels == [("user", now_label)]
