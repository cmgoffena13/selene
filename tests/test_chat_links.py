import asyncio
from pathlib import Path

import pytest
from textual.widgets import Markdown

from src.cli.chat.app import ChatApp, assistant_markdown_with_clickable_urls
from tests.fixtures.chat import (
    ASSISTANT_BACKTICK_URL,
    ASSISTANT_BARE_URL,
    ASSISTANT_DOUBLE_BACKTICK_URL,
    ASSISTANT_FENCED_BACKTICK_URL,
    ASSISTANT_FENCED_URL,
    ASSISTANT_INLINE_CODE,
    CLICKABLE_URL,
)


def test_assistant_markdown_unwraps_url_only_inline_code() -> None:
    assert assistant_markdown_with_clickable_urls(ASSISTANT_BACKTICK_URL) == ASSISTANT_BARE_URL
    assert (
        assistant_markdown_with_clickable_urls(ASSISTANT_DOUBLE_BACKTICK_URL) == ASSISTANT_BARE_URL
    )


def test_assistant_markdown_keeps_urls_inside_fenced_code() -> None:
    assert assistant_markdown_with_clickable_urls(ASSISTANT_FENCED_URL) == ASSISTANT_FENCED_URL
    assert (
        assistant_markdown_with_clickable_urls(ASSISTANT_FENCED_BACKTICK_URL)
        == ASSISTANT_FENCED_BACKTICK_URL
    )


def test_assistant_markdown_keeps_non_url_inline_code() -> None:
    assert assistant_markdown_with_clickable_urls(ASSISTANT_INLINE_CODE) == ASSISTANT_INLINE_CODE


def test_assistant_backtick_url_opens_on_click(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    opened: list[str] = []

    def capture_url(url: str, *, new_tab: bool = True) -> None:  # noqa: ARG001
        opened.append(url)

    async def _run() -> tuple[bool, list[str]]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.open_url = capture_url
            bubble = app._append(ASSISTANT_BACKTICK_URL, "assistant")
            await pilot.pause()
            block = bubble.query_one(Markdown).query_one("MarkdownParagraph")
            underlined = any(
                CLICKABLE_URL in segment.text
                and segment.style is not None
                and bool(segment.style.underline)
                for segment in block.render_line(0)
            )
            await pilot.click(block, offset=(8, 0))
            await pilot.pause()
            return underlined, opened

    underlined, clicked = asyncio.run(_run())
    assert underlined is True
    assert clicked == [CLICKABLE_URL]


def test_assistant_fenced_url_stays_unlinked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    opened: list[str] = []

    def capture_url(url: str, *, new_tab: bool = True) -> None:  # noqa: ARG001
        opened.append(url)

    async def _run() -> tuple[bool, list[str]]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.open_url = capture_url
            bubble = app._append(ASSISTANT_FENCED_URL, "assistant")
            await pilot.pause()
            block = bubble.query_one(Markdown).query_one("MarkdownFence")
            underlined = any(
                CLICKABLE_URL in segment.text
                and segment.style is not None
                and bool(segment.style.underline)
                for line_index in range(block.size.height)
                for segment in block.render_line(line_index)
            )
            await pilot.click(block, offset=(1, 0))
            await pilot.pause()
            return underlined, opened

    underlined, clicked = asyncio.run(_run())
    assert underlined is False
    assert clicked == []
