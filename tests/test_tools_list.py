from pathlib import Path

import pytest
from thoughtflow import TOOL

from src.core.config import set_config_value
from src.core.indexes.registry import IndexRegistryEntry
from src.core.tools.list import get_available_tool_list, get_tool_list
from tests.fixtures.config import READ_FILE_DISABLE_KEY, TOOL_DISABLE_TRUE, WEB_SEARCH_DISABLE_KEY
from tests.fixtures.file_content_search import FILE_CONTENT_SEARCH_TOOL_NAME
from tests.fixtures.query_file import QUERY_FILE_TOOL_NAME
from tests.fixtures.read_file import READ_FILE_TOOL_NAME
from tests.fixtures.tools import (
    KNOWLEDGE_SEARCH_DOCS_DIR,
    KNOWLEDGE_SEARCH_INDEX_NAME,
    KNOWLEDGE_SEARCH_INDEX_PATH,
    KNOWLEDGE_SEARCH_NAME,
    TAVILY_API_KEY,
    WEB_SEARCH_NAME,
)


def _stub_binaries(
    monkeypatch: pytest.MonkeyPatch,
    *,
    rg: str | None = None,
    duckdb: str | None = None,
) -> None:
    def _which(name: str) -> str | None:
        found: str | None = None
        if name == "rg":
            found = rg
        elif name == "duckdb":
            found = duckdb
        return found

    monkeypatch.setattr("src.core.tools.file_content_search.shutil.which", _which)
    monkeypatch.setattr("src.core.tools.read_file.shutil.which", _which)
    monkeypatch.setattr("src.core.tools.query_file.shutil.which", _which)


def test_get_tool_list_is_empty_without_capabilities(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", None)
    monkeypatch.setattr("src.core.tools.knowledge_search.config.OLLAMA_EMBEDDING_MODEL", None)
    monkeypatch.setattr("src.core.tools.knowledge_search.list_indexes", list)
    _stub_binaries(monkeypatch)
    assert get_tool_list() == []


def test_get_tool_list_includes_web_search_when_tavily_key_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", TAVILY_API_KEY)
    monkeypatch.setattr("src.core.tools.knowledge_search.list_indexes", list)
    _stub_binaries(monkeypatch)
    tools = get_tool_list()
    assert len(tools) == 1
    assert isinstance(tools[0], TOOL)
    assert tools[0].name == WEB_SEARCH_NAME


def test_get_tool_list_includes_knowledge_search_when_indexes_exist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", None)
    monkeypatch.setattr(
        "src.core.tools.knowledge_search.config.OLLAMA_EMBEDDING_MODEL",
        "nomic-embed-text",
    )
    monkeypatch.setattr(
        "src.core.tools.knowledge_search.list_indexes",
        lambda: [
            IndexRegistryEntry(
                name=KNOWLEDGE_SEARCH_INDEX_NAME,
                path=KNOWLEDGE_SEARCH_INDEX_PATH,
                docs_dir=KNOWLEDGE_SEARCH_DOCS_DIR,
            )
        ],
    )
    _stub_binaries(monkeypatch)
    tools = get_tool_list()
    assert len(tools) == 1
    assert isinstance(tools[0], TOOL)
    assert tools[0].name == KNOWLEDGE_SEARCH_NAME


def test_get_tool_list_includes_file_content_search_when_binary_exists(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", None)
    monkeypatch.setattr("src.core.tools.knowledge_search.config.OLLAMA_EMBEDDING_MODEL", None)
    monkeypatch.setattr("src.core.tools.knowledge_search.list_indexes", list)
    _stub_binaries(monkeypatch, rg="/usr/bin/rg")
    tools = get_tool_list()
    assert [tool.name for tool in tools] == [FILE_CONTENT_SEARCH_TOOL_NAME, READ_FILE_TOOL_NAME]
    assert all(isinstance(tool, TOOL) for tool in tools)


def test_get_tool_list_includes_query_file_when_binary_exists(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", None)
    monkeypatch.setattr("src.core.tools.knowledge_search.config.OLLAMA_EMBEDDING_MODEL", None)
    monkeypatch.setattr("src.core.tools.knowledge_search.list_indexes", list)
    _stub_binaries(monkeypatch, duckdb="/usr/bin/duckdb")
    tools = get_tool_list()
    assert len(tools) == 1
    assert isinstance(tools[0], TOOL)
    assert tools[0].name == QUERY_FILE_TOOL_NAME


def test_get_tool_list_omits_web_search_when_disabled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", TAVILY_API_KEY)
    monkeypatch.setattr("src.core.tools.knowledge_search.list_indexes", list)
    _stub_binaries(monkeypatch)
    set_config_value(WEB_SEARCH_DISABLE_KEY, TOOL_DISABLE_TRUE)
    available = get_available_tool_list()
    tools = get_tool_list()
    assert [tool.name for tool in available] == [WEB_SEARCH_NAME]
    assert tools == []


def test_get_tool_list_omits_read_file_when_disabled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", None)
    monkeypatch.setattr("src.core.tools.knowledge_search.config.OLLAMA_EMBEDDING_MODEL", None)
    monkeypatch.setattr("src.core.tools.knowledge_search.list_indexes", list)
    _stub_binaries(monkeypatch, rg="/usr/bin/rg")
    set_config_value(READ_FILE_DISABLE_KEY, TOOL_DISABLE_TRUE)
    available = get_available_tool_list()
    tools = get_tool_list()
    assert [tool.name for tool in available] == [FILE_CONTENT_SEARCH_TOOL_NAME, READ_FILE_TOOL_NAME]
    assert [tool.name for tool in tools] == [FILE_CONTENT_SEARCH_TOOL_NAME]
