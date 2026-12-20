from thoughtflow import TOOL

from src.core.tools.file_content_search import get_file_content_search_tool
from src.core.tools.knowledge_search import get_knowledge_search_tool
from src.core.tools.query_file import get_query_file_tool
from src.core.tools.web_search import get_web_search_tool


def get_tool_list() -> list[TOOL]:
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
