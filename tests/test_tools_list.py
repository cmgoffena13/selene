import pytest
from thoughtflow import TOOL

from src.core.tools.list import get_tool_list
from tests.fixtures.tools import TAVILY_API_KEY, WEB_SEARCH_NAME


def test_get_tool_list_is_empty_without_tavily_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", None)
    assert get_tool_list() == []


def test_get_tool_list_includes_web_search_when_tavily_key_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", TAVILY_API_KEY)
    tools = get_tool_list()
    assert len(tools) == 1
    assert isinstance(tools[0], TOOL)
    assert tools[0].name == WEB_SEARCH_NAME
