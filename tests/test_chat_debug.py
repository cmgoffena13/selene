import asyncio
import json
from pathlib import Path

import pytest
from thoughtflow import MEMORY

from src.cli.chat.app import ChatApp, DebugMemoryScreen, format_memory_debug
from tests.fixtures.chat import (
    DEBUG_ASSISTANT_CONTENT,
    DEBUG_TOOL_ARGUMENTS,
    DEBUG_TOOL_CALL_ID,
    DEBUG_TOOL_CONTENT,
    DEBUG_TOOL_NAME,
    DEBUG_USER_CONTENT,
)


def test_format_memory_debug_includes_all_roles() -> None:
    memory = MEMORY()
    memory.add_msg("user", DEBUG_USER_CONTENT)
    memory.add_msg(
        "assistant",
        "",
        tool_calls=[
            {
                "id": DEBUG_TOOL_CALL_ID,
                "name": DEBUG_TOOL_NAME,
                "arguments": {"query": "x"},
            }
        ],
    )
    memory.add_msg(
        "tool",
        DEBUG_TOOL_CONTENT,
        tool_call_id=DEBUG_TOOL_CALL_ID,
        name=DEBUG_TOOL_NAME,
    )
    memory.add_msg("assistant", DEBUG_ASSISTANT_CONTENT)
    payload = json.loads(format_memory_debug(memory))
    assert [msg["role"] for msg in payload] == ["user", "assistant", "tool", "assistant"]
    assert payload[0]["content"] == DEBUG_USER_CONTENT
    assert payload[2]["name"] == DEBUG_TOOL_NAME
    assert payload[3]["content"] == DEBUG_ASSISTANT_CONTENT


def test_rebuild_transcript_omits_tool_work_from_the_chat() -> None:
    from src.cli.chat.app import MessageRow

    async def _run() -> tuple[list[str], list[str]]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.chat.memory = MEMORY()
            app.chat.memory.add_msg("user", DEBUG_USER_CONTENT)
            app.chat.memory.add_msg(
                "assistant",
                "",
                tool_calls=[
                    {
                        "id": DEBUG_TOOL_CALL_ID,
                        "name": DEBUG_TOOL_NAME,
                        "arguments": DEBUG_TOOL_ARGUMENTS,
                    }
                ],
            )
            app.chat.memory.add_msg(
                "tool",
                DEBUG_TOOL_CONTENT,
                tool_call_id=DEBUG_TOOL_CALL_ID,
                name=DEBUG_TOOL_NAME,
            )
            app.chat.memory.add_msg("assistant", DEBUG_ASSISTANT_CONTENT)
            app._rebuild_transcript_from_memory()
            await pilot.pause()
            rows = list(app.query(MessageRow))
            return [row.role for row in rows], [row.bubble.text for row in rows]

    roles, texts = asyncio.run(_run())
    assert roles == ["user", "assistant"]
    assert DEBUG_TOOL_CONTENT not in texts
    assert DEBUG_ASSISTANT_CONTENT in texts


def test_live_tool_turn_omits_tool_work_from_the_chat(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.cli.chat.app import MessageRow
    from tests.fixtures.selene import ASSISTANT_REPLY, USER_PROMPT

    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> tuple[list[str], list[str]]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()

            def fake_turn(user_input: str) -> str:
                app.chat.memory.add_msg("user", user_input)
                app.chat.memory.add_msg(
                    "assistant",
                    "",
                    tool_calls=[
                        {
                            "id": DEBUG_TOOL_CALL_ID,
                            "name": DEBUG_TOOL_NAME,
                            "arguments": DEBUG_TOOL_ARGUMENTS,
                        }
                    ],
                )
                app.chat.memory.add_msg(
                    "tool",
                    DEBUG_TOOL_CONTENT,
                    tool_call_id=DEBUG_TOOL_CALL_ID,
                    name=DEBUG_TOOL_NAME,
                )
                app.chat.memory.add_msg("assistant", ASSISTANT_REPLY)
                return ASSISTANT_REPLY

            app.chat.turn = fake_turn
            app.submit_user_text(USER_PROMPT)
            for _ in range(40):
                await pilot.pause()
                rows = list(app.query(MessageRow))
                roles = [row.role for row in rows]
                if "assistant" in roles and ASSISTANT_REPLY in [row.bubble.text for row in rows]:
                    return roles, [row.bubble.text for row in rows]
            rows = list(app.query(MessageRow))
            return [row.role for row in rows], [row.bubble.text for row in rows]

    roles, texts = asyncio.run(_run())
    assert roles == ["user", "assistant"]
    assert DEBUG_TOOL_CONTENT not in texts
    assert ASSISTANT_REPLY in texts


def test_debug_memory_screen_renders_json_with_markup_characters() -> None:
    from textual.widgets import Static

    payload = '{"snippet":"In the space of a week, [AI] cracked \\"RSA\\""}'

    async def _run() -> bool:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.push_screen(DebugMemoryScreen(payload))
            await pilot.pause()
            body = app.screen.query_one("#debug_memory_body", Static)
            return body._render_markup is False and payload in str(body.render())

    assert asyncio.run(_run()) is True


def test_debug_memory_screen_starts_scrolled_to_the_bottom() -> None:
    from src.cli.chat.app import DebugMemoryScroll

    payload = "\n".join(f"line-{index}" for index in range(200))

    async def _run() -> bool:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.push_screen(DebugMemoryScreen(payload))
            await pilot.pause()
            scroll = app.screen.query_one("#debug_memory_scroll", DebugMemoryScroll)
            return scroll.max_scroll_y > 0 and scroll.scroll_y >= scroll.max_scroll_y

    assert asyncio.run(_run()) is True
