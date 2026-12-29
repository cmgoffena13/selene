import shutil
from pathlib import Path

from pydantic import BaseModel
from thoughtflow import TOOL

READ_FILE_TOOL_NAME = "read_file"
READ_FILE_DESCRIPTION = (
    "Read a local text file under the current working directory. Offset is a 1-based line number."
)
READ_FILE_DEFAULT_LIMIT = 20
READ_FILE_MAX_LIMIT = 100
READ_FILE_MISSING_FILE = "File not found."
READ_FILE_OUTSIDE_PATH = "Path is outside the current working directory."
READ_FILE_DIRECTORY_ERROR = "Path is a directory."
READ_FILE_NOT_TEXT = "File is not readable as text."


class ReadFileArgs(BaseModel):
    path: str
    offset: int
    limit: int = READ_FILE_DEFAULT_LIMIT


def _anchor() -> Path:
    return Path.cwd().resolve()


def _resolve_under_anchor(path: str) -> Path | None:
    anchor = _anchor()
    candidate = Path(path)
    resolved = candidate.resolve() if candidate.is_absolute() else (anchor / candidate).resolve()
    return resolved if resolved.is_relative_to(anchor) else None


def _clamp_limit(limit: int) -> int:
    result = limit
    if result < 1:
        result = READ_FILE_DEFAULT_LIMIT
    elif result > READ_FILE_MAX_LIMIT:
        result = READ_FILE_MAX_LIMIT
    return result


def _start_index(offset: int) -> int:
    return offset - 1 if offset > 0 else 0


def _format_window(lines: list[str], offset: int, limit: int) -> str:
    start = _start_index(offset)
    shown = lines[start : start + limit]
    body = "\n".join(shown)
    result = body
    if start + len(shown) < len(lines):
        result = f"{body}\n[truncated — showing {len(shown)} of {len(lines)} lines]"
    return result


def _read_text(path: Path) -> str | None:
    result: str | None
    try:
        result = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        result = None
    return result


def read_file(**kwargs: object) -> str:
    args = ReadFileArgs.model_validate(kwargs)
    resolved = _resolve_under_anchor(args.path)
    result: str
    if resolved is None:
        result = READ_FILE_OUTSIDE_PATH
    elif resolved.is_dir():
        result = READ_FILE_DIRECTORY_ERROR
    elif not resolved.is_file():
        result = READ_FILE_MISSING_FILE
    else:
        text = _read_text(resolved)
        if text is None:
            result = READ_FILE_NOT_TEXT
        else:
            result = _format_window(
                text.splitlines(),
                args.offset,
                _clamp_limit(args.limit),
            )
    return result


def get_read_file_tool() -> TOOL | None:
    tool: TOOL | None
    if shutil.which("rg") is None:
        tool = None
    else:
        tool = TOOL(
            name=READ_FILE_TOOL_NAME,
            description=READ_FILE_DESCRIPTION,
            parameters=ReadFileArgs.model_json_schema(),
            fn=read_file,
        )
    return tool
