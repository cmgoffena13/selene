import asyncio
from pathlib import Path

import pytest
from textual.widgets import Input

from src.cli.chat.app import ChatApp, MessageRow
from src.cli.chat.search import matching_row_indexes, visible_widget_text
from tests.fixtures.chat_search import (
    SEARCH_ASSISTANT_MARKDOWN,
    SEARCH_ASSISTANT_OTHER,
    SEARCH_FENCE_MARKDOWN,
    SEARCH_FENCE_TERM,
    SEARCH_HIT_CLASS,
    SEARCH_INPUT_ID,
    SEARCH_MARKDOWN_TERM,
    SEARCH_MISS_TERM,
    SEARCH_ROW_ID,
    SEARCH_USER_TEXT,
    SEARCH_VISIBLE_TERM,
)


def test_matching_row_indexes_finds_casefold_substrings() -> None:
    assert matching_row_indexes(
        ["Alpha minimum", "no hit", "MINIMUM again"],
        "Minimum",
    ) == [0, 2]


def test_matching_row_indexes_returns_empty_for_blank_query() -> None:
    assert matching_row_indexes(["minimum"], "  ") == []


def test_visible_widget_text_uses_rendered_markdown_not_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> str:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app._append(SEARCH_ASSISTANT_MARKDOWN, "assistant")
            await pilot.pause()
            await pilot.pause()
            return visible_widget_text(app.query(MessageRow).last())

    text = asyncio.run(_run())
    assert SEARCH_VISIBLE_TERM in text
    assert SEARCH_MARKDOWN_TERM not in text


def test_ctrl_f_opens_and_closes_the_search_bar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> tuple[bool, bool, bool]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            search_row = app.query_one(f"#{SEARCH_ROW_ID}")
            closed_before = search_row.display is False
            await pilot.press("ctrl+f")
            await pilot.pause()
            opened = search_row.display is True and isinstance(app.screen.focused, Input)
            await pilot.press("ctrl+f")
            await pilot.pause()
            closed_after = search_row.display is False
            return closed_before, opened, closed_after

    closed_before, opened, closed_after = asyncio.run(_run())
    assert closed_before is True
    assert opened is True
    assert closed_after is True


def test_search_jumps_to_visible_markdown_match(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> tuple[str, bool]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app._append(SEARCH_USER_TEXT, "user")
            app._append(SEARCH_ASSISTANT_OTHER, "assistant")
            app._append(SEARCH_ASSISTANT_MARKDOWN, "assistant")
            await pilot.pause()
            await pilot.pause()
            await pilot.press("ctrl+f")
            await pilot.pause()
            search = app.query_one(f"#{SEARCH_INPUT_ID}", Input)
            search.value = SEARCH_VISIBLE_TERM
            await pilot.pause()
            hits = [row for row in app.query(MessageRow) if row.has_class(SEARCH_HIT_CLASS)]
            hit_text = visible_widget_text(hits[0]) if hits else ""
            return hit_text, SEARCH_VISIBLE_TERM in hit_text

    hit_text, matched = asyncio.run(_run())
    assert matched is True
    assert SEARCH_MARKDOWN_TERM not in hit_text


def test_search_finds_visible_fenced_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> bool:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app._append(SEARCH_FENCE_MARKDOWN, "assistant")
            await pilot.pause()
            await pilot.pause()
            await pilot.press("ctrl+f")
            await pilot.pause()
            app.query_one(f"#{SEARCH_INPUT_ID}", Input).value = SEARCH_FENCE_TERM
            await pilot.pause()
            hits = [row for row in app.query(MessageRow) if row.has_class(SEARCH_HIT_CLASS)]
            return bool(hits) and SEARCH_FENCE_TERM in visible_widget_text(hits[0])

    assert asyncio.run(_run()) is True


def test_search_markdown_markers_do_not_match_visible_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> int:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app._append(SEARCH_ASSISTANT_MARKDOWN, "assistant")
            await pilot.pause()
            await pilot.pause()
            await pilot.press("ctrl+f")
            await pilot.pause()
            app.query_one(f"#{SEARCH_INPUT_ID}", Input).value = SEARCH_MARKDOWN_TERM
            await pilot.pause()
            return len([row for row in app.query(MessageRow) if row.has_class(SEARCH_HIT_CLASS)])

    assert asyncio.run(_run()) == 0


def test_search_enter_advances_to_the_next_visible_match(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> tuple[str, str]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app._append(SEARCH_USER_TEXT, "user")
            app._append(SEARCH_ASSISTANT_MARKDOWN, "assistant")
            await pilot.pause()
            await pilot.pause()
            await pilot.press("ctrl+f")
            await pilot.pause()
            app.query_one(f"#{SEARCH_INPUT_ID}", Input).value = SEARCH_VISIBLE_TERM
            await pilot.pause()
            first = [
                visible_widget_text(row)
                for row in app.query(MessageRow)
                if row.has_class(SEARCH_HIT_CLASS)
            ]
            await pilot.press("enter")
            await pilot.pause()
            second = [
                visible_widget_text(row)
                for row in app.query(MessageRow)
                if row.has_class(SEARCH_HIT_CLASS)
            ]
            return first[0] if first else "", second[0] if second else ""

    first, second = asyncio.run(_run())
    assert SEARCH_USER_TEXT in first
    assert SEARCH_VISIBLE_TERM in second
    assert first != second


def test_search_miss_marks_no_rows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> int:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app._append(SEARCH_ASSISTANT_OTHER, "assistant")
            await pilot.pause()
            await pilot.press("ctrl+f")
            await pilot.pause()
            app.query_one(f"#{SEARCH_INPUT_ID}", Input).value = SEARCH_MISS_TERM
            await pilot.pause()
            return len([row for row in app.query(MessageRow) if row.has_class(SEARCH_HIT_CLASS)])

    assert asyncio.run(_run()) == 0
