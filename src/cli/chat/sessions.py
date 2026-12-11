import datetime
from pathlib import Path

from pydantic import BaseModel

from src.utils import get_selene_config_dir, read_json, write_json


class SessionIndexRow(BaseModel):
    filename: str
    first_prompt: str


def local_stamp() -> str:
    return datetime.datetime.now().astimezone().strftime("%Y-%m-%d_%H-%M-%S")


def get_chat_sessions_dir() -> Path:
    return get_selene_config_dir("chat_sessions")


def get_chat_sessions_index_path() -> Path:
    return get_chat_sessions_dir() / "sessions_index.json"


def new_chat_session_filename() -> str:
    return f"{local_stamp()}.json"


def new_chat_session_path() -> Path:
    return get_chat_sessions_dir() / new_chat_session_filename()


def resolve_chat_session_path(filename: str) -> Path:
    return get_chat_sessions_dir() / filename


def _read_sessions_index() -> list[SessionIndexRow]:
    index_path = get_chat_sessions_index_path()
    rows: list[SessionIndexRow] = []
    if index_path.exists():
        data = read_json(index_path)
        if isinstance(data, list):
            rows = [SessionIndexRow.model_validate(item) for item in data]
    else:
        _write_sessions_index([])
    return rows


def _write_sessions_index(entries: list[SessionIndexRow]) -> None:
    write_json(
        get_chat_sessions_index_path(),
        [entry.model_dump() for entry in entries],
    )


def list_chat_sessions_index() -> list[SessionIndexRow]:
    index_name = get_chat_sessions_index_path().name
    entries = [row for row in _read_sessions_index() if row.filename != index_name]
    entries.sort(key=lambda item: item.filename, reverse=True)
    return entries


def upsert_chat_session_index(filename: str, first_prompt: str) -> None:
    by_filename = {entry.filename: entry for entry in _read_sessions_index()}
    by_filename[filename] = SessionIndexRow(filename=filename, first_prompt=first_prompt)
    merged = sorted(by_filename.values(), key=lambda item: item.filename, reverse=True)
    _write_sessions_index(merged)


def delete_chat_session(filename: str) -> None:
    path = resolve_chat_session_path(filename)
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        raise ValueError(f"Failed to delete session file: {path}") from exc
    entries = [entry for entry in _read_sessions_index() if entry.filename != filename]
    entries.sort(key=lambda item: item.filename, reverse=True)
    _write_sessions_index(entries)
