import pytest
from thoughtflow import TOOL

from src.core.indexes.registry import IndexRegistryEntry
from src.core.tools.list import get_tool_list
from tests.fixtures.tools import (
    LOCAL_SEARCH_DOCS_DIR,
    LOCAL_SEARCH_INDEX_NAME,
    LOCAL_SEARCH_INDEX_PATH,
    LOCAL_SEARCH_NAME,
    TAVILY_API_KEY,
    WEB_SEARCH_NAME,
)


def test_get_tool_list_is_empty_without_capabilities(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", None)
    monkeypatch.setattr("src.core.tools.local_search.config.OLLAMA_EMBEDDING_MODEL", None)
    monkeypatch.setattr("src.core.tools.local_search.list_indexes", list)
    assert get_tool_list() == []


def test_get_tool_list_includes_web_search_when_tavily_key_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", TAVILY_API_KEY)
    monkeypatch.setattr("src.core.tools.local_search.list_indexes", list)
    tools = get_tool_list()
    assert len(tools) == 1
    assert isinstance(tools[0], TOOL)
    assert tools[0].name == WEB_SEARCH_NAME


def test_get_tool_list_includes_local_search_when_indexes_exist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", None)
    monkeypatch.setattr(
        "src.core.tools.local_search.config.OLLAMA_EMBEDDING_MODEL",
        "nomic-embed-text",
    )
    monkeypatch.setattr(
        "src.core.tools.local_search.list_indexes",
        lambda: [
            IndexRegistryEntry(
                name=LOCAL_SEARCH_INDEX_NAME,
                path=LOCAL_SEARCH_INDEX_PATH,
                docs_dir=LOCAL_SEARCH_DOCS_DIR,
            )
        ],
    )
    tools = get_tool_list()
    assert len(tools) == 1
    assert isinstance(tools[0], TOOL)
    assert tools[0].name == LOCAL_SEARCH_NAME
