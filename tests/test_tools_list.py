import pytest
from thoughtflow import TOOL

from src.core.indexes.registry import IndexRegistryEntry
from src.core.tools.list import get_tool_list
from tests.fixtures.file_content_search import FILE_CONTENT_SEARCH_TOOL_NAME
from tests.fixtures.tools import (
    KNOWLEDGE_SEARCH_DOCS_DIR,
    KNOWLEDGE_SEARCH_INDEX_NAME,
    KNOWLEDGE_SEARCH_INDEX_PATH,
    KNOWLEDGE_SEARCH_NAME,
    TAVILY_API_KEY,
    WEB_SEARCH_NAME,
)


def test_get_tool_list_is_empty_without_capabilities(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", None)
    monkeypatch.setattr("src.core.tools.knowledge_search.config.OLLAMA_EMBEDDING_MODEL", None)
    monkeypatch.setattr("src.core.tools.knowledge_search.list_indexes", list)
    monkeypatch.setattr("src.core.tools.file_content_search.shutil.which", lambda _name: None)
    assert get_tool_list() == []


def test_get_tool_list_includes_web_search_when_tavily_key_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", TAVILY_API_KEY)
    monkeypatch.setattr("src.core.tools.knowledge_search.list_indexes", list)
    monkeypatch.setattr("src.core.tools.file_content_search.shutil.which", lambda _name: None)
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
    monkeypatch.setattr("src.core.tools.file_content_search.shutil.which", lambda _name: None)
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
    monkeypatch.setattr(
        "src.core.tools.file_content_search.shutil.which",
        lambda _name: "/usr/bin/rg",
    )
    tools = get_tool_list()
    assert len(tools) == 1
    assert isinstance(tools[0], TOOL)
    assert tools[0].name == FILE_CONTENT_SEARCH_TOOL_NAME
