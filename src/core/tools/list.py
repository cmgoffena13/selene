from thoughtflow import TOOL

from src.core.tools.local_search import get_local_search_tool
from src.core.tools.web_search import get_web_search_tool


def get_tool_list() -> list[TOOL]:
    tools: list[TOOL] = []
    web_search = get_web_search_tool()
    if web_search is not None:
        tools.append(web_search)
    local_search = get_local_search_tool()
    if local_search is not None:
        tools.append(local_search)
    return tools
