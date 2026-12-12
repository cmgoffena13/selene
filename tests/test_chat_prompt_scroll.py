import asyncio

from textual.containers import VerticalScroll

from src.cli.chat.app import ChatApp, CommandPrompt


def test_prompt_arrow_keys_scroll_the_transcript() -> None:
    async def _run() -> bool:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            for index in range(40):
                app._append(f"message-{index}", "assistant")
            transcript = app.query_one("#transcript", VerticalScroll)
            transcript.scroll_end(animate=False)
            await pilot.pause()
            before = transcript.scroll_y
            assert isinstance(app.screen.focused, CommandPrompt)
            await pilot.press("up")
            await pilot.pause()
            after_up = transcript.scroll_y
            await pilot.press("down")
            await pilot.pause()
            after_down = transcript.scroll_y
            return before > 0 and after_up < before and after_down > after_up

    assert asyncio.run(_run()) is True
