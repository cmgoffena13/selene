from thoughtflow import TOOL

from src.core.tools.web_search import get_web_search_tool


def get_tool_list() -> list[TOOL]:
    tools: list[TOOL] = []
    web_search = get_web_search_tool()
    if web_search is not None:
        tools.append(web_search)
    return tools
