import re
import shutil
import subprocess
from pathlib import Path

from pydantic import BaseModel
from thoughtflow import TOOL

FILE_CONTENT_SEARCH_TOOL_NAME = "file_content_search"
FILE_CONTENT_SEARCH_DESCRIPTION = (
    "Exact-match local search under the current working directory. Returns path:line matches."
)
FILE_CONTENT_SEARCH_DEFAULT_PATH = "."
FILE_CONTENT_SEARCH_DEFAULT_LIMIT = 20
FILE_CONTENT_SEARCH_MAX_LIMIT = 100
FILE_CONTENT_SEARCH_NO_MATCHES = "No matches."
FILE_CONTENT_SEARCH_OUTSIDE_PATH = "Path is outside the current working directory."
_WITH_FILE = re.compile(r"^(?P<path>.+?):(?P<line>\d+):")
_FILE_ONLY = re.compile(r"^(?P<line>\d+):")


class FileContentSearchArgs(BaseModel):
    regex: str
    path: str = FILE_CONTENT_SEARCH_DEFAULT_PATH
    glob: str | None = None
    limit: int = FILE_CONTENT_SEARCH_DEFAULT_LIMIT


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
        result = FILE_CONTENT_SEARCH_DEFAULT_LIMIT
    elif result > FILE_CONTENT_SEARCH_MAX_LIMIT:
        result = FILE_CONTENT_SEARCH_MAX_LIMIT
    return result


def _display_path(raw: str, anchor: Path) -> str:
    resolved = Path(raw)
    absolute = resolved if resolved.is_absolute() else (anchor / resolved)
    canonical = absolute.resolve()
    return str(canonical.relative_to(anchor)) if canonical.is_relative_to(anchor) else raw


def _location_from_line(line: str, search_path: Path, anchor: Path) -> str | None:
    location: str | None = None
    with_file = _WITH_FILE.match(line)
    if with_file is not None:
        location = f"{_display_path(with_file.group('path'), anchor)}:{with_file.group('line')}"
    else:
        file_only = _FILE_ONLY.match(line)
        if file_only is not None:
            location = f"{_display_path(str(search_path), anchor)}:{file_only.group('line')}"
    return location


def _parse_locations(stdout: str, search_path: Path) -> list[str]:
    anchor = _anchor()
    locations: list[str] = []
    for line in stdout.splitlines():
        location = _location_from_line(line, search_path, anchor)
        if location is not None:
            locations.append(location)
    return locations


def _format_locations(locations: list[str], limit: int) -> str:
    result: str
    if not locations:
        result = FILE_CONTENT_SEARCH_NO_MATCHES
    else:
        shown = locations[:limit]
        body = "\n".join(shown)
        if len(locations) > limit:
            result = f"{body}\n[truncated — showing {len(shown)} of {len(locations)} matches]"
        else:
            result = body
    return result


def _rg_command(regex: str, search_path: Path, glob: str | None) -> list[str]:
    command = ["rg", "-n", "-i"]
    if glob:
        command.extend(["--glob", glob])
    command.extend(["--", regex, str(search_path)])
    return command


def file_content_search(**kwargs: object) -> str:
    args = FileContentSearchArgs.model_validate(kwargs)
    search_path = _resolve_under_anchor(args.path)
    result: str
    if search_path is None:
        result = FILE_CONTENT_SEARCH_OUTSIDE_PATH
    else:
        completed = subprocess.run(
            _rg_command(args.regex, search_path, args.glob),
            check=False,
            capture_output=True,
            text=True,
        )
        if completed.returncode == 1 and not completed.stdout:
            result = FILE_CONTENT_SEARCH_NO_MATCHES
        elif completed.returncode not in (0, 1):
            result = completed.stderr
        else:
            result = _format_locations(
                _parse_locations(completed.stdout, search_path),
                _clamp_limit(args.limit),
            )
    return result


def get_file_content_search_tool() -> TOOL | None:
    tool: TOOL | None
    if shutil.which("rg") is None:
        tool = None
    else:
        tool = TOOL(
            name=FILE_CONTENT_SEARCH_TOOL_NAME,
            description=FILE_CONTENT_SEARCH_DESCRIPTION,
            parameters=FileContentSearchArgs.model_json_schema(),
            fn=file_content_search,
        )
    return tool
