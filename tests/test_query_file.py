import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from thoughtflow import TOOL

from src.core.tools.query_file import QueryFileArgs, get_query_file_tool, query_file
from tests.fixtures.query_file import (
    QUERY_FILE_BLANK_QUERY,
    QUERY_FILE_CLI_ERROR,
    QUERY_FILE_CSV_NAME,
    QUERY_FILE_CSV_NAME_SQL,
    QUERY_FILE_CSV_STAR_SQL,
    QUERY_FILE_CSV_TEXT,
    QUERY_FILE_DROPPED_PATH,
    QUERY_FILE_DROPPED_SQL,
    QUERY_FILE_INVALID_SQL,
    QUERY_FILE_MISSING_FILE,
    QUERY_FILE_MISSING_SQL,
    QUERY_FILE_NO_PATH,
    QUERY_FILE_NO_PATH_SQL,
    QUERY_FILE_OUTSIDE_CSV_NAME,
    QUERY_FILE_OUTSIDE_CSV_TEXT,
    QUERY_FILE_OUTSIDE_PERSON,
    QUERY_FILE_PERSON,
    QUERY_FILE_SELECT_NAME_PREFIX,
    QUERY_FILE_SUCCESS_STDOUT,
    QUERY_FILE_TIMEOUT,
    QUERY_FILE_TIMEOUT_SECONDS,
    QUERY_FILE_TOOL_NAME,
)


def _write_csv(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def test_query_file_args_schema_requires_query() -> None:
    schema = QueryFileArgs.model_json_schema()
    assert schema["type"] == "object"
    assert schema["required"] == ["query"]
    assert set(schema["properties"]) == {"query"}


def test_get_query_file_tool_returns_none_without_binary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.tools.query_file.shutil.which", lambda _name: None)
    assert get_query_file_tool() is None


def test_get_query_file_tool_builds_tool_with_pydantic_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "src.core.tools.query_file.shutil.which",
        lambda _name: "/usr/bin/duckdb",
    )
    tool = get_query_file_tool()
    assert isinstance(tool, TOOL)
    assert tool.name == QUERY_FILE_TOOL_NAME
    assert tool.parameters == QueryFileArgs.model_json_schema()
    assert tool.fn is query_file


def test_query_file_rejects_query_without_tabular_path() -> None:
    assert query_file(query=QUERY_FILE_NO_PATH_SQL) == QUERY_FILE_NO_PATH
    assert query_file(query=QUERY_FILE_BLANK_QUERY) == QUERY_FILE_NO_PATH


def test_query_file_rejects_missing_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert query_file(query=QUERY_FILE_MISSING_SQL) == QUERY_FILE_MISSING_FILE


def test_query_file_returns_timeout_text(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write_csv(tmp_path / QUERY_FILE_CSV_NAME, QUERY_FILE_CSV_TEXT)
    monkeypatch.chdir(tmp_path)

    def _raise_timeout(*_args: object, **_kwargs: object) -> None:
        raise subprocess.TimeoutExpired(cmd="duckdb", timeout=QUERY_FILE_TIMEOUT_SECONDS)

    monkeypatch.setattr("src.core.tools.query_file.subprocess.run", _raise_timeout)
    assert query_file(query=QUERY_FILE_CSV_STAR_SQL) == QUERY_FILE_TIMEOUT


def test_query_file_rewrites_path_and_runs_duckdb_with_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    csv_path = tmp_path / QUERY_FILE_CSV_NAME
    _write_csv(csv_path, QUERY_FILE_CSV_TEXT)
    monkeypatch.chdir(tmp_path)
    captured: dict[str, object] = {}

    def _fake_run(command: list[str], **kwargs: object) -> SimpleNamespace:
        captured["command"] = command
        captured["timeout"] = kwargs["timeout"]
        return SimpleNamespace(returncode=0, stdout=QUERY_FILE_SUCCESS_STDOUT, stderr="")

    monkeypatch.setattr("src.core.tools.query_file.subprocess.run", _fake_run)
    result = query_file(query=QUERY_FILE_DROPPED_SQL)
    command = captured["command"]
    assert result == QUERY_FILE_SUCCESS_STDOUT
    assert captured["timeout"] == QUERY_FILE_TIMEOUT_SECONDS
    assert isinstance(command, list)
    assert command[0] == "duckdb"
    assert "-agent" in command
    assert ":memory:" in command
    sql = command[-1]
    assert isinstance(sql, str)
    assert "max_execution_time=10000" in sql
    assert str(csv_path.resolve()) in sql
    assert QUERY_FILE_DROPPED_PATH not in sql


def test_query_file_returns_cli_stderr_on_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_csv(tmp_path / QUERY_FILE_CSV_NAME, QUERY_FILE_CSV_TEXT)
    monkeypatch.chdir(tmp_path)

    def _fake_run(_command: list[str], **_kwargs: object) -> SimpleNamespace:
        return SimpleNamespace(returncode=1, stdout="", stderr=QUERY_FILE_CLI_ERROR)

    monkeypatch.setattr("src.core.tools.query_file.subprocess.run", _fake_run)
    result = query_file(query=QUERY_FILE_INVALID_SQL)
    assert result == QUERY_FILE_CLI_ERROR


@pytest.mark.skipif(shutil.which("duckdb") is None, reason="duckdb not installed")
def test_query_file_queries_csv_in_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write_csv(tmp_path / QUERY_FILE_CSV_NAME, QUERY_FILE_CSV_TEXT)
    monkeypatch.chdir(tmp_path)
    result = query_file(query=QUERY_FILE_CSV_NAME_SQL)
    assert QUERY_FILE_PERSON in result
    assert "bob" in result


@pytest.mark.skipif(shutil.which("duckdb") is None, reason="duckdb not installed")
def test_query_file_queries_csv_outside_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace = tmp_path / "work"
    outside = tmp_path / "outside"
    workspace.mkdir()
    outside.mkdir()
    csv_path = outside / QUERY_FILE_OUTSIDE_CSV_NAME
    _write_csv(csv_path, QUERY_FILE_OUTSIDE_CSV_TEXT)
    monkeypatch.chdir(workspace)
    result = query_file(query=QUERY_FILE_SELECT_NAME_PREFIX + str(csv_path) + "'")
    assert QUERY_FILE_OUTSIDE_PERSON in result


@pytest.mark.skipif(shutil.which("duckdb") is None, reason="duckdb not installed")
def test_query_file_surfaces_invalid_sql_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_csv(tmp_path / QUERY_FILE_CSV_NAME, QUERY_FILE_CSV_TEXT)
    monkeypatch.chdir(tmp_path)
    result = query_file(query=QUERY_FILE_INVALID_SQL)
    assert result
    assert QUERY_FILE_PERSON not in result
    assert "error" in result.lower() or "exception" in result.lower() or "{" in result
