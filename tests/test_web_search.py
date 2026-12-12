import pytest
from thoughtflow import TOOL

from src.core.tools.web_search import (
    WebSearchArgs,
    get_web_search_tool,
    web_search,
)
from tests.fixtures.tools import (
    EMPTY_SEARCH_TEXT,
    FORMATTED_SEARCH_TEXT,
    FORMATTED_SEARCH_TEXT_UNKNOWN_DATE,
    TAVILY_API_KEY,
    TAVILY_RAW_RESULTS,
    TAVILY_RAW_RESULTS_NULL_DATE,
    WEB_SEARCH_MAX_RESULTS,
    WEB_SEARCH_NAME,
    WEB_SEARCH_QUERY,
    WEB_SEARCH_TIME_RANGE,
    WEB_SEARCH_TOPIC,
)


class _FakeTavilyClient:
    def __init__(self, api_key: str) -> None:
        self.api_key = api_key
        self.calls: list[dict[str, object]] = []

    def search(self, **kwargs: object) -> dict[str, object]:
        self.calls.append(dict(kwargs))
        return {"results": TAVILY_RAW_RESULTS}


def test_web_search_args_schema_includes_required_fields() -> None:
    schema = WebSearchArgs.model_json_schema()
    assert schema["type"] == "object"
    assert set(schema["required"]) == {"query", "topic", "time_range"}
    assert "max_results" in schema["properties"]
    assert schema["properties"]["topic"]["enum"] == ["general", "news", "finance"]


def test_get_web_search_tool_returns_none_without_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", None)
    assert get_web_search_tool() is None


def test_get_web_search_tool_builds_tool_with_pydantic_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", TAVILY_API_KEY)
    tool = get_web_search_tool()
    assert isinstance(tool, TOOL)
    assert tool is not None
    assert tool.name == WEB_SEARCH_NAME
    assert tool.parameters == WebSearchArgs.model_json_schema()
    assert tool.fn is web_search


def test_web_search_returns_plain_text_for_blank_query(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", TAVILY_API_KEY)
    assert web_search(query="  ", topic=WEB_SEARCH_TOPIC, time_range=WEB_SEARCH_TIME_RANGE) == (
        EMPTY_SEARCH_TEXT
    )


def test_web_search_calls_tavily_and_returns_plain_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeTavilyClient("")

    def _make_client(api_key: str) -> _FakeTavilyClient:
        fake.api_key = api_key
        return fake

    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", TAVILY_API_KEY)
    monkeypatch.setattr("src.core.tools.web_search.TavilyClient", _make_client)
    raw = web_search(
        query=WEB_SEARCH_QUERY,
        topic=WEB_SEARCH_TOPIC,
        time_range=WEB_SEARCH_TIME_RANGE,
        max_results=WEB_SEARCH_MAX_RESULTS,
    )
    assert fake.api_key == TAVILY_API_KEY
    assert fake.calls == [
        {
            "query": WEB_SEARCH_QUERY,
            "max_results": WEB_SEARCH_MAX_RESULTS,
            "topic": WEB_SEARCH_TOPIC,
            "time_range": WEB_SEARCH_TIME_RANGE,
        }
    ]
    assert raw == FORMATTED_SEARCH_TEXT


def test_web_search_formats_missing_published_date_as_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeTavilyClient("")

    def _make_client(api_key: str) -> _FakeTavilyClient:
        fake.api_key = api_key
        return fake

    def search(self: _FakeTavilyClient, **kwargs: object) -> dict[str, object]:
        self.calls.append(dict(kwargs))
        return {"results": TAVILY_RAW_RESULTS_NULL_DATE}

    monkeypatch.setattr(_FakeTavilyClient, "search", search)
    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", TAVILY_API_KEY)
    monkeypatch.setattr("src.core.tools.web_search.TavilyClient", _make_client)
    raw = web_search(
        query=WEB_SEARCH_QUERY,
        topic=WEB_SEARCH_TOPIC,
        time_range=WEB_SEARCH_TIME_RANGE,
    )
    assert raw == FORMATTED_SEARCH_TEXT_UNKNOWN_DATE
