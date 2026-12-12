from types import SimpleNamespace
from typing import cast

from textual.worker import WorkerState

from src.cli.chat.app import ChatApp, MessageBubble, MessageRow


def test_cancelled_agent_turn_does_not_append_a_cancelled_bubble() -> None:
    appends: list[tuple[str, str]] = []
    saves: list[bool] = []
    app = SimpleNamespace(
        _append=lambda msg, role: appends.append((msg, role)),
        _autosave_current_session=lambda: saves.append(True),
        query_one=lambda *_args, **_kwargs: SimpleNamespace(scroll_end=lambda **_k: None),
    )
    event = SimpleNamespace(
        worker=SimpleNamespace(name="agent_turn", state=WorkerState.CANCELLED, error=None)
    )
    ChatApp.on_worker_state_changed(cast(ChatApp, app), event)
    assert appends == []
    assert saves == []


def test_discard_in_progress_reply_removes_the_message_row() -> None:
    import asyncio

    from textual.app import App, ComposeResult
    from textual.containers import VerticalScroll

    class _Host(App[None]):
        def compose(self) -> ComposeResult:
            yield VerticalScroll(id="transcript")

    async def _run() -> bool:
        app = _Host()
        async with app.run_test() as pilot:
            await pilot.pause()
            transcript = app.query_one("#transcript", VerticalScroll)
            bubble = MessageBubble("partial", role="assistant")
            row = MessageRow(bubble, role="assistant")
            await transcript.mount(row)
            host = SimpleNamespace(_reply_bubble=bubble, _reply_text="partial")
            ChatApp._discard_in_progress_reply(cast(ChatApp, host))
            await pilot.pause()
            return len(list(transcript.query(MessageRow))) == 0 and host._reply_bubble is None

    assert asyncio.run(_run()) is True
