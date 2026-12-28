from thoughtflow import TOOL

from src.core.config import read_config
from src.core.tools.file_content_search import (
    FILE_CONTENT_SEARCH_TOOL_NAME,
    get_file_content_search_tool,
)
from src.core.tools.knowledge_search import get_knowledge_search_tool
from src.core.tools.query_file import QUERY_FILE_TOOL_NAME, get_query_file_tool
from src.core.tools.web_search import get_web_search_tool

WEB_SEARCH_TOOL_NAME = "web_search"
KNOWLEDGE_SEARCH_TOOL_NAME = "knowledge_search"
TOOL_DISABLE_KEYS = {
    WEB_SEARCH_TOOL_NAME: "TOOL_WEB_SEARCH_DISABLE",
    KNOWLEDGE_SEARCH_TOOL_NAME: "TOOL_KNOWLEDGE_SEARCH_DISABLE",
    FILE_CONTENT_SEARCH_TOOL_NAME: "TOOL_FILE_CONTENT_SEARCH_DISABLE",
    QUERY_FILE_TOOL_NAME: "TOOL_QUERY_FILE_DISABLE",
}


def get_available_tool_list() -> list[TOOL]:
    tools: list[TOOL] = []
    web_search = get_web_search_tool()
    if web_search is not None:
        tools.append(web_search)
    knowledge_search = get_knowledge_search_tool()
    if knowledge_search is not None:
        tools.append(knowledge_search)
    file_content_search = get_file_content_search_tool()
    if file_content_search is not None:
        tools.append(file_content_search)
    query_file = get_query_file_tool()
    if query_file is not None:
        tools.append(query_file)
    return tools


def get_tool_list() -> list[TOOL]:
    config = read_config()
    return [
        tool
        for tool in get_available_tool_list()
        if not getattr(config, TOOL_DISABLE_KEYS[tool.name])
    ]
