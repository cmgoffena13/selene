import datetime
import os
from pathlib import Path

import pytest

from src.cli.chat.sessions import (
    delete_chat_session,
    latest_chat_session_filename,
    list_chat_sessions_index,
    local_stamp,
    new_chat_session_filename,
    new_chat_session_path,
    prune_expired_chat_sessions,
    upsert_chat_session_index,
)
from src.utils import get_selene_config_dir
from tests.fixtures.chat import (
    BOUNDARY_SESSION,
    EXPIRED_SESSION,
    FIRST_PROMPT,
    ODD_SESSION,
    OTHER_SESSION,
    SECOND_PROMPT,
    SESSION_NAME,
)


def test_chat_sessions_live_under_the_config_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    upsert_chat_session_index(SESSION_NAME, FIRST_PROMPT)
    assert (get_selene_config_dir("chat_sessions") / "sessions_index.json").is_file()
    assert list_chat_sessions_index()[0].filename == SESSION_NAME
    assert list_chat_sessions_index()[0].first_prompt == FIRST_PROMPT


def test_chat_session_index_lists_newest_filename_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    upsert_chat_session_index(OTHER_SESSION, FIRST_PROMPT)
    upsert_chat_session_index(SESSION_NAME, SECOND_PROMPT)
    names = [row.filename for row in list_chat_sessions_index()]
    assert names == [SESSION_NAME, OTHER_SESSION]


def test_delete_chat_session_removes_the_file_and_the_index_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    session = get_selene_config_dir("chat_sessions") / SESSION_NAME
    session.write_text("{}", encoding="utf-8")
    upsert_chat_session_index(SESSION_NAME, FIRST_PROMPT)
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
        upsert_chat_session_index(name, FIRST_PROMPT)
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
    upsert_chat_session_index(OTHER_SESSION, FIRST_PROMPT)
    upsert_chat_session_index(SESSION_NAME, SECOND_PROMPT)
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
