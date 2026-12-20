import re
import shutil
import subprocess
from pathlib import Path

from pydantic import BaseModel
from thoughtflow import TOOL

QUERY_FILE_TOOL_NAME = "query_file"
QUERY_FILE_DESCRIPTION = (
    "Query local tabular files with the DuckDB query language."
    "Reference the absolute file path in the `FROM` statement."
)
QUERY_FILE_BINARY = "duckdb"
QUERY_FILE_TIMEOUT_SECONDS = 10
QUERY_FILE_MAX_EXECUTION_TIME_MS = 10000
QUERY_FILE_NO_PATH = "Query must reference a tabular file path."
QUERY_FILE_MISSING_FILE = "File not found."
QUERY_FILE_TIMEOUT = "Query timed out after 10s."
_EXTENSIONS = r"(?:csv|tsv|json|parquet|xlsx)"
_PATH_PATTERN = re.compile(
    rf"""
    @"([^"]+\.{_EXTENSIONS})"
    |@'([^']+\.{_EXTENSIONS})'
    |"([^"]+\.{_EXTENSIONS})"
    |'([^']+\.{_EXTENSIONS})'
    |((?:[^\s'"@]+)\.{_EXTENSIONS})
    """,
    re.IGNORECASE | re.VERBOSE,
)


class QueryFileArgs(BaseModel):
    query: str


def _matched_path(match: re.Match[str]) -> str:
    return next(group for group in match.groups() if group is not None)


def _extract_path_matches(query: str) -> list[tuple[str, str]]:
    matches: list[tuple[str, str]] = []
    for match in _PATH_PATTERN.finditer(query):
        matches.append((match.group(0), _matched_path(match)))
    return matches


def _resolve_existing_file(path: str) -> Path | None:
    candidate = Path(path)
    resolved = (
        candidate.resolve() if candidate.is_absolute() else (Path.cwd() / candidate).resolve()
    )
    return resolved if resolved.is_file() else None


def _sql_literal(path: Path) -> str:
    return "'" + str(path).replace("'", "''") + "'"


def _rewrite_query(query: str, replacements: dict[str, str]) -> str:
    rewritten = query
    for original in sorted(replacements, key=len, reverse=True):
        rewritten = rewritten.replace(original, replacements[original])
    return rewritten


def _duckdb_command(sql: str) -> list[str]:
    return [
        QUERY_FILE_BINARY,
        "-agent",
        ":memory:",
        "-c",
        f"SET max_execution_time={QUERY_FILE_MAX_EXECUTION_TIME_MS}; {sql}",
    ]


def _run_duckdb(sql: str) -> str:
    result: str
    try:
        completed = subprocess.run(
            _duckdb_command(sql),
            check=False,
            capture_output=True,
            text=True,
            timeout=QUERY_FILE_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        result = QUERY_FILE_TIMEOUT
    else:
        if completed.returncode == 0:
            result = completed.stdout
        else:
            result = completed.stderr or completed.stdout
    return result


def query_file(**kwargs: object) -> str:
    args = QueryFileArgs.model_validate(kwargs)
    query = args.query.strip()
    matches = _extract_path_matches(query)
    result: str
    if not matches:
        result = QUERY_FILE_NO_PATH
    else:
        replacements: dict[str, str] = {}
        missing = False
        for token, raw in matches:
            resolved = _resolve_existing_file(raw)
            if resolved is None:
                missing = True
                break
            replacements[token] = _sql_literal(resolved)
        if missing:
            result = QUERY_FILE_MISSING_FILE
        else:
            result = _run_duckdb(_rewrite_query(query, replacements))
    return result


def get_query_file_tool() -> TOOL | None:
    tool: TOOL | None
    if shutil.which(QUERY_FILE_BINARY) is None:
        tool = None
    else:
        tool = TOOL(
            name=QUERY_FILE_TOOL_NAME,
            description=QUERY_FILE_DESCRIPTION,
            parameters=QueryFileArgs.model_json_schema(),
            fn=query_file,
        )
    return tool
