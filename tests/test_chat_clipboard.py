import asyncio
from pathlib import Path

import pytest
from textual.widgets import Markdown

from src.cli.chat.app import ChatApp
from src.cli.chat.clipboard import copy_text_to_system_clipboard
from tests.fixtures.clipboard import (
    CLIP_COMMAND,
    COPY_ASSISTANT_TEXT,
    COPY_SELECT_END_X,
    COPY_SELECTED_SNIPPET,
    LINUX_PLATFORM,
    MACOS_PLATFORM,
    PBCOPY_COMMAND,
    WINDOWS_PLATFORM,
    WL_COPY_COMMAND,
    XCLIP_COMMAND,
    XSEL_COMMAND,
)


def _which_only(*available: str, prefix: str, suffix: str = "") -> object:
    def fake_which(command: str) -> str | None:
        return f"{prefix}{command}{suffix}" if command in available else None

    return fake_which


def test_copy_text_to_system_clipboard_uses_pbcopy_on_macos(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[list[str], bytes]] = []

    def fake_run(command: list[str], **kwargs: object) -> None:
        payload = kwargs["input"]
        assert isinstance(payload, bytes)
        calls.append((command, payload))

    monkeypatch.setattr("src.cli.chat.clipboard.sys.platform", MACOS_PLATFORM)
    monkeypatch.setattr(
        "src.cli.chat.clipboard.shutil.which",
        _which_only(PBCOPY_COMMAND, prefix="/usr/bin/"),
    )
    monkeypatch.setattr("src.cli.chat.clipboard.subprocess.run", fake_run)

    assert copy_text_to_system_clipboard(COPY_ASSISTANT_TEXT) is True
    assert calls == [(["/usr/bin/pbcopy"], COPY_ASSISTANT_TEXT.encode("utf-8"))]


def test_copy_text_to_system_clipboard_uses_clip_on_windows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[list[str], bytes]] = []

    def fake_run(command: list[str], **kwargs: object) -> None:
        payload = kwargs["input"]
        assert isinstance(payload, bytes)
        calls.append((command, payload))

    monkeypatch.setattr("src.cli.chat.clipboard.sys.platform", WINDOWS_PLATFORM)
    monkeypatch.setattr(
        "src.cli.chat.clipboard.shutil.which",
        _which_only(CLIP_COMMAND, prefix="C:/Windows/", suffix=".exe"),
    )
    monkeypatch.setattr("src.cli.chat.clipboard.subprocess.run", fake_run)

    assert copy_text_to_system_clipboard(COPY_ASSISTANT_TEXT) is True
    assert calls == [(["C:/Windows/clip.exe"], COPY_ASSISTANT_TEXT.encode("utf-16"))]


def test_copy_text_to_system_clipboard_tries_linux_commands_in_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def fake_run(command: list[str], **kwargs: object) -> None:
        del kwargs
        calls.append(command[0])

    monkeypatch.setattr("src.cli.chat.clipboard.sys.platform", LINUX_PLATFORM)
    monkeypatch.setattr(
        "src.cli.chat.clipboard.shutil.which",
        _which_only(XCLIP_COMMAND, XSEL_COMMAND, prefix="/usr/bin/"),
    )
    monkeypatch.setattr("src.cli.chat.clipboard.subprocess.run", fake_run)

    assert copy_text_to_system_clipboard(COPY_ASSISTANT_TEXT) is True
    assert calls == [f"/usr/bin/{XCLIP_COMMAND}"]
    assert WL_COPY_COMMAND not in "".join(calls)


def test_copy_text_to_system_clipboard_returns_false_when_command_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_run(command: list[str], **kwargs: object) -> None:
        del command, kwargs
        raise OSError("clipboard unavailable")

    monkeypatch.setattr("src.cli.chat.clipboard.sys.platform", MACOS_PLATFORM)
    monkeypatch.setattr(
        "src.cli.chat.clipboard.shutil.which",
        _which_only(PBCOPY_COMMAND, prefix="/usr/bin/"),
    )
    monkeypatch.setattr("src.cli.chat.clipboard.subprocess.run", fake_run)

    assert copy_text_to_system_clipboard(COPY_ASSISTANT_TEXT) is False


def test_copy_text_to_system_clipboard_returns_false_when_no_command_exists(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.cli.chat.clipboard.sys.platform", MACOS_PLATFORM)
    monkeypatch.setattr("src.cli.chat.clipboard.shutil.which", lambda _command: None)

    assert copy_text_to_system_clipboard(COPY_ASSISTANT_TEXT) is False


def test_chat_app_copy_sends_selected_output_to_the_system_clipboard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    copied: list[str] = []
    monkeypatch.setattr(
        "src.cli.chat.app.copy_text_to_system_clipboard",
        copied.append,
    )

    async def _run() -> tuple[str | None, str]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            bubble = app._append(COPY_ASSISTANT_TEXT, "assistant")
            await pilot.pause()
            await pilot.pause()
            paragraph = bubble.query_one(Markdown).query_one("MarkdownParagraph")
            await pilot.mouse_down(paragraph, offset=(0, 0))
            await pilot.hover(paragraph, offset=(COPY_SELECT_END_X, 0))
            await pilot.mouse_up(paragraph, offset=(COPY_SELECT_END_X, 0))
            await pilot.pause()
            selected = app.screen.get_selected_text()
            await pilot.press("super+c")
            await pilot.pause()
            return selected, app.clipboard

    selected, clipboard = asyncio.run(_run())
    assert selected == COPY_SELECTED_SNIPPET
    assert clipboard == COPY_SELECTED_SNIPPET
    assert copied == [COPY_SELECTED_SNIPPET]
