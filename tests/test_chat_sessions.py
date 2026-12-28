import asyncio
import datetime
import os
from pathlib import Path

import pytest
from textual.widgets import Select
from thoughtflow import MEMORY

from src.cli.chat.app import ChatApp
from src.cli.chat.sessions import (
    create_chat_session_index,
    delete_chat_session,
    latest_chat_session_filename,
    list_chat_sessions_index,
    load_session_user_context,
    local_stamp,
    new_chat_session_filename,
    new_chat_session_path,
    prune_expired_chat_sessions,
    prune_missing_chat_sessions,
    resolve_chat_session_path,
    resolve_session_context_path,
    save_session_user_context,
    session_context_filename,
)
from src.utils import get_selene_config_dir
from tests.fixtures.chat import (
    BOUNDARY_SESSION,
    EXPIRED_SESSION,
    FIRST_PROMPT,
    ODD_SESSION,
    OTHER_SESSION,
    SECOND_PROMPT,
    SESSION_CONTEXT_NAME,
    SESSION_NAME,
    SESSION_SELECT_ID,
    USER_CONTEXT_TEXT,
)


def test_chat_sessions_live_under_the_config_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    create_chat_session_index(SESSION_NAME, FIRST_PROMPT)
    assert (get_selene_config_dir("chat_sessions") / "sessions_index.json").is_file()
    assert list_chat_sessions_index()[0].filename == SESSION_NAME
    assert list_chat_sessions_index()[0].first_prompt == FIRST_PROMPT


def test_create_chat_session_index_keeps_the_first_prompt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    create_chat_session_index(SESSION_NAME, FIRST_PROMPT)
    create_chat_session_index(SESSION_NAME, SECOND_PROMPT)
    assert list_chat_sessions_index()[0].first_prompt == FIRST_PROMPT


def test_session_context_filename_uses_session_stem() -> None:
    assert session_context_filename(SESSION_NAME) == SESSION_CONTEXT_NAME


def test_save_and_load_session_user_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    save_session_user_context(SESSION_NAME, USER_CONTEXT_TEXT)
    assert resolve_session_context_path(SESSION_NAME).is_file()
    assert load_session_user_context(SESSION_NAME) == USER_CONTEXT_TEXT


def test_save_session_user_context_blank_deletes_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    save_session_user_context(SESSION_NAME, USER_CONTEXT_TEXT)
    save_session_user_context(SESSION_NAME, "   ")
    assert not resolve_session_context_path(SESSION_NAME).exists()
    assert load_session_user_context(SESSION_NAME) == ""


def test_delete_chat_session_removes_context_sidecar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    session = get_selene_config_dir("chat_sessions") / SESSION_NAME
    session.write_text("{}", encoding="utf-8")
    save_session_user_context(SESSION_NAME, USER_CONTEXT_TEXT)
    create_chat_session_index(SESSION_NAME, FIRST_PROMPT)
    delete_chat_session(SESSION_NAME)
    assert not session.exists()
    assert not resolve_session_context_path(SESSION_NAME).exists()


def test_prune_expired_chat_sessions_ignores_context_only_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(
        "src.cli.chat.sessions.local_now",
        lambda: datetime.datetime(2026, 12, 10, 23, 15, 1).astimezone(),
    )
    sessions = get_selene_config_dir("chat_sessions")
    orphan_context = sessions / SESSION_CONTEXT_NAME
    orphan_context.write_text('{"text":"orphan"}', encoding="utf-8")
    (sessions / EXPIRED_SESSION).write_text("{}", encoding="utf-8")
    create_chat_session_index(EXPIRED_SESSION, FIRST_PROMPT)
    prune_expired_chat_sessions()
    assert orphan_context.is_file()
    assert not (sessions / EXPIRED_SESSION).exists()


def test_submit_user_text_creates_session_index_from_prompt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> tuple[str, str]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            monkeypatch.setattr(app, "run_worker", lambda *_args, **_kwargs: None)
            app.submit_user_text(FIRST_PROMPT)
            await pilot.pause()
            row = list_chat_sessions_index()[0]
            return row.filename, row.first_prompt

    filename, prompt = asyncio.run(_run())
    assert filename == Path(filename).name
    assert prompt == FIRST_PROMPT


def test_autosave_does_not_scan_user_messages_for_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    creates: list[tuple[str, str]] = []

    async def _run() -> int:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()

            def record_create(filename: str, first_prompt: str) -> None:
                creates.append((filename, first_prompt))

            def forbid_get_msgs(**_kwargs: object) -> list[object]:
                raise AssertionError("get_msgs")

            monkeypatch.setattr("src.cli.chat.app.create_chat_session_index", record_create)
            monkeypatch.setattr(app.chat.memory, "get_msgs", forbid_get_msgs)
            monkeypatch.setattr(app.chat.memory, "to_json", lambda _path: None)
            app._autosave_current_session()
            await pilot.pause()
            return len(creates)

    assert asyncio.run(_run()) == 0


def test_chat_session_index_lists_newest_filename_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    create_chat_session_index(OTHER_SESSION, FIRST_PROMPT)
    create_chat_session_index(SESSION_NAME, SECOND_PROMPT)
    names = [row.filename for row in list_chat_sessions_index()]
    assert names == [SESSION_NAME, OTHER_SESSION]


def test_delete_chat_session_removes_the_file_and_the_index_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    session = get_selene_config_dir("chat_sessions") / SESSION_NAME
    session.write_text("{}", encoding="utf-8")
    create_chat_session_index(SESSION_NAME, FIRST_PROMPT)
    delete_chat_session(SESSION_NAME)
    assert not session.exists()
    assert list_chat_sessions_index() == []


def test_new_chat_session_path_uses_the_sessions_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr("src.cli.chat.sessions.local_stamp", lambda: "2026-12-10_23-15-01")
    assert new_chat_session_path().name == SESSION_NAME
    assert local_stamp()


def test_list_chat_sessions_index_starts_empty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    assert list_chat_sessions_index() == []


def test_prune_expired_chat_sessions_drops_sessions_older_than_thirty_days(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(
        "src.cli.chat.sessions.local_now",
        lambda: datetime.datetime(2026, 12, 10, 23, 15, 1).astimezone(),
    )
    sessions = get_selene_config_dir("chat_sessions")
    for name in (EXPIRED_SESSION, BOUNDARY_SESSION, SESSION_NAME, ODD_SESSION):
        (sessions / name).write_text("{}", encoding="utf-8")
        create_chat_session_index(name, FIRST_PROMPT)
    prune_expired_chat_sessions()
    names = [row.filename for row in list_chat_sessions_index()]
    assert names == [ODD_SESSION, SESSION_NAME, BOUNDARY_SESSION]
    assert (sessions / BOUNDARY_SESSION).is_file()
    assert (sessions / SESSION_NAME).is_file()
    assert (sessions / ODD_SESSION).is_file()
    assert not (sessions / EXPIRED_SESSION).exists()


def test_latest_chat_session_filename_picks_the_most_recently_written_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    sessions = get_selene_config_dir("chat_sessions")
    older = sessions / OTHER_SESSION
    newer = sessions / SESSION_NAME
    older.write_text("{}", encoding="utf-8")
    newer.write_text("{}", encoding="utf-8")
    create_chat_session_index(OTHER_SESSION, FIRST_PROMPT)
    create_chat_session_index(SESSION_NAME, SECOND_PROMPT)
    os.utime(newer, (1_700_000_000, 1_700_000_000))
    os.utime(older, (1_800_000_000, 1_800_000_000))
    assert latest_chat_session_filename() == OTHER_SESSION


def test_latest_chat_session_filename_is_empty_without_sessions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    assert latest_chat_session_filename() is None


def test_new_chat_session_filename_uses_the_local_clock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "src.cli.chat.sessions.local_stamp",
        lambda: "2026-12-10_23-15-01",
    )
    assert new_chat_session_filename() == SESSION_NAME


def test_delete_chat_session_drops_index_row_when_file_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    create_chat_session_index(SESSION_NAME, FIRST_PROMPT)
    delete_chat_session(SESSION_NAME)
    assert list_chat_sessions_index() == []
    assert not resolve_chat_session_path(SESSION_NAME).exists()


def test_prune_missing_chat_sessions_drops_index_rows_without_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    sessions = get_selene_config_dir("chat_sessions")
    (sessions / OTHER_SESSION).write_text("{}", encoding="utf-8")
    create_chat_session_index(SESSION_NAME, FIRST_PROMPT)
    create_chat_session_index(OTHER_SESSION, SECOND_PROMPT)
    prune_missing_chat_sessions()
    names = [row.filename for row in list_chat_sessions_index()]
    assert names == [OTHER_SESSION]
    assert (sessions / OTHER_SESSION).is_file()


def test_chat_app_mount_prunes_index_rows_without_session_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    create_chat_session_index(SESSION_NAME, FIRST_PROMPT)

    async def _run() -> list[str]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            return [row.filename for row in list_chat_sessions_index()]

    assert asyncio.run(_run()) == []


def test_submit_keeps_unsaved_current_session_in_the_dropdown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> tuple[str, object, bool]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            monkeypatch.setattr(app, "run_worker", lambda *_args, **_kwargs: None)
            app.submit_user_text(FIRST_PROMPT)
            await pilot.pause()
            select = app.query_one(f"#{SESSION_SELECT_ID}", Select)
            filename = app._current_session_path.name
            return filename, select.value, resolve_chat_session_path(filename).is_file()

    filename, selected, saved = asyncio.run(_run())
    assert selected == filename
    assert saved is False
    assert [row.filename for row in list_chat_sessions_index()] == [filename]


def test_cancel_drops_unsaved_session_index_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> list[str]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            monkeypatch.setattr(app, "run_worker", lambda *_args, **_kwargs: None)
            app.submit_user_text(FIRST_PROMPT)
            await pilot.pause()
            app.action_cancel_response()
            await pilot.pause()
            return [row.filename for row in list_chat_sessions_index()]

    assert asyncio.run(_run()) == []


def test_cancel_keeps_index_row_when_session_file_exists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> tuple[str, list[str]]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            monkeypatch.setattr(app, "run_worker", lambda *_args, **_kwargs: None)
            app.submit_user_text(FIRST_PROMPT)
            await pilot.pause()
            filename = app._current_session_path.name
            app._current_session_path.write_text("{}", encoding="utf-8")
            app.action_cancel_response()
            await pilot.pause()
            return filename, [row.filename for row in list_chat_sessions_index()]

    filename, names = asyncio.run(_run())
    assert names == [filename]


def test_new_chat_drops_unsaved_session_index_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> list[str]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            monkeypatch.setattr(app, "run_worker", lambda *_args, **_kwargs: None)
            app.submit_user_text(FIRST_PROMPT)
            await pilot.pause()
            app.action_new_chat()
            await pilot.pause()
            return [row.filename for row in list_chat_sessions_index()]

    assert asyncio.run(_run()) == []


def test_quit_drops_unsaved_session_index_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))

    async def _run() -> list[str]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            monkeypatch.setattr(app, "run_worker", lambda *_args, **_kwargs: None)
            app.submit_user_text(FIRST_PROMPT)
            await pilot.pause()
            await app.action_quit()
            await pilot.pause()
            return [row.filename for row in list_chat_sessions_index()]

    assert asyncio.run(_run()) == []


def test_load_other_session_drops_unsaved_current_index_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    saved = get_selene_config_dir("chat_sessions") / OTHER_SESSION
    MEMORY().to_json(str(saved))
    create_chat_session_index(OTHER_SESSION, SECOND_PROMPT)

    async def _run() -> tuple[str, list[str]]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            monkeypatch.setattr(app, "run_worker", lambda *_args, **_kwargs: None)
            app.action_new_chat()
            await pilot.pause()
            app.submit_user_text(FIRST_PROMPT)
            await pilot.pause()
            unsaved = app._current_session_path.name
            app._load_session_file(OTHER_SESSION)
            await pilot.pause()
            return unsaved, [row.filename for row in list_chat_sessions_index()]

    unsaved, names = asyncio.run(_run())
    assert unsaved not in names
    assert names == [OTHER_SESSION]


def test_load_missing_session_file_drops_index_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    create_chat_session_index(SESSION_NAME, FIRST_PROMPT)

    async def _run() -> list[str]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            create_chat_session_index(SESSION_NAME, FIRST_PROMPT)
            app._load_session_file(SESSION_NAME)
            await pilot.pause()
            return [row.filename for row in list_chat_sessions_index()]

    assert asyncio.run(_run()) == []
