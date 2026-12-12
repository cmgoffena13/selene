from typing import Literal

import structlog
from pydantic import BaseModel
from tavily import TavilyClient
from thoughtflow import TOOL

from src.settings import config

logger = structlog.getLogger(__name__)

WEB_SEARCH_DESCRIPTION = "Get the latest news and information from the web."


class WebSearchArgs(BaseModel):
    query: str
    topic: Literal["general", "news", "finance"]
    time_range: Literal["day", "week", "month", "year"]
    max_results: int = 5


def _format_search_results(rows: list[dict[str, object]]) -> str:
    result: str
    if not rows:
        result = "No search results."
    else:
        blocks = []
        for index, row in enumerate(rows):
            published = row.get("published_date")
            date = published if isinstance(published, str) and published else "unknown"
            blocks.append(
                "\n".join(
                    [
                        f"[{index + 1}] {row.get('title', '')}",
                        f"URL: {row.get('url', '')}",
                        f"Date: {date}",
                        str(row.get("content", "")),
                    ]
                )
            )
        result = "\n\n".join(blocks)
    return result


def web_search(**kwargs: object) -> str:
    args = WebSearchArgs.model_validate(kwargs)
    query = args.query.strip()
    result: str
    if not query:
        result = _format_search_results([])
    else:
        max_results = max(0, min(20, args.max_results))
        response = TavilyClient(api_key=config.TAVILY_API_KEY).search(
            query=query,
            max_results=max_results,
            topic=args.topic,
            time_range=args.time_range,
        )
        raw = response.get("results", []) if isinstance(response, dict) else []
        result = _format_search_results(raw)
        logger.debug("Web search result", result=result)
    return result


def get_web_search_tool() -> TOOL | None:
    tool: TOOL | None
    if not config.TAVILY_API_KEY:
        tool = None
    else:
        tool = TOOL(
            name="web_search",
            description=WEB_SEARCH_DESCRIPTION,
            parameters=WebSearchArgs.model_json_schema(),
            fn=web_search,
        )
    return tool
