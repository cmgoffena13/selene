import asyncio
from pathlib import Path

import pytest
from textual import events

from src.cli.chat.app import ChatApp, CommandPrompt, UserContextEditor
from tests.fixtures.chat import (
    FILE_DROP_PLAIN_PASTE,
    FILE_DROP_PROSE,
    FILE_DROP_SECOND_NAME,
    FILE_DROP_SPACED_NAME,
    FILE_DROP_TYPED_PREFIX,
)


def test_prompt_paste_of_dropped_file_inserts_quoted_absolute_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path / "config"))
    dropped = tmp_path / FILE_DROP_SPACED_NAME
    dropped.write_text("note", encoding="utf-8")
    escaped = str(dropped).replace(" ", "\\ ")

    async def _run() -> str:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            prompt = app.query_one("#prompt", CommandPrompt)
            prompt.post_message(events.Paste(escaped))
            await pilot.pause()
            return prompt.text

    assert asyncio.run(_run()) == f'@"{dropped}"'


def test_prompt_paste_of_plain_text_is_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path / "config"))

    async def _run() -> str:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            prompt = app.query_one("#prompt", CommandPrompt)
            prompt.post_message(events.Paste(FILE_DROP_PLAIN_PASTE))
            await pilot.pause()
            return prompt.text

    assert asyncio.run(_run()) == FILE_DROP_PLAIN_PASTE


def test_prompt_paste_of_prose_is_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path / "config"))

    async def _run() -> str:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            prompt = app.query_one("#prompt", CommandPrompt)
            prompt.post_message(events.Paste(FILE_DROP_PROSE))
            await pilot.pause()
            return prompt.text

    assert asyncio.run(_run()) == FILE_DROP_PROSE


def test_prompt_drop_inserts_at_cursor_without_gluing_to_typed_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path / "config"))
    dropped = tmp_path / FILE_DROP_SECOND_NAME
    dropped.write_text("note", encoding="utf-8")

    async def _run() -> str:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            prompt = app.query_one("#prompt", CommandPrompt)
            prompt.text = FILE_DROP_TYPED_PREFIX.rstrip()
            prompt.move_cursor(prompt.document.end)
            prompt.post_message(events.Paste(str(dropped)))
            await pilot.pause()
            return prompt.text

    assert asyncio.run(_run()) == f'{FILE_DROP_TYPED_PREFIX.rstrip()} @"{dropped}"'


def test_typed_dropped_path_is_wrapped_after_input_settles(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path / "config"))
    dropped = tmp_path / FILE_DROP_SECOND_NAME
    dropped.write_text("note", encoding="utf-8")

    async def _run() -> str:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            prompt = app.query_one("#prompt", CommandPrompt)
            for character in str(dropped):
                await prompt._on_key(events.Key(character, character))
            await pilot.pause(0.25)
            return prompt.text

    assert asyncio.run(_run()) == f'@"{dropped}"'


def test_paste_is_not_rewritten_when_prompt_is_not_focused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path / "config"))
    dropped = tmp_path / FILE_DROP_SECOND_NAME
    dropped.write_text("note", encoding="utf-8")

    async def _run() -> tuple[str, str]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await pilot.press("ctrl+v")
            await pilot.pause()
            editor = app.screen.query_one("#user_context_editor", UserContextEditor)
            await editor._on_paste(events.Paste(str(dropped)))
            await pilot.pause()
            prompt = app.query_one("#prompt", CommandPrompt)
            return prompt.text, editor.text

    prompt_text, editor_text = asyncio.run(_run())
    assert prompt_text == ""
    assert editor_text == str(dropped)
