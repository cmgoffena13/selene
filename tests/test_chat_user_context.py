import asyncio
from pathlib import Path

import pytest

from src.cli.chat.app import (
    ChatApp,
    GlobalUserContextView,
    UserContextEditor,
    UserContextScreen,
)
from src.cli.chat.sessions import (
    load_session_user_context,
    resolve_session_context_path,
    save_session_user_context,
)
from tests.fixtures.chat import (
    GLOBAL_USER_CONTEXT_TEXT,
    SESSION_NAME,
    USER_CONTEXT_TEXT,
)


def test_user_context_screen_auto_focuses_the_editor() -> None:
    assert UserContextScreen.AUTO_FOCUS == "#user_context_editor"


def test_user_context_screen_shows_readonly_global_and_editable_local(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> tuple[str, bool, str, bool]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.push_screen(
                UserContextScreen(
                    USER_CONTEXT_TEXT,
                    global_text=GLOBAL_USER_CONTEXT_TEXT,
                    session_filename=SESSION_NAME,
                )
            )
            await pilot.pause()
            global_view = app.screen.query_one(
                "#global_user_context_view",
                GlobalUserContextView,
            )
            editor = app.screen.query_one("#user_context_editor", UserContextEditor)
            return (
                global_view.text,
                global_view.read_only,
                editor.text,
                editor.read_only,
            )

    global_text, global_read_only, local_text, local_read_only = asyncio.run(_run())
    assert global_text == GLOBAL_USER_CONTEXT_TEXT
    assert global_read_only is True
    assert local_text == USER_CONTEXT_TEXT
    assert local_read_only is False


def test_user_context_screen_saves_on_enter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> str:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.push_screen(
                UserContextScreen("", global_text="", session_filename=SESSION_NAME)
            )
            await pilot.pause()
            editor = app.screen.query_one("#user_context_editor", UserContextEditor)
            editor.text = USER_CONTEXT_TEXT
            await pilot.press("enter")
            await pilot.pause()
            return load_session_user_context(SESSION_NAME)

    assert asyncio.run(_run()) == USER_CONTEXT_TEXT
    assert resolve_session_context_path(SESSION_NAME).is_file()


def test_user_context_screen_blank_save_deletes_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    save_session_user_context(SESSION_NAME, USER_CONTEXT_TEXT)

    async def _run() -> bool:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.push_screen(
                UserContextScreen(
                    USER_CONTEXT_TEXT,
                    global_text="",
                    session_filename=SESSION_NAME,
                )
            )
            await pilot.pause()
            screen = app.screen
            assert isinstance(screen, UserContextScreen)
            editor = screen.query_one("#user_context_editor", UserContextEditor)
            editor.text = "   "
            screen.save_and_dismiss()
            await pilot.pause()
            return resolve_session_context_path(SESSION_NAME).exists()

    assert asyncio.run(_run()) is False


def test_user_context_screen_escape_does_not_save(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> bool:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.push_screen(
                UserContextScreen("", global_text="", session_filename=SESSION_NAME)
            )
            await pilot.pause()
            editor = app.screen.query_one("#user_context_editor", UserContextEditor)
            editor.text = USER_CONTEXT_TEXT
            await pilot.press("escape")
            await pilot.pause()
            return resolve_session_context_path(SESSION_NAME).exists()

    assert asyncio.run(_run()) is False


def test_chat_app_wires_user_context_loader_to_current_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    save_session_user_context(SESSION_NAME, USER_CONTEXT_TEXT)
    app = ChatApp(watch_css=False)
    app._current_session_path = Path(SESSION_NAME)
    assert app._load_current_user_context() == USER_CONTEXT_TEXT
    agent = app._make_agent()
    assert agent.user_context_loader is not None
    assert agent.user_context_loader() == USER_CONTEXT_TEXT
