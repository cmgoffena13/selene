import asyncio
import json

from thoughtflow import MEMORY

from src.cli.chat.app import ChatApp, DebugMemoryScreen, format_memory_debug
from tests.fixtures.chat import (
    DEBUG_ASSISTANT_CONTENT,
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


def test_rebuild_transcript_skips_blank_assistant_tool_calls() -> None:
    from src.cli.chat.app import MessageRow

    async def _run() -> list[str]:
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
                        "arguments": {"query": "x"},
                    }
                ],
            )
            app.chat.memory.add_msg("assistant", DEBUG_ASSISTANT_CONTENT)
            app._rebuild_transcript_from_memory()
            await pilot.pause()
            return [row.role for row in app.query(MessageRow)]

    assert asyncio.run(_run()) == ["user", "assistant"]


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
