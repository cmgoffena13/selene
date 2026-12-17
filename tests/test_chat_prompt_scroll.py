import asyncio
from collections.abc import Callable

import pytest
from textual.containers import VerticalScroll
from textual.pilot import Pilot

from src.cli.chat.app import ChatApp, CommandPrompt


async def _pause_until(
    pilot: Pilot,
    condition: Callable[[], bool],
    *,
    attempts: int = 40,
) -> bool:
    ready = False
    for _ in range(attempts):
        await pilot.pause()
        if condition():
            ready = True
            break
    return ready


def test_prompt_ctrl_a_selects_all_text() -> None:
    async def _run() -> tuple[tuple[int, int], tuple[int, int]]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            prompt = app.query_one("#prompt", CommandPrompt)
            prompt.text = "hello world"
            await pilot.press("ctrl+a")
            await pilot.pause()
            return prompt.selection.start, prompt.selection.end

    start, end = asyncio.run(_run())
    assert start == (0, 0)
    assert end == (0, 11)


def test_prompt_shift_enter_inserts_a_newline() -> None:
    async def _run() -> str:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            prompt = app.query_one("#prompt", CommandPrompt)
            await pilot.press("a")
            await pilot.press("shift+enter")
            await pilot.press("b")
            await pilot.pause()
            return prompt.text

    assert asyncio.run(_run()) == "a\nb"


def test_prompt_enter_still_submits_without_inserting_newline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _run() -> tuple[list[str], str]:
        app = ChatApp(watch_css=False)
        submitted: list[str] = []

        def capture(text: str) -> None:
            submitted.append(text)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            prompt = app.query_one("#prompt", CommandPrompt)
            monkeypatch.setattr(app, "submit_user_text", capture)
            await pilot.press("h", "i", "enter")
            await pilot.pause()
            return submitted, prompt.text

    submitted, prompt_text = asyncio.run(_run())
    assert submitted == ["hi"]
    assert prompt_text == ""


def test_prompt_arrow_keys_scroll_the_transcript() -> None:
    async def _run() -> bool:
        app = ChatApp(watch_css=False)
        result = False
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            for index in range(40):
                app._append(f"message-{index}\nline-two-{index}", "user")
            transcript = app.query_one("#transcript", VerticalScroll)
            scrolled = await _pause_until(
                pilot,
                lambda: transcript.max_scroll_y > 0,
            )
            if scrolled:
                transcript.scroll_end(animate=False)
                at_end = await _pause_until(
                    pilot,
                    lambda: (
                        transcript.scroll_y > 0 and transcript.scroll_y >= transcript.max_scroll_y
                    ),
                )
                if at_end:
                    before = transcript.scroll_y
                    assert isinstance(app.screen.focused, CommandPrompt)
                    await pilot.press("up")
                    moved_up = await _pause_until(
                        pilot,
                        lambda: transcript.scroll_y < before,
                    )
                    if moved_up:
                        after_up = transcript.scroll_y
                        await pilot.press("down")
                        result = await _pause_until(
                            pilot,
                            lambda: transcript.scroll_y > after_up,
                        )
        return result

    assert asyncio.run(_run()) is True
