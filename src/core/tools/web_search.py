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


class WebSearchHit(BaseModel):
    title: str
    url: str
    snippet: str
    published_date: str
    rank: int
    source: str


class WebSearchToolResult(BaseModel):
    provider: str = "tavily"
    results: list[WebSearchHit]
    total_found: int


def web_search(**kwargs: object) -> str:
    args = WebSearchArgs.model_validate(kwargs)
    query = args.query.strip()
    result: str
    if not query:
        result = WebSearchToolResult(results=[], total_found=0).model_dump_json()
    else:
        max_results = max(0, min(20, args.max_results))
        response = TavilyClient(api_key=config.TAVILY_API_KEY).search(
            query=query,
            max_results=max_results,
            topic=args.topic,
            time_range=args.time_range,
        )
        raw = response.get("results", []) if isinstance(response, dict) else []
        hits = [
            WebSearchHit(
                title=row.get("title", ""),
                url=row.get("url", ""),
                snippet=row.get("content", ""),
                published_date=row.get("published_date", ""),
                rank=index + 1,
                source=(row.get("url") or "")[:100],
            )
            for index, row in enumerate(raw)
        ]
        result = WebSearchToolResult(
            results=hits,
            total_found=len(hits),
        ).model_dump_json()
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
