import datetime
from pathlib import Path

from pydantic import BaseModel, ValidationError

from src.utils import JSONDecodeError, get_selene_config_dir, read_json, write_json


class SessionIndexRow(BaseModel):
    filename: str
    first_prompt: str


class SessionUserContext(BaseModel):
    text: str


SESSION_MAX_AGE = datetime.timedelta(days=30)
SESSION_STAMP_FORMAT = "%Y-%m-%d_%H-%M-%S"
SESSION_CONTEXT_SUFFIX = ".context.json"


def local_now() -> datetime.datetime:
    return datetime.datetime.now().astimezone()


def local_stamp() -> str:
    return local_now().strftime(SESSION_STAMP_FORMAT)


def _session_started_at(filename: str) -> datetime.datetime | None:
    started: datetime.datetime | None = None
    try:
        started = datetime.datetime.strptime(Path(filename).stem, SESSION_STAMP_FORMAT).replace(
            tzinfo=local_now().tzinfo
        )
    except ValueError:
        started = None
    return started


def _session_is_expired(filename: str, cutoff: datetime.datetime) -> bool:
    started = _session_started_at(filename)
    return started is not None and started < cutoff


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


def session_context_filename(session_filename: str) -> str:
    return f"{Path(session_filename).stem}{SESSION_CONTEXT_SUFFIX}"


def resolve_session_context_path(session_filename: str) -> Path:
    return get_chat_sessions_dir() / session_context_filename(session_filename)


def load_session_user_context(session_filename: str) -> str:
    path = resolve_session_context_path(session_filename)
    text = ""
    if path.is_file():
        try:
            data = read_json(path)
            text = SessionUserContext.model_validate(data).text
        except (JSONDecodeError, OSError, ValidationError, TypeError):
            text = ""
    return text


def save_session_user_context(session_filename: str, text: str) -> None:
    path = resolve_session_context_path(session_filename)
    stripped = text.strip()
    if not stripped:
        path.unlink(missing_ok=True)
    else:
        write_json(path, SessionUserContext(text=stripped).model_dump())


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


def latest_chat_session_filename() -> str | None:
    existing = [
        row.filename
        for row in list_chat_sessions_index()
        if resolve_chat_session_path(row.filename).is_file()
    ]
    latest: str | None = None
    if existing:
        latest = max(
            existing,
            key=lambda filename: (
                resolve_chat_session_path(filename).stat().st_mtime,
                filename,
            ),
        )
    return latest


def create_chat_session_index(filename: str, first_prompt: str) -> None:
    entries = _read_sessions_index()
    if not any(entry.filename == filename for entry in entries):
        entries.append(SessionIndexRow(filename=filename, first_prompt=first_prompt))
        entries.sort(key=lambda item: item.filename, reverse=True)
        _write_sessions_index(entries)


def prune_missing_chat_sessions() -> None:
    index_name = get_chat_sessions_index_path().name
    missing = [
        row.filename
        for row in _read_sessions_index()
        if row.filename != index_name and not resolve_chat_session_path(row.filename).is_file()
    ]
    for filename in missing:
        delete_chat_session(filename)


def prune_expired_chat_sessions() -> None:
    cutoff = local_now() - SESSION_MAX_AGE
    index_name = get_chat_sessions_index_path().name
    names = {path.name for path in get_chat_sessions_dir().glob("*.json")}
    names.update(row.filename for row in _read_sessions_index())
    expired = [
        filename
        for filename in names
        if (
            filename != index_name
            and not filename.endswith(SESSION_CONTEXT_SUFFIX)
            and _session_is_expired(filename, cutoff)
        )
    ]
    for filename in expired:
        delete_chat_session(filename)


def delete_chat_session(filename: str) -> None:
    path = resolve_chat_session_path(filename)
    context_path = resolve_session_context_path(filename)
    try:
        path.unlink(missing_ok=True)
        context_path.unlink(missing_ok=True)
    except OSError as exc:
        raise ValueError(f"Failed to delete session file: {path}") from exc
    entries = [entry for entry in _read_sessions_index() if entry.filename != filename]
    entries.sort(key=lambda item: item.filename, reverse=True)
    _write_sessions_index(entries)
