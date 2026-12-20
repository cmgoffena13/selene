import shutil
from pathlib import Path

import pytest
from thoughtflow import TOOL

from src.core.tools.file_content_search import (
    FileContentSearchArgs,
    file_content_search,
    get_file_content_search_tool,
)
from tests.fixtures.file_content_search import (
    FILE_CONTENT_SEARCH_CASE_REGEX,
    FILE_CONTENT_SEARCH_DEFAULT_LIMIT,
    FILE_CONTENT_SEARCH_ESCAPE_NAME,
    FILE_CONTENT_SEARCH_ESCAPE_TEXT,
    FILE_CONTENT_SEARCH_FILE_A,
    FILE_CONTENT_SEARCH_FILE_A_TEXT,
    FILE_CONTENT_SEARCH_FILE_B,
    FILE_CONTENT_SEARCH_FILE_B_TEXT,
    FILE_CONTENT_SEARCH_FILE_C,
    FILE_CONTENT_SEARCH_FILE_C_TEXT,
    FILE_CONTENT_SEARCH_GLOB,
    FILE_CONTENT_SEARCH_INVALID_REGEX,
    FILE_CONTENT_SEARCH_LIMIT,
    FILE_CONTENT_SEARCH_MAX_LIMIT,
    FILE_CONTENT_SEARCH_NO_MATCHES,
    FILE_CONTENT_SEARCH_OUTSIDE_PATH,
    FILE_CONTENT_SEARCH_REGEX,
    FILE_CONTENT_SEARCH_TOOL_NAME,
)


def _write_search_tree(root: Path) -> None:
    for relative, text in (
        (FILE_CONTENT_SEARCH_FILE_A, FILE_CONTENT_SEARCH_FILE_A_TEXT),
        (FILE_CONTENT_SEARCH_FILE_B, FILE_CONTENT_SEARCH_FILE_B_TEXT),
        (FILE_CONTENT_SEARCH_FILE_C, FILE_CONTENT_SEARCH_FILE_C_TEXT),
    ):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def test_file_content_search_args_schema_includes_required_regex() -> None:
    schema = FileContentSearchArgs.model_json_schema()
    assert schema["type"] == "object"
    assert schema["required"] == ["regex"]
    assert set(schema["properties"]) == {"regex", "path", "glob", "limit"}
    assert schema["properties"]["path"]["default"] == "."
    assert schema["properties"]["limit"]["default"] == FILE_CONTENT_SEARCH_DEFAULT_LIMIT


def test_get_file_content_search_tool_returns_none_without_binary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.tools.file_content_search.shutil.which", lambda _name: None)
    assert get_file_content_search_tool() is None


def test_get_file_content_search_tool_builds_tool_with_pydantic_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "src.core.tools.file_content_search.shutil.which",
        lambda _name: "/usr/bin/rg",
    )
    tool = get_file_content_search_tool()
    assert isinstance(tool, TOOL)
    assert tool.name == FILE_CONTENT_SEARCH_TOOL_NAME
    assert tool.parameters == FileContentSearchArgs.model_json_schema()


@pytest.mark.skipif(shutil.which("rg") is None, reason="ripgrep not installed")
def test_file_content_search_returns_path_line_tuples_without_match_content(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_search_tree(tmp_path)
    monkeypatch.chdir(tmp_path)
    result = file_content_search(regex=FILE_CONTENT_SEARCH_REGEX)
    assert f"{FILE_CONTENT_SEARCH_FILE_A}:2" in result
    assert f"{FILE_CONTENT_SEARCH_FILE_A}:4" in result
    assert f"{FILE_CONTENT_SEARCH_FILE_B}:2" in result
    assert f"{FILE_CONTENT_SEARCH_FILE_C}:1" in result
    assert "Needle here" not in result
    assert "needle again" not in result


@pytest.mark.skipif(shutil.which("rg") is None, reason="ripgrep not installed")
def test_file_content_search_is_case_insensitive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_search_tree(tmp_path)
    monkeypatch.chdir(tmp_path)
    result = file_content_search(regex=FILE_CONTENT_SEARCH_CASE_REGEX)
    assert f"{FILE_CONTENT_SEARCH_FILE_A}:2" in result
    assert f"{FILE_CONTENT_SEARCH_FILE_A}:4" in result


@pytest.mark.skipif(shutil.which("rg") is None, reason="ripgrep not installed")
def test_file_content_search_applies_glob_filter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_search_tree(tmp_path)
    monkeypatch.chdir(tmp_path)
    result = file_content_search(regex=FILE_CONTENT_SEARCH_REGEX, glob=FILE_CONTENT_SEARCH_GLOB)
    assert f"{FILE_CONTENT_SEARCH_FILE_A}:2" in result
    assert f"{FILE_CONTENT_SEARCH_FILE_C}:1" not in result


@pytest.mark.skipif(shutil.which("rg") is None, reason="ripgrep not installed")
def test_file_content_search_truncates_at_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_search_tree(tmp_path)
    monkeypatch.chdir(tmp_path)
    result = file_content_search(regex=FILE_CONTENT_SEARCH_REGEX, limit=FILE_CONTENT_SEARCH_LIMIT)
    lines = result.splitlines()
    assert (
        len([line for line in lines if ":" in line and not line.startswith("[")])
        == FILE_CONTENT_SEARCH_LIMIT
    )
    assert lines[-1] == f"[truncated — showing {FILE_CONTENT_SEARCH_LIMIT} of 4 matches]"


@pytest.mark.skipif(shutil.which("rg") is None, reason="ripgrep not installed")
def test_file_content_search_caps_limit_at_hard_max(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "many"
    root.mkdir()
    (root / "hits.py").write_text(
        "needle\n" * (FILE_CONTENT_SEARCH_MAX_LIMIT + 5),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    result = file_content_search(
        regex=FILE_CONTENT_SEARCH_REGEX,
        path="many",
        limit=FILE_CONTENT_SEARCH_MAX_LIMIT + 50,
    )
    lines = result.splitlines()
    shown = [line for line in lines if not line.startswith("[")]
    assert len(shown) == FILE_CONTENT_SEARCH_MAX_LIMIT
    shown_count = FILE_CONTENT_SEARCH_MAX_LIMIT
    match_count = FILE_CONTENT_SEARCH_MAX_LIMIT + 5
    assert lines[-1] == f"[truncated — showing {shown_count} of {match_count} matches]"


@pytest.mark.skipif(shutil.which("rg") is None, reason="ripgrep not installed")
def test_file_content_search_reports_no_matches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_search_tree(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert file_content_search(regex="no-such-token") == FILE_CONTENT_SEARCH_NO_MATCHES


@pytest.mark.skipif(shutil.which("rg") is None, reason="ripgrep not installed")
def test_file_content_search_surfaces_invalid_regex_stderr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_search_tree(tmp_path)
    monkeypatch.chdir(tmp_path)
    result = file_content_search(regex=FILE_CONTENT_SEARCH_INVALID_REGEX)
    assert result
    assert result != FILE_CONTENT_SEARCH_NO_MATCHES
    assert "regex" in result.lower() or "error" in result.lower() or "[" in result


@pytest.mark.skipif(shutil.which("rg") is None, reason="ripgrep not installed")
def test_file_content_search_rejects_path_outside_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace = tmp_path / "work"
    outside = tmp_path / "outside"
    workspace.mkdir()
    outside.mkdir()
    (outside / FILE_CONTENT_SEARCH_ESCAPE_NAME).write_text(
        FILE_CONTENT_SEARCH_ESCAPE_TEXT,
        encoding="utf-8",
    )
    monkeypatch.chdir(workspace)
    assert (
        file_content_search(
            regex=FILE_CONTENT_SEARCH_REGEX,
            path=f"../outside/{FILE_CONTENT_SEARCH_ESCAPE_NAME}",
        )
        == FILE_CONTENT_SEARCH_OUTSIDE_PATH
    )


@pytest.mark.skipif(shutil.which("rg") is None, reason="ripgrep not installed")
def test_file_content_search_rejects_symlink_escape(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace = tmp_path / "work"
    outside = tmp_path / "outside"
    workspace.mkdir()
    outside.mkdir()
    (outside / FILE_CONTENT_SEARCH_ESCAPE_NAME).write_text(
        FILE_CONTENT_SEARCH_ESCAPE_TEXT,
        encoding="utf-8",
    )
    (workspace / "link").symlink_to(outside)
    monkeypatch.chdir(workspace)
    assert (
        file_content_search(regex=FILE_CONTENT_SEARCH_REGEX, path="link")
        == FILE_CONTENT_SEARCH_OUTSIDE_PATH
    )
