from types import SimpleNamespace
from typing import cast

from textual.worker import WorkerState

from src.cli.chat.app import ChatApp, MessageBubble, MessageRow


def test_show_waiting_ignores_dead_app() -> None:
    wrote: list[str] = []

    class _DeadApp:
        def call_from_thread(self, callback: object, frame: str) -> None:
            del callback, frame
            raise RuntimeError("App is not running")

        def _write_waiting_frame(self, frame: str) -> None:
            wrote.append(frame)

    ChatApp._show_waiting(cast(ChatApp, _DeadApp()), "thinking")
    assert wrote == []


def test_reveal_character_ignores_dead_app() -> None:
    wrote: list[str] = []

    class _DeadApp:
        def call_from_thread(self, callback: object, character: str) -> None:
            del callback, character
            raise RuntimeError("App is not running")

        def _write_reply_character(self, character: str) -> None:
            wrote.append(character)

    ChatApp._reveal_character(cast(ChatApp, _DeadApp()), "x")
    assert wrote == []


def test_quit_cancels_agent_workers() -> None:
    import asyncio

    cancelled: list[str] = []
    discarded: list[bool] = []
    exited: list[bool] = []
    app = SimpleNamespace(
        workers=SimpleNamespace(
            cancel_group=lambda _owner, group: cancelled.append(group),
        ),
        _discard_in_progress_reply=lambda: discarded.append(True),
        _drop_unsaved_current_session=lambda: None,
        _response_cancelled=False,
        exit=lambda: exited.append(True),
    )
    asyncio.run(ChatApp.action_quit(cast(ChatApp, app)))
    assert cancelled == ["agent"]
    assert discarded == [True]
    assert app._response_cancelled is True
    assert exited == [True]


def test_cancel_response_cancels_agent_and_discards_reply() -> None:
    cancelled: list[str] = []
    discarded: list[bool] = []
    app = SimpleNamespace(
        workers=SimpleNamespace(
            cancel_group=lambda _owner, group: cancelled.append(group),
        ),
        _discard_in_progress_reply=lambda: discarded.append(True),
        _drop_unsaved_current_session=lambda: None,
        _response_cancelled=False,
    )
    ChatApp.action_cancel_response(cast(ChatApp, app))
    assert cancelled == ["agent"]
    assert discarded == [True]
    assert app._response_cancelled is True


def test_cancelled_agent_turn_discards_when_user_cancelled() -> None:
    appends: list[tuple[str, str]] = []
    saves: list[bool] = []
    discarded: list[bool] = []
    app = SimpleNamespace(
        _append=lambda msg, role: appends.append((msg, role)),
        _autosave_current_session=lambda: saves.append(True),
        _discard_in_progress_reply=lambda: discarded.append(True),
        _response_cancelled=True,
        _pending_agent_rebuild=False,
        _agent_group_running=lambda: False,
        query_one=lambda *_args, **_kwargs: SimpleNamespace(scroll_end=lambda **_k: None),
    )
    event = SimpleNamespace(
        worker=SimpleNamespace(name="agent_turn", state=WorkerState.CANCELLED, error=None)
    )
    ChatApp.on_worker_state_changed(cast(ChatApp, app), event)
    assert appends == []
    assert saves == []
    assert discarded == [True]
    assert app._response_cancelled is False


def test_cancelled_agent_turn_from_exclusive_worker_keeps_new_reply() -> None:
    discarded: list[bool] = []
    app = SimpleNamespace(
        _append=lambda _msg, _role: None,
        _autosave_current_session=lambda: None,
        _discard_in_progress_reply=lambda: discarded.append(True),
        _response_cancelled=False,
        _pending_agent_rebuild=False,
        _agent_group_running=lambda: False,
        query_one=lambda *_args, **_kwargs: SimpleNamespace(scroll_end=lambda **_k: None),
    )
    event = SimpleNamespace(
        worker=SimpleNamespace(name="agent_turn", state=WorkerState.CANCELLED, error=None)
    )
    ChatApp.on_worker_state_changed(cast(ChatApp, app), event)
    assert discarded == []


def test_success_after_cancel_does_not_append_response() -> None:
    appends: list[tuple[str, str]] = []
    saves: list[bool] = []
    discarded: list[bool] = []
    app = SimpleNamespace(
        _append=lambda msg, role: appends.append((msg, role)),
        _autosave_current_session=lambda: saves.append(True),
        _discard_in_progress_reply=lambda: discarded.append(True),
        _response_cancelled=True,
        _reply_bubble=None,
        _reply_text="",
        _pending_agent_rebuild=False,
        _agent_group_running=lambda: False,
        query_one=lambda *_args, **_kwargs: SimpleNamespace(scroll_end=lambda **_k: None),
    )
    event = SimpleNamespace(
        worker=SimpleNamespace(
            name="agent_turn",
            state=WorkerState.SUCCESS,
            result="late reply",
            error=None,
        )
    )
    ChatApp.on_worker_state_changed(cast(ChatApp, app), event)
    assert appends == []
    assert saves == []
    assert discarded == [True]
    assert app._response_cancelled is False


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
