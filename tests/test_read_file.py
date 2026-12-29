from pathlib import Path

import pytest
from thoughtflow import TOOL

from src.core.tools.read_file import ReadFileArgs, get_read_file_tool, read_file
from tests.fixtures.read_file import (
    READ_FILE_BINARY_BYTES,
    READ_FILE_BINARY_PATH,
    READ_FILE_DEFAULT_LIMIT,
    READ_FILE_DIRECTORY_ERROR,
    READ_FILE_DIRECTORY_PATH,
    READ_FILE_ESCAPE_NAME,
    READ_FILE_ESCAPE_TEXT,
    READ_FILE_LINE_COUNT,
    READ_FILE_LONG_LINE_PREFIX,
    READ_FILE_MAX_LIMIT,
    READ_FILE_MISSING_FILE,
    READ_FILE_MISSING_PATH,
    READ_FILE_NOT_TEXT,
    READ_FILE_OFFSET,
    READ_FILE_OUTSIDE_PATH,
    READ_FILE_RELATIVE_PATH,
    READ_FILE_TEXT,
    READ_FILE_TOOL_NAME,
    READ_FILE_WINDOW_LIMIT,
    READ_FILE_WINDOW_OFFSET,
    READ_FILE_WINDOW_TEXT,
)


def _write_sample(root: Path) -> Path:
    path = root / READ_FILE_RELATIVE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(READ_FILE_TEXT, encoding="utf-8")
    return path


def _write_numbered_lines(root: Path, count: int) -> Path:
    path = root / READ_FILE_RELATIVE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(f"{READ_FILE_LONG_LINE_PREFIX}{index}\n" for index in range(1, count + 1)),
        encoding="utf-8",
    )
    return path


def test_read_file_args_schema_requires_path_and_offset() -> None:
    schema = ReadFileArgs.model_json_schema()
    assert schema["type"] == "object"
    assert schema["required"] == ["path", "offset"]
    assert set(schema["properties"]) == {"path", "offset", "limit"}
    assert schema["properties"]["limit"]["default"] == READ_FILE_DEFAULT_LIMIT


def test_get_read_file_tool_returns_none_without_binary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.tools.read_file.shutil.which", lambda _name: None)
    assert get_read_file_tool() is None


def test_get_read_file_tool_builds_tool_with_pydantic_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "src.core.tools.read_file.shutil.which",
        lambda _name: "/usr/bin/rg",
    )
    tool = get_read_file_tool()
    assert isinstance(tool, TOOL)
    assert tool.name == READ_FILE_TOOL_NAME
    assert tool.parameters == ReadFileArgs.model_json_schema()
    assert tool.fn is read_file


def test_read_file_reads_relative_path_under_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_sample(tmp_path)
    monkeypatch.chdir(tmp_path)
    result = read_file(
        path=READ_FILE_RELATIVE_PATH,
        offset=READ_FILE_OFFSET,
        limit=READ_FILE_MAX_LIMIT,
    )
    assert result == READ_FILE_TEXT.rstrip("\n")


def test_read_file_returns_window_from_offset_and_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_sample(tmp_path)
    monkeypatch.chdir(tmp_path)
    result = read_file(
        path=READ_FILE_RELATIVE_PATH,
        offset=READ_FILE_WINDOW_OFFSET,
        limit=READ_FILE_WINDOW_LIMIT,
    )
    assert result.startswith(READ_FILE_WINDOW_TEXT)
    assert "alpha" not in result
    assert "delta" not in result


def test_read_file_uses_default_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write_numbered_lines(tmp_path, READ_FILE_LINE_COUNT)
    monkeypatch.chdir(tmp_path)
    result = read_file(path=READ_FILE_RELATIVE_PATH, offset=READ_FILE_OFFSET)
    lines = [line for line in result.splitlines() if not line.startswith("[")]
    assert len(lines) == READ_FILE_DEFAULT_LIMIT
    assert lines[0] == f"{READ_FILE_LONG_LINE_PREFIX}1"
    assert lines[-1] == f"{READ_FILE_LONG_LINE_PREFIX}{READ_FILE_DEFAULT_LIMIT}"


def test_read_file_truncates_when_more_lines_remain(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_numbered_lines(tmp_path, READ_FILE_LINE_COUNT)
    monkeypatch.chdir(tmp_path)
    result = read_file(path=READ_FILE_RELATIVE_PATH, offset=READ_FILE_OFFSET)
    lines = result.splitlines()
    assert lines[-1] == (
        f"[truncated — showing {READ_FILE_DEFAULT_LIMIT} of {READ_FILE_LINE_COUNT} lines]"
    )


def test_read_file_falls_back_to_default_limit_when_limit_is_below_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_numbered_lines(tmp_path, READ_FILE_LINE_COUNT)
    monkeypatch.chdir(tmp_path)
    result = read_file(path=READ_FILE_RELATIVE_PATH, offset=READ_FILE_OFFSET, limit=0)
    lines = [line for line in result.splitlines() if not line.startswith("[")]
    assert len(lines) == READ_FILE_DEFAULT_LIMIT


def test_read_file_caps_limit_at_hard_max(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write_numbered_lines(tmp_path, READ_FILE_MAX_LIMIT + 5)
    monkeypatch.chdir(tmp_path)
    result = read_file(
        path=READ_FILE_RELATIVE_PATH,
        offset=READ_FILE_OFFSET,
        limit=READ_FILE_MAX_LIMIT + 50,
    )
    lines = [line for line in result.splitlines() if not line.startswith("[")]
    assert len(lines) == READ_FILE_MAX_LIMIT
    assert result.splitlines()[-1] == (
        f"[truncated — showing {READ_FILE_MAX_LIMIT} of {READ_FILE_MAX_LIMIT + 5} lines]"
    )


def test_read_file_reports_missing_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert read_file(path=READ_FILE_MISSING_PATH, offset=READ_FILE_OFFSET) == READ_FILE_MISSING_FILE


def test_read_file_rejects_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write_sample(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert (
        read_file(path=READ_FILE_DIRECTORY_PATH, offset=READ_FILE_OFFSET)
        == READ_FILE_DIRECTORY_ERROR
    )


def test_read_file_rejects_non_text_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / READ_FILE_BINARY_PATH).write_bytes(READ_FILE_BINARY_BYTES)
    monkeypatch.chdir(tmp_path)
    assert read_file(path=READ_FILE_BINARY_PATH, offset=READ_FILE_OFFSET) == READ_FILE_NOT_TEXT


def test_read_file_rejects_path_outside_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace = tmp_path / "work"
    outside = tmp_path / "outside"
    workspace.mkdir()
    outside.mkdir()
    (outside / READ_FILE_ESCAPE_NAME).write_text(READ_FILE_ESCAPE_TEXT, encoding="utf-8")
    monkeypatch.chdir(workspace)
    assert (
        read_file(
            path=f"../outside/{READ_FILE_ESCAPE_NAME}",
            offset=READ_FILE_OFFSET,
        )
        == READ_FILE_OUTSIDE_PATH
    )


def test_read_file_rejects_symlink_escape(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    workspace = tmp_path / "work"
    outside = tmp_path / "outside"
    workspace.mkdir()
    outside.mkdir()
    (outside / READ_FILE_ESCAPE_NAME).write_text(READ_FILE_ESCAPE_TEXT, encoding="utf-8")
    (workspace / "link").symlink_to(outside / READ_FILE_ESCAPE_NAME)
    monkeypatch.chdir(workspace)
    assert read_file(path="link", offset=READ_FILE_OFFSET) == READ_FILE_OUTSIDE_PATH
